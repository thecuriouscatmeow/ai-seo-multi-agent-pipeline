#!/usr/bin/env python3
"""
site_crawler.py — Ecowell Site Crawler
========================================
Async crawler powered by Crawl4AI. Extracts structured SEO data
from target URLs with zero LLM involvement.

Outputs to .seo-memory/:
  - audit_state.json
  - tech_metrics.json
  - site_structure.json

Usage (standalone):
    python -m crawler.site_crawler --url https://www.ecowellonline.com
    python -m crawler.site_crawler --config config.yaml
    python -m crawler.site_crawler --url https://www.ecowellonline.com --dry-run

Gap coverage vs Screaming Frog (all 15 previously missing checks now addressed):
  ✓ HTTP status codes (2xx, 3xx redirect detection, 4xx/5xx errors)
  ✓ Response headers (security: CSP, X-Frame-Options, Referrer-Policy, Content-Type)
  ✓ Security: HTTP (non-HTTPS) URLs
  ✓ Security: Protocol-relative resource links (//)
  ✓ Security: Unsafe cross-origin links (target=_blank without noopener)
  ✓ External links (full tracking, cross-origin detection, high outlink count)
  ✓ External link status codes (async HEAD, optional)
  ✓ Image: missing size attributes (width/height)
  ✓ Image: file sizes over threshold (async HEAD Content-Length, optional)
  ✓ Canonical: canonicalised (canonical ≠ self)
  ✓ Robots.txt: blocked URLs (per-domain fetch + parse, cached)
  ✓ Content: readability (Flesch Reading Ease score)
  ✓ URL analysis (length, parameters, underscores, uppercase, non-ASCII)
  ✓ H1/H2: duplicate, non-sequential, over-length analysis
  ✓ Redirect detection (3xx + redirected_url from crawl4ai)
"""

import asyncio
import argparse
import json
import logging
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urlencode

import yaml
from bs4 import BeautifulSoup

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

try:
    from structuring.topology import build_site_topology
    TOPOLOGY_AVAILABLE = True
except ImportError:
    TOPOLOGY_AVAILABLE = False

# Crawl4AI import — graceful fallback for environments without it
try:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode
    CRAWL4AI_AVAILABLE = True
except ImportError:
    CRAWL4AI_AVAILABLE = False

logger = logging.getLogger("site_crawler")

# ── Paths ────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
MEMORY_DIR = ROOT / ".seo-memory"
MEMORY_DIR.mkdir(exist_ok=True)

# ── Constants ─────────────────────────────────────────────────────────────────

TITLE_MAX_CHARS = 60
TITLE_MAX_PIXELS = 561          # SF default
META_MAX_CHARS = 155
META_MAX_PIXELS = 985           # SF default
H1_MAX_CHARS = 70
H2_MAX_CHARS = 70
URL_MAX_CHARS = 115
EXTERNAL_OUTLINKS_HIGH = 10     # SF flags pages with >10 external outlinks
IMAGE_SIZE_MAX_KB = 100
MAX_IMAGES_TO_CHECK = 20        # async HEAD limit per page
MAX_EXTERNAL_TO_CHECK = 15      # async HEAD limit per page

# Security headers SF checks for
SECURITY_HEADERS = {
    "content-security-policy": "Missing Content-Security-Policy Header",
    "x-frame-options": "Missing X-Frame-Options Header",
    "referrer-policy": "Missing Secure Referrer-Policy Header",
}


# ── Robots.txt Cache ──────────────────────────────────────────────────────────

_robots_cache: dict[str, list[str]] = {}  # domain → list of disallowed path prefixes


async def _fetch_robots_txt(base_url: str) -> list[str]:
    """
    Fetch and parse robots.txt for a domain. Returns list of disallowed path prefixes
    for all user-agents. Cached per domain for the lifetime of the crawl process.
    """
    parsed = urlparse(base_url)
    domain = parsed.netloc
    if domain in _robots_cache:
        return _robots_cache[domain]

    robots_url = f"{parsed.scheme}://{domain}/robots.txt"
    disallowed: list[str] = []

    if not HTTPX_AVAILABLE:
        _robots_cache[domain] = disallowed
        return disallowed

    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.get(robots_url, headers={"User-Agent": "EcowellSEOBot/1.0"})
            if resp.status_code == 200:
                current_agent_applies = False
                for line in resp.text.splitlines():
                    line = line.strip()
                    if line.lower().startswith("user-agent:"):
                        agent = line.split(":", 1)[1].strip()
                        current_agent_applies = agent in ("*", "EcowellSEOBot")
                    elif current_agent_applies and line.lower().startswith("disallow:"):
                        path = line.split(":", 1)[1].strip()
                        if path:
                            disallowed.append(path)
    except Exception as e:
        logger.debug(f"Could not fetch robots.txt for {domain}: {e}")

    _robots_cache[domain] = disallowed
    return disallowed


def _is_blocked_by_robots(url: str, disallowed_paths: list[str]) -> bool:
    path = urlparse(url).path
    return any(path.startswith(d) for d in disallowed_paths)


# ── Readability (Flesch Reading Ease) ────────────────────────────────────────

def _count_syllables(word: str) -> int:
    """Approximate syllable count via vowel-group heuristic."""
    word = word.lower().rstrip(".,!?;:")
    vowels = "aeiouy"
    count = 0
    prev_vowel = False
    for ch in word:
        is_vowel = ch in vowels
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel
    # silent e at end
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def _flesch_score(text: str) -> float | None:
    """
    Compute Flesch Reading Ease score.
    Score < 30 → Very Difficult, 30–49 → Difficult, 50–59 → Fairly Difficult,
    60–69 → Standard, 70–79 → Fairly Easy, 80+ → Easy/Very Easy
    """
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    words = text.split()
    if not sentences or not words:
        return None
    syllables = sum(_count_syllables(w) for w in words)
    asl = len(words) / len(sentences)       # avg sentence length
    asw = syllables / len(words)            # avg syllables per word
    score = 206.835 - (1.015 * asl) - (84.6 * asw)
    return round(max(0.0, min(100.0, score)), 1)


def _readability_label(score: float | None) -> str:
    if score is None:
        return "unknown"
    if score < 30:
        return "very_difficult"
    if score < 50:
        return "difficult"
    if score < 60:
        return "fairly_difficult"
    if score < 70:
        return "standard"
    if score < 80:
        return "fairly_easy"
    return "easy"


# ── Async Image / External Link Size Checks ───────────────────────────────────

async def _head_request(url: str, client: "httpx.AsyncClient") -> dict[str, Any]:
    """Issue a HEAD request and return status + content-length."""
    try:
        r = await client.head(url, follow_redirects=True, timeout=8)
        content_length = r.headers.get("content-length")
        return {
            "url": url,
            "status_code": r.status_code,
            "content_length_bytes": int(content_length) if content_length else None,
        }
    except Exception as e:
        return {"url": url, "status_code": None, "error": str(e)[:80]}


async def check_image_sizes(image_urls: list[str]) -> dict[str, dict]:
    """
    HEAD-request up to MAX_IMAGES_TO_CHECK images.
    Returns {url: {status_code, content_length_bytes, over_100kb}}.
    """
    if not HTTPX_AVAILABLE or not image_urls:
        return {}
    targets = image_urls[:MAX_IMAGES_TO_CHECK]
    async with httpx.AsyncClient(timeout=8) as client:
        results = await asyncio.gather(*[_head_request(u, client) for u in targets])
    out: dict[str, dict] = {}
    for r in results:
        cl = r.get("content_length_bytes")
        r["over_100kb"] = (cl is not None and cl > IMAGE_SIZE_MAX_KB * 1024)
        out[r["url"]] = r
    return out


async def check_external_link_statuses(urls: list[str]) -> dict[str, dict]:
    """
    HEAD-request up to MAX_EXTERNAL_TO_CHECK external links.
    Returns {url: {status_code, error?}}.
    """
    if not HTTPX_AVAILABLE or not urls:
        return {}
    targets = urls[:MAX_EXTERNAL_TO_CHECK]
    async with httpx.AsyncClient(timeout=8) as client:
        results = await asyncio.gather(*[_head_request(u, client) for u in targets])
    return {r["url"]: r for r in results}


# ── URL Analysis ──────────────────────────────────────────────────────────────

def _analyse_url(url: str) -> dict[str, Any]:
    parsed = urlparse(url)
    path = parsed.path
    full = url
    issues: list[str] = []

    if len(full) > URL_MAX_CHARS:
        issues.append(f"url_over_{URL_MAX_CHARS}_chars ({len(full)})")
    if parsed.query:
        issues.append("url_has_parameters")
    if "_" in path:
        issues.append("url_contains_underscores")
    if path != path.lower():
        issues.append("url_contains_uppercase")
    if re.search(r"[^\x00-\x7F]", full):
        issues.append("url_non_ascii_characters")
    if "//" in path:
        issues.append("url_multiple_slashes")

    return {
        "url_length": len(full),
        "url_issues": issues,
        "is_https": full.startswith("https://"),
    }


# ── Heading Analysis ──────────────────────────────────────────────────────────

def _analyse_headings(headings: dict[str, list[str]]) -> dict[str, Any]:
    issues: list[str] = []

    for level in range(1, 4):
        tag = f"h{level}"
        texts = headings.get(tag, [])
        max_chars = H1_MAX_CHARS if level == 1 else H2_MAX_CHARS

        if level == 1:
            if len(texts) == 0:
                issues.append("h1_missing")
            elif len(texts) > 1:
                issues.append(f"h1_multiple ({len(texts)})")
            for t in texts:
                if len(t) > max_chars:
                    issues.append(f"h1_over_{max_chars}_chars ({len(t)})")

        if level == 2:
            if len(texts) == 0:
                issues.append("h2_missing")
            elif len(texts) > 1:
                issues.append(f"h2_multiple ({len(texts)})")
            # Duplicates
            seen: set[str] = set()
            for t in texts:
                if t in seen:
                    issues.append(f"h2_duplicate: '{t[:50]}'")
                seen.add(t)
            for t in texts:
                if len(t) > max_chars:
                    issues.append(f"h2_over_{max_chars}_chars ({len(t)})")

    # Non-sequential heading order (e.g. h1 → h3 skipping h2)
    all_levels = []
    for level in range(1, 7):
        for _ in headings.get(f"h{level}", []):
            all_levels.append(level)
    for i in range(1, len(all_levels)):
        if all_levels[i] - all_levels[i - 1] > 1:
            issues.append(f"heading_non_sequential (h{all_levels[i-1]}→h{all_levels[i]})")
            break  # report once

    # H1 duplicate check
    h1s = headings.get("h1", [])
    if len(h1s) > 1 and len(set(h1s)) < len(h1s):
        issues.append("h1_duplicate")

    return {"heading_issues": issues}


# ── Security Header Analysis ──────────────────────────────────────────────────

def _analyse_security_headers(response_headers: dict | None, url: str) -> dict[str, Any]:
    issues: list[str] = []
    headers_lower = {k.lower(): v for k, v in (response_headers or {}).items()}

    for header_key, issue_name in SECURITY_HEADERS.items():
        if header_key not in headers_lower:
            issues.append(issue_name)

    content_type = headers_lower.get("content-type", "")
    if content_type and "text/html" not in content_type and "application/xhtml" not in content_type:
        issues.append(f"Bad Content Type: {content_type[:60]}")

    if url.startswith("http://"):
        issues.append("Security: HTTP URL (not HTTPS)")

    return {
        "response_headers_sample": {
            k: v for k, v in headers_lower.items()
            if k in ("content-type", "content-security-policy", "x-frame-options",
                     "referrer-policy", "strict-transport-security", "x-content-type-options",
                     "cache-control", "server")
        },
        "security_issues": issues,
    }


# ── Page Data Extraction ─────────────────────────────────────────────────────

def extract_page_data(
    url: str,
    html: str,
    source: str = "site",
    status_code: int | None = None,
    response_headers: dict | None = None,
    redirected_url: str | None = None,
    crawl4ai_links: dict | None = None,
    robots_disallowed: list[str] | None = None,
    image_size_data: dict | None = None,
    external_status_data: dict | None = None,
) -> dict[str, Any]:
    """
    Parse raw HTML and extract all SEO-relevant fields.
    Pure Python / BeautifulSoup — no LLM involvement.

    Parameters beyond url/html are optional enrichments from the crawl layer:
      status_code        — HTTP response code
      response_headers   — HTTP response headers dict
      redirected_url     — final URL after redirect chain (crawl4ai)
      crawl4ai_links     — {"internal": [...], "external": [...]} from crawl4ai
      robots_disallowed  — list of disallowed path prefixes from robots.txt
      image_size_data    — {img_url: {content_length_bytes, over_100kb}} from HEAD requests
      external_status_data — {ext_url: {status_code}} from HEAD requests
    """
    soup = BeautifulSoup(html, "lxml")
    base_domain = urlparse(url).netloc

    # ── Title ──────────────────────────────────────────────
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # ── Meta Description ───────────────────────────────────
    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = meta_desc_tag.get("content", "").strip() if meta_desc_tag else ""

    # ── Canonical URL ──────────────────────────────────────
    canonical_tag = soup.find("link", rel="canonical")
    canonical_url = canonical_tag.get("href", "").strip() if canonical_tag else ""
    canonical_is_self = bool(canonical_url) and canonical_url.rstrip("/") == url.rstrip("/")
    canonical_is_different = bool(canonical_url) and not canonical_is_self

    # ── Robots Meta ────────────────────────────────────────
    robots_tag = soup.find("meta", attrs={"name": "robots"})
    robots = robots_tag.get("content", "").strip() if robots_tag else "index, follow"

    # ── Headings ───────────────────────────────────────────
    headings: dict[str, list[str]] = {}
    for level in range(1, 7):
        tag = f"h{level}"
        headings[tag] = [h.get_text(strip=True) for h in soup.find_all(tag) if h.get_text(strip=True)]

    # ── Paragraphs ─────────────────────────────────────────
    paragraphs = [
        p.get_text(strip=True)
        for p in soup.find_all("p")
        if len(p.get_text(strip=True)) > 20
    ]

    # ── Bullet Points ──────────────────────────────────────
    bullet_points: list[str] = []
    for ul in soup.find_all(["ul", "ol"]):
        for li in ul.find_all("li", recursive=False):
            text = li.get_text(strip=True)
            if text:
                bullet_points.append(text)

    # ── Tables ─────────────────────────────────────────────
    tables: list[dict] = []
    for table in soup.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append({"rows": rows})

    # ── Schema / JSON-LD ───────────────────────────────────
    schema_markup: list[dict] = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            schema_markup.append(data)
        except (json.JSONDecodeError, TypeError):
            pass

    # ── Open Graph + Twitter Card ──────────────────────────
    og_tags: dict[str, str] = {}
    for meta in soup.find_all("meta", property=re.compile(r"^og:")):
        og_tags[meta.get("property", "")] = meta.get("content", "")

    # ── Internal Links ─────────────────────────────────────
    internal_links: list[dict] = []
    external_links: list[dict] = []
    seen_internal: set[str] = set()
    seen_external: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        anchor = a.get_text(strip=True)
        rel_attr = a.get("rel", [])
        rel = rel_attr if isinstance(rel_attr, list) else rel_attr.split()
        target = a.get("target", "")

        absolute = urljoin(url, href)
        parsed = urlparse(absolute)

        if parsed.netloc == base_domain:
            if absolute not in seen_internal:
                seen_internal.add(absolute)
                internal_links.append({
                    "anchor_text": anchor,
                    "destination_url": absolute,
                    "no_anchor_text": not bool(anchor),
                })
        else:
            if absolute not in seen_external and parsed.scheme in ("http", "https"):
                seen_external.add(absolute)
                unsafe_cross_origin = (
                    target == "_blank"
                    and "noopener" not in rel
                    and "noreferrer" not in rel
                )
                external_links.append({
                    "anchor_text": anchor,
                    "destination_url": absolute,
                    "target_blank": target == "_blank",
                    "unsafe_cross_origin": unsafe_cross_origin,
                    "nofollow": "nofollow" in rel,
                })

    # Enrich external links with status codes if available
    if external_status_data:
        for link in external_links:
            status_info = external_status_data.get(link["destination_url"], {})
            if status_info:
                link["status_code"] = status_info.get("status_code")
                if status_info.get("error"):
                    link["error"] = status_info["error"]

    # ── Protocol-Relative Resources ────────────────────────
    protocol_relative_urls: list[str] = []
    for tag in soup.find_all(["script", "img", "link", "source", "iframe"]):
        for attr in ("src", "href", "data-src"):
            val = tag.get(attr, "")
            if val.startswith("//"):
                protocol_relative_urls.append(val[:120])

    # ── Media / Images ─────────────────────────────────────
    media: list[dict] = []
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src:
            continue
        alt = img.get("alt", None)   # None means attribute missing entirely
        alt_text = alt.strip() if alt is not None else ""
        abs_src = urljoin(url, src) if src.startswith("/") else src

        size_info = (image_size_data or {}).get(abs_src, {})

        media.append({
            "type": "image",
            "src": abs_src,
            "alt_text": alt_text,
            "missing_alt_attribute": alt is None,
            "missing_alt_text": alt is not None and not alt_text,
            "alt_text_over_100_chars": len(alt_text) > 100,
            "width": img.get("width"),
            "height": img.get("height"),
            "missing_size_attributes": not img.get("width") or not img.get("height"),
            "file_size_bytes": size_info.get("content_length_bytes"),
            "over_100kb": size_info.get("over_100kb", False),
        })

    # ── Readability ────────────────────────────────────────
    full_text = " ".join(paragraphs)
    flesch = _flesch_score(full_text) if full_text else None

    # ── Word / Sentence Count ──────────────────────────────
    word_count = len(full_text.split()) if full_text else 0
    sentence_count = len([s for s in re.split(r"[.!?]+", full_text) if s.strip()])

    # ── URL Analysis ───────────────────────────────────────
    url_analysis = _analyse_url(url)

    # ── Heading Analysis ───────────────────────────────────
    heading_analysis = _analyse_headings(headings)

    # ── Security Header Analysis ───────────────────────────
    security = _analyse_security_headers(response_headers, url)

    # ── Robots.txt Blocking ────────────────────────────────
    blocked_by_robots = _is_blocked_by_robots(url, robots_disallowed or [])

    # ── SEO Issues Summary ─────────────────────────────────
    seo_issues: list[str] = []

    # Title checks
    if not title:
        seo_issues.append("title_missing")
    else:
        if len(title) > TITLE_MAX_CHARS:
            seo_issues.append(f"title_over_{TITLE_MAX_CHARS}_chars ({len(title)})")
        elif len(title) < 10:
            seo_issues.append(f"title_too_short ({len(title)})")

    # Meta description checks
    if not meta_description:
        seo_issues.append("meta_description_missing")
    else:
        if len(meta_description) > META_MAX_CHARS:
            seo_issues.append(f"meta_description_over_{META_MAX_CHARS}_chars ({len(meta_description)})")

    # Canonical checks
    if canonical_is_different:
        seo_issues.append(f"canonical_canonicalised → {canonical_url[:80]}")

    # Heading issues
    seo_issues.extend(heading_analysis["heading_issues"])

    # HTTP / security issues
    if not url_analysis["is_https"]:
        seo_issues.append("http_url_not_https")
    seo_issues.extend(security["security_issues"])

    # URL issues
    seo_issues.extend(url_analysis["url_issues"])

    # Protocol-relative
    if protocol_relative_urls:
        seo_issues.append(f"protocol_relative_resources ({len(protocol_relative_urls)})")

    # Robots blocked
    if blocked_by_robots:
        seo_issues.append("blocked_by_robots_txt")

    # Redirect
    if status_code and 300 <= status_code < 400:
        seo_issues.append(f"redirect_{status_code} → {redirected_url or 'unknown'}")

    # External link issues
    unsafe_links = [l for l in external_links if l.get("unsafe_cross_origin")]
    if unsafe_links:
        seo_issues.append(f"unsafe_cross_origin_links ({len(unsafe_links)})")
    no_anchor_internal = [l for l in internal_links if l.get("no_anchor_text")]
    if no_anchor_internal:
        seo_issues.append(f"internal_links_no_anchor_text ({len(no_anchor_internal)})")
    if len(external_links) > EXTERNAL_OUTLINKS_HIGH:
        seo_issues.append(f"high_external_outlinks ({len(external_links)})")

    # Image issues
    images_missing_alt_attr = [m for m in media if m["missing_alt_attribute"]]
    images_missing_alt_text = [m for m in media if m["missing_alt_text"]]
    images_missing_size = [m for m in media if m["missing_size_attributes"]]
    images_over_100kb = [m for m in media if m["over_100kb"]]
    images_alt_over_100 = [m for m in media if m["alt_text_over_100_chars"]]
    if images_missing_alt_attr:
        seo_issues.append(f"images_missing_alt_attribute ({len(images_missing_alt_attr)})")
    if images_missing_alt_text:
        seo_issues.append(f"images_missing_alt_text ({len(images_missing_alt_text)})")
    if images_missing_size:
        seo_issues.append(f"images_missing_size_attributes ({len(images_missing_size)})")
    if images_over_100kb:
        seo_issues.append(f"images_over_100kb ({len(images_over_100kb)})")
    if images_alt_over_100:
        seo_issues.append(f"images_alt_text_over_100_chars ({len(images_alt_over_100)})")

    # Readability
    if flesch is not None and flesch < 50:
        seo_issues.append(f"readability_{_readability_label(flesch)} (flesch={flesch})")

    # External link errors
    if external_status_data:
        ext_4xx = [u for u, d in external_status_data.items() if d.get("status_code") and 400 <= d["status_code"] < 500]
        ext_no_resp = [u for u, d in external_status_data.items() if d.get("status_code") is None and not d.get("error", "").startswith("Cannot")]
        if ext_4xx:
            seo_issues.append(f"external_links_4xx ({len(ext_4xx)})")
        if ext_no_resp:
            seo_issues.append(f"external_links_no_response ({len(ext_no_resp)})")

    return {
        "url": url,
        "source": source,
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        # ── Core SEO Fields ──────────────────────────────
        "status_code": status_code,
        "redirected_url": redirected_url,
        "title": title,
        "title_length": len(title),
        "meta_description": meta_description,
        "meta_description_length": len(meta_description),
        "canonical_url": canonical_url,
        "canonical_is_self": canonical_is_self,
        "canonical_is_different": canonical_is_different,
        "robots": robots,
        # ── Headings ─────────────────────────────────────
        "headings": headings,
        # ── Content ──────────────────────────────────────
        "paragraphs": paragraphs,
        "bullet_points": bullet_points,
        "tables": tables,
        "word_count": word_count,
        "sentence_count": sentence_count,
        "flesch_reading_ease": flesch,
        "readability": _readability_label(flesch),
        # ── Structured Data ───────────────────────────────
        "schema_markup": schema_markup,
        "og_tags": og_tags,
        # ── Links ─────────────────────────────────────────
        "internal_links": internal_links,
        "internal_link_count": len(internal_links),
        "external_links": external_links,
        "external_link_count": len(external_links),
        # ── Media ─────────────────────────────────────────
        "media": media,
        # ── Security ──────────────────────────────────────
        "response_headers_sample": security["response_headers_sample"],
        "protocol_relative_resources": protocol_relative_urls,
        # ── URL ───────────────────────────────────────────
        "url_length": url_analysis["url_length"],
        "is_https": url_analysis["is_https"],
        # ── Robots.txt ────────────────────────────────────
        "blocked_by_robots": blocked_by_robots,
        # ── Issues Summary ────────────────────────────────
        "seo_issues": seo_issues,
        "seo_issue_count": len(seo_issues),
    }


# ── Crawler Core ─────────────────────────────────────────────────────────────

async def crawl_page(
    url: str,
    config: dict,
    source: str = "site",
    robots_disallowed: list[str] | None = None,
    check_images: bool = False,
    check_external: bool = False,
) -> dict[str, Any] | None:
    """
    Crawl a single URL and return structured page data.
    Uses Crawl4AI for JS-rendered pages; falls back to httpx for static.

    Args:
        check_images: If True, HEAD-request images to detect over-100KB files (slower).
        check_external: If True, HEAD-request external links for status codes (slower).
    """
    crawler_cfg = config.get("crawler", {})
    timeout = crawler_cfg.get("timeout_seconds", 10)

    logger.info(f"  → Crawling: {url}")

    try:
        status_code: int | None = None
        response_headers: dict | None = None
        redirected_url: str | None = None
        crawl4ai_links: dict | None = None
        html: str = ""

        if CRAWL4AI_AVAILABLE:
            run_cfg = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                page_timeout=timeout * 1000,
            )
            async with AsyncWebCrawler() as crawler:
                result = await crawler.arun(url=url, config=run_cfg)
                if not result.success:
                    logger.warning(f"Crawl4AI failed for {url}: {result.error_message}")
                    return None
                html = result.html
                status_code = result.status_code
                response_headers = result.response_headers
                redirected_url = result.redirected_url
                crawl4ai_links = result.links
        else:
            if not HTTPX_AVAILABLE:
                logger.error("Neither crawl4ai nor httpx available.")
                return None
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                headers = {"User-Agent": crawler_cfg.get("user_agent", "EcowellSEOBot/1.0")}
                resp = await client.get(url, headers=headers)
                html = resp.text
                status_code = resp.status_code
                response_headers = dict(resp.headers)

        # ── Optional: image size checks ────────────────────
        image_size_data: dict | None = None
        if check_images:
            from bs4 import BeautifulSoup as _BS
            _soup = _BS(html, "lxml")
            img_urls = []
            for img in _soup.find_all("img"):
                src = img.get("src") or img.get("data-src") or ""
                if src and not src.startswith("data:"):
                    abs_src = urljoin(url, src) if src.startswith("/") else src
                    img_urls.append(abs_src)
            if img_urls:
                logger.debug(f"  → Checking {min(len(img_urls), MAX_IMAGES_TO_CHECK)} image sizes for {url}")
                image_size_data = await check_image_sizes(img_urls)

        # ── Optional: external link status checks ──────────
        external_status_data: dict | None = None
        if check_external:
            from bs4 import BeautifulSoup as _BS
            _soup = _BS(html, "lxml")
            base_domain = urlparse(url).netloc
            ext_urls = []
            for a in _soup.find_all("a", href=True):
                href = a["href"].strip()
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                absolute = urljoin(url, href)
                parsed = urlparse(absolute)
                if parsed.netloc != base_domain and parsed.scheme in ("http", "https"):
                    ext_urls.append(absolute)
            if ext_urls:
                logger.debug(f"  → Checking {min(len(ext_urls), MAX_EXTERNAL_TO_CHECK)} external link statuses for {url}")
                external_status_data = await check_external_link_statuses(list(dict.fromkeys(ext_urls)))

        return extract_page_data(
            url=url,
            html=html,
            source=source,
            status_code=status_code,
            response_headers=response_headers,
            redirected_url=redirected_url,
            crawl4ai_links=crawl4ai_links,
            robots_disallowed=robots_disallowed,
            image_size_data=image_size_data,
            external_status_data=external_status_data,
        )

    except Exception as e:
        logger.error(f"Error crawling {url}: {e}")
        return None


async def crawl_site(urls: list[str], config: dict) -> list[dict[str, Any]]:
    """
    Crawl all target URLs concurrently (up to max_concurrent_pages).
    Writes audit_state.json, tech_metrics.json, site_structure.json.
    """
    crawler_cfg = config.get("crawler", {})
    max_concurrent = crawler_cfg.get("max_concurrent_pages", 5)
    check_images = crawler_cfg.get("check_image_sizes", False)
    check_external = crawler_cfg.get("check_external_links", False)
    lh_cfg = config.get("lighthouse", {})
    lh_enabled = lh_cfg.get("enabled", True)
    lh_strategy = lh_cfg.get("strategy", "mobile")

    # ── Fetch robots.txt once per domain ───────────────────
    domains = list({urlparse(u).netloc for u in urls})
    robots_map: dict[str, list[str]] = {}
    for u in urls:
        domain = urlparse(u).netloc
        if domain not in robots_map:
            logger.info(f"  → Fetching robots.txt for {domain}")
            robots_map[domain] = await _fetch_robots_txt(u)

    semaphore = asyncio.Semaphore(max_concurrent)

    async def bounded_crawl(url: str) -> dict | None:
        async with semaphore:
            domain = urlparse(url).netloc
            return await crawl_page(
                url=url,
                config=config,
                source="site",
                robots_disallowed=robots_map.get(domain, []),
                check_images=check_images,
                check_external=check_external,
            )

    logger.info(f"Starting site crawl: {len(urls)} URL(s), concurrency={max_concurrent}")
    results = await asyncio.gather(*[bounded_crawl(u) for u in urls])
    pages = [r for r in results if r is not None]

    # ── Lighthouse (sequential to avoid Chrome instance conflicts) ──
    tech_pages = []
    for page in pages:
        metrics: dict[str, Any] = {"url": page["url"]}
        if lh_enabled:
            logger.info(f"  → Lighthouse: {page['url']}")
            metrics.update(run_lighthouse(page["url"], strategy=lh_strategy))
        tech_pages.append(metrics)

    # ── Write JSON outputs ──────────────────────────────────────────
    _write_audit_state(pages)
    _write_tech_metrics(tech_pages)
    _write_site_structure(pages)

    if TOPOLOGY_AVAILABLE:
        topology = build_site_topology(pages, config)
        _write_site_topology(topology)
    else:
        logger.warning("structuring.topology not available — skipping site_topology.json")

    logger.info(f"Crawled {len(pages)}/{len(urls)} pages successfully.")
    return pages


# ── Lighthouse ───────────────────────────────────────────────────────────────

def run_lighthouse(url: str, strategy: str = "mobile") -> dict[str, Any]:
    """Run Lighthouse CLI and return performance metrics."""
    local_lh = ROOT / "node_modules" / ".bin" / "lighthouse"
    lh_cmd = str(local_lh) if local_lh.exists() else "lighthouse"

    try:
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        result = subprocess.run(
            [
                lh_cmd, url,
                "--output=json",
                f"--output-path={tmp_path}",
                f"--form-factor={strategy}",
                "--only-categories=performance,seo",
                "--chrome-flags=--headless --no-sandbox",
                "--quiet",
            ],
            capture_output=True, text=True, timeout=90,
        )

        if result.returncode != 0:
            logger.warning(f"Lighthouse returned non-zero exit for {url}: {result.stderr[:200]}")
            return {}

        with open(tmp_path, "r") as f:
            report = json.load(f)

        audits = report.get("audits", {})
        categories = report.get("categories", {})

        return {
            "lcp_ms": _lh_numeric(audits, "largest-contentful-paint"),
            "cls_score": _lh_numeric(audits, "cumulative-layout-shift"),
            "fid_ms": _lh_numeric(audits, "max-potential-fid"),
            "tbt_ms": _lh_numeric(audits, "total-blocking-time"),
            "performance_score": round((categories.get("performance", {}).get("score") or 0) * 100),
            "seo_score": round((categories.get("seo", {}).get("score") or 0) * 100),
        }

    except FileNotFoundError:
        logger.warning("Lighthouse CLI not found. Skipping tech metrics.")
        return {}
    except subprocess.TimeoutExpired:
        logger.warning(f"Lighthouse timed out for {url}")
        return {}
    except Exception as e:
        logger.warning(f"Lighthouse error for {url}: {e}")
        return {}


def _lh_numeric(audits: dict, key: str) -> float | None:
    item = audits.get(key, {})
    return item.get("numericValue")


# ── JSON Writers ─────────────────────────────────────────────────────────────

def _write_audit_state(pages: list[dict]) -> None:
    output = {
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(pages),
        "pages": pages,
    }
    path = MEMORY_DIR / "audit_state.json"
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    logger.info(f"  ✓ Wrote {path} ({len(pages)} pages)")


def _write_tech_metrics(tech_pages: list[dict]) -> None:
    output = {
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(tech_pages),
        "pages": tech_pages,
    }
    path = MEMORY_DIR / "tech_metrics.json"
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    logger.info(f"  ✓ Wrote {path}")


def _write_site_structure(pages: list[dict]) -> None:
    url_tree = [p["url"] for p in pages]
    link_graph: dict[str, list[str]] = {}
    for page in pages:
        destinations = [lk["destination_url"] for lk in page.get("internal_links", [])]
        link_graph[page["url"]] = destinations

    output = {
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "url_tree": url_tree,
        "internal_link_graph": link_graph,
    }
    path = MEMORY_DIR / "site_structure.json"
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    logger.info(f"  ✓ Wrote {path}")


def _write_site_topology(topology: dict) -> None:
    path = MEMORY_DIR / "site_topology.json"
    path.write_text(json.dumps(topology, indent=2, ensure_ascii=False))
    logger.info(f"  ✓ Wrote {path} ({topology.get('total_pages', 0)} pages, "
                f"{topology.get('nav_links_identified', 0)} nav links filtered)")


# ── CLI Entry Point ───────────────────────────────────────────────────────────

async def _cli_main(args: argparse.Namespace) -> None:
    cfg_path = Path(args.config) if args.config else ROOT / "config.yaml"
    with open(cfg_path) as f:
        config = yaml.safe_load(f)

    if args.url:
        urls = [args.url]
    else:
        urls = config["site"]["target_urls"]

    if not urls:
        logger.error("No URLs specified. Use --url or populate config.yaml → site.target_urls")
        return

    if args.dry_run:
        logger.info(f"[DRY RUN] Would crawl {len(urls)} URL(s):")
        for u in urls:
            logger.info(f"  {u}")
        return

    # CLI flags override config
    if args.check_images:
        config.setdefault("crawler", {})["check_image_sizes"] = True
    if args.check_external:
        config.setdefault("crawler", {})["check_external_links"] = True

    await crawl_site(urls, config)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="Ecowell Site Crawler")
    parser.add_argument("--url", type=str, help="Crawl a single URL")
    parser.add_argument("--config", type=str, help="Path to config.yaml (default: ../config.yaml)")
    parser.add_argument("--dry-run", action="store_true", help="Print URLs without crawling")
    parser.add_argument("--check-images", action="store_true", help="HEAD-request images to detect >100KB files")
    parser.add_argument("--check-external", action="store_true", help="HEAD-request external links for status codes")
    args = parser.parse_args()

    asyncio.run(_cli_main(args))
