"""
structuring/normalizer.py — Normalizer Pipeline (Phase 2, Step 6)

Reads:  .seo-memory/audit_state.json
Writes: .seo-memory/structured_pages.json

Each raw crawl record is transformed into a CanonicalPage using:
  - URL-based page type detection
  - FAQ extraction (h4 questions + paragraph answers)
  - Product data extraction from schema_markup
  - SEO issue auto-detection
  - Media deduplication (remove ?width=N variants)
  - Navigation noise removal from bullet_points

Run standalone:
    python -m structuring.normalizer
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from structuring.schema import (
    CanonicalPage,
    FaqItem,
    Heading,
    InternalLink,
    MediaItem,
    ProductData,
    ProductVariant,
    infer_page_type,
)

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
MEMORY_DIR = ROOT / ".seo-memory"
INPUT_FILE = MEMORY_DIR / "audit_state.json"
COMPETITOR_FILE = MEMORY_DIR / "competitor_cache.json"
OUTPUT_FILE = MEMORY_DIR / "structured_pages.json"
ECOWELL_OUTPUT_FILE = MEMORY_DIR / "ecowell_structured.json"
COMPETITORS_DIR = MEMORY_DIR / "competitors"

# ── Navigation noise: bullet points / paragraphs to strip ─────────────────────

_NAV_NOISE = {
    "home", "shop all", "combos", "orders", "search", "blog",
    "about us", "contact us", "faqs", "track orders", "disclaimer",
    "facebook", "instagram", "shop now", "continue shopping",
    "privacy policy", "terms & conditions", "shipping & delivery",
    "returns & refunds", "register / login",
}

_QUESTION_WORDS = re.compile(
    r"^(what|how|why|when|where|who|can|is|are|do|does|will|should|could|would)\b",
    re.IGNORECASE,
)

# ── FAQ Extraction ─────────────────────────────────────────────────────────────

def _extract_faqs(raw: dict) -> list[FaqItem]:
    """
    Pair h4 headings that look like questions with the next available paragraph.
    Falls back to schema_markup FAQPage if present.
    """
    faqs: list[FaqItem] = []

    # 1) Try schema_markup FAQPage
    for markup in raw.get("schema_markup", []):
        if markup.get("@type") == "FAQPage":
            for entry in markup.get("mainEntity", []):
                q = entry.get("name", "").strip()
                a = entry.get("acceptedAnswer", {}).get("text", "").strip()
                if q and a:
                    faqs.append(FaqItem(question=q, answer=a))
            return faqs

    # 2) Heuristic: h4 headings that end in "?" or start with question words
    h4s = raw.get("headings", {}).get("h4", [])
    paragraphs = raw.get("paragraphs", [])
    para_iter = iter(paragraphs)

    for heading in h4s:
        heading_clean = heading.strip()
        if heading_clean.endswith("?") or _QUESTION_WORDS.match(heading_clean):
            # Find the best matching paragraph answer
            # Paragraphs are roughly in page order — pick the next substantial one
            answer = ""
            for para in para_iter:
                para = para.strip()
                if len(para) > 60 and not para.lower() in _NAV_NOISE:
                    answer = para
                    break
            if answer:
                faqs.append(FaqItem(question=heading_clean, answer=answer))

    return faqs


# ── Product Data Extraction ───────────────────────────────────────────────────

def _extract_product_data(raw: dict) -> ProductData | None:
    """Extract structured product data from schema_markup."""
    for markup in raw.get("schema_markup", []):
        if markup.get("@type") == "Product":
            offers_raw = markup.get("offers", [])
            variants = []
            price_inr = None
            availability = None

            for offer in offers_raw:
                raw_price = offer.get("price")
                if raw_price is not None:
                    try:
                        price = float(raw_price)
                    except (ValueError, TypeError):
                        price = 0.0
                    avail_url = offer.get("availability", "")
                    avail = avail_url.split("/")[-1] if "/" in avail_url else avail_url
                    variants.append(
                        ProductVariant(
                            price=price,
                            url=offer.get("url", ""),
                            availability=avail,
                        )
                    )
                    if price_inr is None:
                        price_inr = price
                        availability = avail

            brand_node = markup.get("brand", {})
            brand = brand_node.get("name") if isinstance(brand_node, dict) else None

            images = markup.get("image", [])
            if isinstance(images, dict):
                image_url = images.get("url") or images.get("contentUrl")
            elif isinstance(images, list) and images:
                first = images[0]
                image_url = first.get("url") if isinstance(first, dict) else first
            else:
                image_url = None

            return ProductData(
                brand=brand,
                price_inr=price_inr,
                availability=availability,
                image_url=image_url,
                schema_description=markup.get("description", ""),
                variants=variants,
            )
    return None


# ── Media Deduplication ───────────────────────────────────────────────────────

_WIDTH_PARAM = re.compile(r"&width=\d+|width=\d+&|\?width=\d+$")


def _deduplicate_media(raw_media: list[dict]) -> list[MediaItem]:
    """
    Remove ?width=N CDN variants; keep the canonical (no width param) version.
    Preserve per-URL the best alt_text found across duplicates.
    """
    seen: dict[str, MediaItem] = {}
    for m in raw_media:
        src = m.get("src", "")
        canonical_src = _WIDTH_PARAM.sub("", src).rstrip("?&")
        alt = m.get("alt_text", "")
        if canonical_src not in seen:
            seen[canonical_src] = MediaItem(
                type=m.get("type", "image"),
                src=canonical_src,
                alt_text=alt,
                missing_alt=not bool(alt),
            )
        elif alt and not seen[canonical_src].alt_text:
            # Upgrade: overwrite with found alt_text
            seen[canonical_src] = seen[canonical_src].model_copy(
                update={"alt_text": alt, "missing_alt": False}
            )
    return list(seen.values())


# ── SEO Issue Detection ───────────────────────────────────────────────────────

def _detect_seo_issues(raw: dict, page_type: str) -> list[str]:
    """
    Detect SEO issues. Covers everything Screaming Frog checks plus:
      - title_too_short, meta_description_too_long/too_short
      - thin_content (word count)
      - OG image missing
      - Product pages without Product schema (critical for rich snippets)
    """
    issues: list[str] = []
    headings = raw.get("headings", {})
    h1s = headings.get("h1", [])

    # ── H1 ────────────────────────────────────────────────────────────────────
    if not h1s:
        issues.append("missing_h1")
    elif len(h1s) > 1:
        issues.append("duplicate_h1")

    # ── Title ─────────────────────────────────────────────────────────────────
    title = raw.get("title", "")
    if not title:
        issues.append("missing_title")
    else:
        if len(title) > 60:
            issues.append("title_too_long")
        elif len(title) < 30:
            issues.append("title_too_short")

    # ── Meta Description ──────────────────────────────────────────────────────
    meta = raw.get("meta_description", "")
    if not meta:
        issues.append("missing_meta_description")
    else:
        if len(meta) > 160:
            issues.append("meta_description_too_long")
        elif len(meta) < 70:
            issues.append("meta_description_too_short")

    # ── Images ────────────────────────────────────────────────────────────────
    media_items = raw.get("media", [])
    if any(m.get("missing_alt") for m in media_items):
        issues.append("missing_alt_text")

    # ── Canonical ─────────────────────────────────────────────────────────────
    canonical = raw.get("canonical_url", "")
    url = raw.get("url", "")
    if canonical and url and canonical.rstrip("/") != url.rstrip("/"):
        issues.append("canonical_mismatch")

    # ── Thin Content ──────────────────────────────────────────────────────────
    word_count = raw.get("word_count", 0) or 0
    if word_count < 300 and page_type not in ("homepage",):
        issues.append("thin_content")

    # ── OG Tags ───────────────────────────────────────────────────────────────
    og = raw.get("og_tags", {})
    if not og.get("og:image"):
        issues.append("missing_og_image")

    # ── Schema on Product Pages ───────────────────────────────────────────────
    if page_type == "product":
        schema_types = {m.get("@type") for m in raw.get("schema_markup", [])}
        if "Product" not in schema_types:
            issues.append("schema_missing_on_product")

    return issues


# ── Noise Filtering ───────────────────────────────────────────────────────────

def _build_image_inventory(pages: list[CanonicalPage]) -> dict:
    """
    Build an image inventory from normalized pages.

    For each page: list all images with src, current_alt (or null),
    has_alt, and inferred_context (from page title + surrounding headings).

    Returns dict matching image_inventory.json schema.
    """
    now = datetime.now(timezone.utc).isoformat()
    total_images = 0
    total_missing_alt = 0
    page_records = []

    for page in pages:
        if not page.media:
            continue

        # Build context from page title + h1 + h2 headings
        context_parts = []
        if page.title:
            context_parts.append(page.title)
        for h in page.headings.h1:
            if h and h not in context_parts:
                context_parts.append(h)
        for h in page.headings.h2:
            if h and h not in context_parts:
                context_parts.append(h)
        inferred_context = " | ".join(context_parts[:5]) if context_parts else None

        images = []
        page_missing = 0
        for media in page.media:
            if media.type != "image":
                continue
            has_alt = bool(media.alt_text)
            images.append({
                "src": media.src,
                "current_alt": media.alt_text if has_alt else None,
                "has_alt": has_alt,
                "inferred_context": inferred_context,
            })
            if not has_alt:
                page_missing += 1

        if images:
            total_images += len(images)
            total_missing_alt += page_missing
            page_records.append({
                "url": page.url,
                "image_count": len(images),
                "missing_alt_count": page_missing,
                "images": images,
            })

    return {
        "generated_at": now,
        "total_images": total_images,
        "missing_alt_count": total_missing_alt,
        "pages": page_records,
    }


def _clean_bullets(bullets: list[str]) -> list[str]:
    cleaned = []
    for b in bullets:
        stripped = b.strip()
        if stripped.lower() in _NAV_NOISE:
            continue
        if len(stripped) < 3:
            continue
        cleaned.append(stripped)
    return cleaned


# ── Core Normalizer ───────────────────────────────────────────────────────────

def normalize_page(raw: dict) -> CanonicalPage:
    """Transform a single raw crawl page record into a CanonicalPage."""
    url = raw.get("url", "")
    page_type = infer_page_type(url)
    seo_issues = _detect_seo_issues(raw, page_type)

    headings_raw = raw.get("headings", {})
    headings = Heading(
        h1=headings_raw.get("h1", []),
        h2=headings_raw.get("h2", []),
        h3=headings_raw.get("h3", []),
        h4=headings_raw.get("h4", []),
        h5=headings_raw.get("h5", []),
        h6=headings_raw.get("h6", []),
    )

    internal_links = [
        InternalLink(anchor_text=lnk.get("anchor_text", ""), destination_url=lnk["destination_url"])
        for lnk in raw.get("internal_links", [])
        if "destination_url" in lnk
    ]

    # External links: stored as dicts with destination_url key
    external_links = [
        lnk.get("destination_url", lnk.get("href", "")) if isinstance(lnk, dict) else lnk
        for lnk in raw.get("external_links", [])
        if isinstance(lnk, dict) and lnk.get("destination_url") or isinstance(lnk, str)
    ]

    media = _deduplicate_media(raw.get("media", []))
    faq_items = _extract_faqs(raw)
    product_data = _extract_product_data(raw) if page_type == "product" else None

    return CanonicalPage(
        page_type=page_type,
        url=url,
        crawled_at=raw.get("crawled_at", ""),
        source=raw.get("source", "site"),
        competitor_domain=raw.get("competitor_domain") or None,
        competitor_name=raw.get("competitor_name") or None,
        title=raw.get("title", ""),
        meta_description=raw.get("meta_description", ""),
        canonical_url=raw.get("canonical_url", ""),
        robots=raw.get("robots", ""),
        headings=headings,
        paragraphs=raw.get("paragraphs", []),
        bullet_points=_clean_bullets(raw.get("bullet_points", [])),
        faq_items=faq_items,
        word_count=raw.get("word_count", 0) or 0,
        reading_ease=raw.get("flesch_reading_ease", 0.0) or 0.0,
        internal_links=internal_links,
        external_links=external_links,
        media=media,
        schema_markup=raw.get("schema_markup", []),
        og_tags=raw.get("og_tags", {}),
        seo_issues=seo_issues,
        product_data=product_data,
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def _load_raw_pages(filepath: Path) -> list[dict]:
    if not filepath.exists():
        return []
    with open(filepath, encoding="utf-8") as f:
        return json.load(f).get("pages", [])


def _write_json(filepath: Path, payload: dict) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def run_normalizer() -> list[CanonicalPage]:
    """
    Read audit_state.json (Ecowell) + competitor_cache.json, normalize all pages.

    Writes:
      .seo-memory/structured_pages.json          — all pages combined
      .seo-memory/ecowell_structured.json         — Ecowell-only
      .seo-memory/competitors/{domain}.json       — one file per competitor domain
    """
    if not INPUT_FILE.exists():
        print(f"❌ Input not found: {INPUT_FILE}", file=sys.stderr)
        sys.exit(1)

    ecowell_raw = _load_raw_pages(INPUT_FILE)
    competitor_raw = _load_raw_pages(COMPETITOR_FILE)

    if not ecowell_raw:
        print("⚠️  No pages found in audit_state.json", file=sys.stderr)

    all_structured: list[CanonicalPage] = []
    ecowell_structured: list[CanonicalPage] = []
    # domain → pages
    competitor_buckets: dict[str, list[CanonicalPage]] = defaultdict(list)
    errors: list[str] = []

    # ── Ecowell pages ─────────────────────────────────────────────────────────
    for raw_page in ecowell_raw:
        try:
            page = normalize_page(raw_page)
            all_structured.append(page)
            ecowell_structured.append(page)
        except Exception as exc:
            url = raw_page.get("url", "<unknown>")
            errors.append(f"  ❌ {url}: {exc}")

    # ── Competitor pages ───────────────────────────────────────────────────────
    for raw_page in competitor_raw:
        try:
            page = normalize_page(raw_page)
            all_structured.append(page)
            domain = page.competitor_domain or urlparse(page.url).netloc
            competitor_buckets[domain].append(page)
        except Exception as exc:
            url = raw_page.get("url", "<unknown>")
            errors.append(f"  ❌ {url}: {exc}")

    now = datetime.now(timezone.utc).isoformat()

    # ── Write combined output ─────────────────────────────────────────────────
    _write_json(OUTPUT_FILE, {
        "structured_at": now,
        "page_count": len(all_structured),
        "ecowell_count": len(ecowell_structured),
        "competitor_count": len(all_structured) - len(ecowell_structured),
        "pages": [p.model_dump() for p in all_structured],
    })
    print(f"✅ {OUTPUT_FILE.relative_to(ROOT)}: {len(all_structured)} total pages")

    # ── Write Ecowell-only output ─────────────────────────────────────────────
    _write_json(ECOWELL_OUTPUT_FILE, {
        "structured_at": now,
        "page_count": len(ecowell_structured),
        "pages": [p.model_dump() for p in ecowell_structured],
    })
    print(f"✅ {ECOWELL_OUTPUT_FILE.relative_to(ROOT)}: {len(ecowell_structured)} Ecowell pages")

    # ── Write per-competitor outputs ──────────────────────────────────────────
    for domain, pages in sorted(competitor_buckets.items()):
        safe_name = domain.replace(".", "_")
        out_path = COMPETITORS_DIR / f"{safe_name}.json"
        _write_json(out_path, {
            "structured_at": now,
            "competitor_domain": domain,
            "page_count": len(pages),
            "pages": [p.model_dump() for p in pages],
        })
        print(f"  ↳ {out_path.relative_to(ROOT)}: {len(pages)} page(s)")

    # ── Write image inventory ──────────────────────────────────────────────
    image_inventory = _build_image_inventory(ecowell_structured)
    image_inventory_path = MEMORY_DIR / "image_inventory.json"
    _write_json(image_inventory_path, image_inventory)
    print(
        f"✅ {image_inventory_path.relative_to(ROOT)}: "
        f"{image_inventory['total_images']} images, "
        f"{image_inventory['missing_alt_count']} missing alt"
    )

    if errors:
        print(f"\n⚠️  {len(errors)} page(s) failed normalization:", file=sys.stderr)
        for e in errors:
            print(e, file=sys.stderr)

    return all_structured


if __name__ == "__main__":
    run_normalizer()
