"""
Data Prep — Pre-compute Mechanical Metrics for Subagents
=========================================================
Runs BEFORE Claude Code subagents. Enriches structured_pages.json with
per-page metrics so subagents receive pre-computed data alongside raw content.

Usage:
    cd seo-orchestrator && python -m utils.data_prep

Input:
    .seo-memory/structured_pages.json
    .seo-memory/competitor_cache.json
    config.yaml

Output:
    .seo-memory/analysis_prep.json
"""

from __future__ import annotations

import json
import logging
import re
import yaml
from collections import Counter
from pathlib import Path

from utils.extractors import (
    ENTITY_VOCABULARY,
    REFERENCE_PATTERNS,
    count_references,
    extract_entities,
    extract_entities_from_clusters,
    compute_coverage_score,
    normalize_heading,
    extract_heading_keywords,
    compute_word_count,
    compute_sentence_count,
    compute_avg_sentence_length,
    compute_readability_label,
    classify_funnel_stage,
    compute_funnel_score,
)

logger = logging.getLogger("data_prep")

ROOT = Path(__file__).parent.parent
CONFIG_PATH = ROOT / "config.yaml"


def _load_json(path: Path) -> dict | list:
    if not path.exists():
        logger.warning(f"File not found: {path}")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def _get_pages(data) -> list[dict]:
    """Extract page list from various JSON shapes."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("pages", list(data.values()))
    return []


def _all_text(page: dict) -> str:
    """Flatten all textual content from a page into a single string."""
    parts: list[str] = []

    def _collect(obj):
        if isinstance(obj, str):
            parts.append(obj)
        elif isinstance(obj, list):
            for item in obj:
                _collect(item)
        elif isinstance(obj, dict):
            for v in obj.values():
                _collect(v)

    for field in ("title", "meta_description", "headings", "sections", "paragraphs", "content"):
        _collect(page.get(field, ""))

    return " ".join(parts)


def _headings(page: dict) -> list[str]:
    """Return flat list of heading strings from a page."""
    raw = page.get("headings", [])
    result: list[str] = []

    if isinstance(raw, dict):
        for level, items in raw.items():
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, str):
                        result.append(item)
                    elif isinstance(item, dict):
                        text = item.get("text") or item.get("content") or ""
                        if text:
                            result.append(str(text))
    elif isinstance(raw, list):
        for h in raw:
            if isinstance(h, str):
                result.append(h)
            elif isinstance(h, dict):
                text = h.get("text") or h.get("content") or ""
                if text:
                    result.append(str(text))
    return result


def _product_slug_for_url(url: str, config: dict) -> str | None:
    """Match URL to a product slug from config."""
    for product in config.get("site", {}).get("products", []):
        product_url = product.get("url", "")
        if product_url and (product_url in url or url in product_url):
            return product.get("slug")
    return None


def _load_competitor_pages(memory_dir: Path, competitor_type: str | None = None,
                           product_slug: str | None = None) -> list[dict]:
    """Load competitor pages with optional filters."""
    data = _load_json(memory_dir / "competitor_cache.json")
    pages = _get_pages(data)
    if competitor_type is not None:
        pages = [p for p in pages if p.get("competitor_type") == competitor_type]
    if product_slug is not None:
        pages = [p for p in pages if p.get("product_slug") == product_slug]
    return pages


def _load_product_clusters(context_dir: Path, product_slug: str) -> dict:
    """Load keyword_clusters JSON for a product."""
    path = context_dir / product_slug / f"{product_slug}_keyword_clusters.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def prepare_analysis_data(
    structured_pages_path: Path | None = None,
    competitor_cache_path: Path | None = None,
    config: dict | None = None,
) -> dict:
    """
    Pre-compute all mechanical metrics so subagents receive enriched data.

    Returns dict with per-page:
      - entities_found, entity_gaps, coverage_score
      - readability metrics (word_count, avg_sentence_length, readability_label)
      - funnel_stage classification
      - reference_count
      - heading keywords extracted
      - competitor heading keyword pools (scoped by product_slug)
    """
    if config is None:
        config = _load_config()

    memory_dir = ROOT / config.get("output", {}).get("memory_dir", ".seo-memory")
    context_dir = ROOT / config.get("output", {}).get("context_dir", ".seo-context")

    if structured_pages_path is None:
        structured_pages_path = memory_dir / "structured_pages.json"

    own_pages = _get_pages(_load_json(structured_pages_path))
    logger.info(f"Pre-computing metrics for {len(own_pages)} pages...")

    # First pass: classify funnel stages so we can compute distribution
    stage_counter: Counter = Counter()
    page_stages: list[str] = []
    for page in own_pages:
        stage = classify_funnel_stage(page)
        stage_counter[stage] += 1
        page_stages.append(stage)

    total_pages = len(own_pages)
    enriched_pages: list[dict] = []

    for i, page in enumerate(own_pages):
        url = page.get("url", "unknown")
        text = _all_text(page)
        hdgs = _headings(page)

        # ── Product scoping ──
        product_slug = _product_slug_for_url(url, config)

        # ── Entity extraction ──
        if product_slug:
            clusters = _load_product_clusters(context_dir, product_slug)
            product_entities = extract_entities_from_clusters(clusters)
            vocabulary = list(set(ENTITY_VOCABULARY + product_entities))
        else:
            vocabulary = ENTITY_VOCABULARY
            product_entities = []

        entities_found = extract_entities(text, vocabulary)

        # Competitor entity pool for this page
        # Use editorial + product competitors for entity analysis (editorial = gold standard)
        if product_slug:
            comp_pages = (
                _load_competitor_pages(memory_dir, "product", product_slug)
                + _load_competitor_pages(memory_dir, "editorial")
            )
        else:
            comp_pages = (
                _load_competitor_pages(memory_dir, "brand")
                + _load_competitor_pages(memory_dir, "editorial")
            )

        comp_entity_counter: Counter = Counter()
        for cp in comp_pages:
            for e in extract_entities(_all_text(cp), vocabulary):
                comp_entity_counter[e] += 1

        own_entity_set = set(entities_found)
        entity_gaps = [e for e, _ in comp_entity_counter.most_common() if e not in own_entity_set]

        # ── Entity frequency (occurrences in own page, not just presence) ──
        entity_freq: Counter = Counter()
        text_lower = text.lower()
        for e in vocabulary:
            pattern = r"\b" + re.escape(e) + r"\b"
            count = len(re.findall(pattern, text_lower))
            if count:
                entity_freq[e] = count

        # ── Readability ──
        word_count = compute_word_count(text)
        sentence_count = compute_sentence_count(text)
        avg_sentence_len = compute_avg_sentence_length(text)
        readability_label = compute_readability_label(avg_sentence_len)

        # ── References ──
        reference_count = count_references(text)

        # ── Heading keywords ──
        own_heading_keywords: set[str] = set()
        for h in hdgs:
            own_heading_keywords.update(extract_heading_keywords(h))

        # ── Competitor heading keyword pool ──
        comp_keyword_pool: Counter = Counter()
        comp_heading_texts: list[str] = []
        for cp in comp_pages:
            for h in _headings(cp):
                comp_heading_texts.append(normalize_heading(h))
                for kw in extract_heading_keywords(h):
                    comp_keyword_pool[kw] += 1

        # ── Funnel ──
        funnel_stage = page_stages[i]
        funnel_score = compute_funnel_score(funnel_stage, stage_counter, total_pages)

        enriched_pages.append({
            "url": url,
            "page_type": page.get("page_type", "unknown"),
            "product_slug": product_slug,
            # Entity metrics
            "vocabulary_size": len(vocabulary),
            "entities_found": sorted(entities_found),
            "entity_count": len(entities_found),
            "entity_gaps": entity_gaps[:20],
            "coverage_score": compute_coverage_score(len(entities_found), len(vocabulary)),
            "top_by_frequency": [
                {"entity": e, "count": c}
                for e, c in entity_freq.most_common(10)
            ],
            "competitor_entity_pool": dict(comp_entity_counter.most_common(30)),
            # Readability metrics
            "word_count": word_count,
            "sentence_count": sentence_count,
            "avg_sentence_length": avg_sentence_len,
            "readability_label": readability_label,
            # References
            "reference_count": reference_count,
            # Heading keywords
            "own_heading_keywords": sorted(own_heading_keywords),
            "competitor_heading_keyword_pool": dict(comp_keyword_pool.most_common(40)),
            "competitor_heading_texts": comp_heading_texts,
            # Funnel
            "funnel_stage": funnel_stage,
            "funnel_score": funnel_score,
        })

    # Site-level funnel balance
    stage_pcts = {
        stage: round(stage_counter[stage] / max(total_pages, 1) * 100, 1)
        for stage in ("tofu", "mofu", "bofu")
    }

    output = {
        "total_pages": total_pages,
        "funnel_balance": {
            "tofu": {"count": stage_counter["tofu"], "pct": stage_pcts["tofu"]},
            "mofu": {"count": stage_counter["mofu"], "pct": stage_pcts["mofu"]},
            "bofu": {"count": stage_counter["bofu"], "pct": stage_pcts["bofu"]},
        },
        "pages": enriched_pages,
    }

    # Write output
    out_path = memory_dir / "analysis_prep.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    logger.info(f"Analysis prep written to {out_path}")

    return output


# ── CLI entry point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    result = prepare_analysis_data()
    print(f"Prepared {result['total_pages']} pages → .seo-memory/analysis_prep.json")
