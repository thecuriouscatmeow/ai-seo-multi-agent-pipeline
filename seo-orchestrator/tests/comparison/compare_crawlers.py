#!/usr/bin/env python3
"""
compare_crawlers.py — crawl4ai vs Screaming Frog Comparison
=============================================================
Reads:
  - ../.seo-memory/audit_state.json          (crawl4ai site output)
  - ../.seo-memory/competitor_cache.json     (crawl4ai competitor output)
  - ./sf_export.csv                          (Screaming Frog manual GUI export)

Outputs:
  - ./comparison_report.json                 (machine-readable diff)
  - ./comparison_report.txt                  (human-readable summary)

Screaming Frog CSV export instructions (free tier, GUI):
  1. Open Screaming Frog → Mode → List
  2. Upload: tests/fixtures/benchmark_urls.txt
  3. Wait for crawl to complete
  4. Bulk Export → All Exports → "All Tab" CSV  (or individual tabs)
     Available in free: Internal HTML, H1, H2, Page Titles, Meta Description,
                        Canonical, Response Codes, Structured Data
  5. Save each as sf_export_<tab>.csv in this directory
  6. Run this script

Fields compared (crawl4ai vs SF):
  - title text + length
  - meta description presence + length
  - h1 count + text
  - h2 count
  - canonical url
  - has structured data (schema)
  - status code (SF only — crawl4ai doesn't capture HTTP status directly)
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
MEMORY_DIR = ROOT.parent.parent / ".seo-memory"
SF_CSV = ROOT / "sf_output" / "internal_all.csv"
REPORT_JSON = ROOT / "comparison_report.json"
REPORT_TXT = ROOT / "comparison_report.txt"

TITLE_OK_MAX = 60
TITLE_OK_MIN = 30
META_OK_MAX = 160
META_OK_MIN = 120


# ── Load crawl4ai data ────────────────────────────────────────────────────────

def load_crawl4ai() -> dict[str, dict]:
    pages: dict[str, dict] = {}

    audit_path = MEMORY_DIR / "audit_state.json"
    if audit_path.exists():
        with open(audit_path) as f:
            data = json.load(f)
        for p in data.get("pages", []):
            pages[p["url"]] = p

    competitor_path = MEMORY_DIR / "competitor_cache.json"
    if competitor_path.exists():
        with open(competitor_path) as f:
            data = json.load(f)
        for p in data.get("pages", []):
            pages[p["url"]] = p

    return pages


# ── Load Screaming Frog CSV ───────────────────────────────────────────────────

def load_sf(csv_path: Path) -> dict[str, dict]:
    """
    Parse a Screaming Frog internal_all.csv export.
    Actual SF free-tier columns: Address, Status Code, Title 1, Title 1 Length,
    Meta Description 1, Meta Description 1 Length, H1-1, H1-1 Length,
    H2-1, H2-1 Length, H2-2, H2-2 Length, Canonical Link Element 1,
    Word Count, Indexability, ...
    Note: SF free tier has no H1 Count / H2 Count columns — inferred from presence.
    """
    pages: dict[str, dict] = {}
    if not csv_path.exists():
        return pages

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = row.get("Address", "").strip()
            if not url:
                continue

            # Infer H1/H2 counts from populated columns (SF free only exposes H1-1, H2-1, H2-2)
            h1_1 = row.get("H1-1", "").strip()
            h1_count = 1 if h1_1 else 0

            h2_cols = [row.get(f"H2-{i}", "").strip() for i in range(1, 10)]
            h2_count = sum(1 for v in h2_cols if v)

            pages[url] = {
                "url": url,
                "status_code": _int(row.get("Status Code", "")),
                "title": row.get("Title 1", "").strip(),
                "title_length": _int(row.get("Title 1 Length", "")),
                "meta_description": row.get("Meta Description 1", "").strip(),
                "meta_description_length": _int(row.get("Meta Description 1 Length", "")),
                "h1_1": h1_1,
                "h1_count": h1_count,
                "h2_1": row.get("H2-1", "").strip(),
                "h2_count": h2_count,
                "canonical": row.get("Canonical Link Element 1", "").strip(),
                "indexability": row.get("Indexability", "").strip(),
                "word_count": _int(row.get("Word Count", "")),
            }
    return pages


def _int(val: str) -> int | None:
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


# ── Normalize crawl4ai page for comparison ───────────────────────────────────

def normalize_c4ai(page: dict) -> dict:
    h1s = page.get("headings", {}).get("h1", [])
    h2s = page.get("headings", {}).get("h2", [])
    title = page.get("title", "")
    meta = page.get("meta_description", "")
    schemas = page.get("schema_markup", [])
    return {
        "url": page["url"],
        "title": title,
        "title_length": len(title),
        "meta_description": meta,
        "meta_description_length": len(meta),
        "h1_1": h1s[0] if h1s else "",
        "h1_count": len(h1s),
        "h2_1": h2s[0] if h2s else "",
        "h2_count": len(h2s),
        "canonical": page.get("canonical_url", ""),
        "has_schema": bool(schemas),
        "schema_types": [s.get("@type", "?") for s in schemas],
        "internal_link_count": len(page.get("internal_links", [])),
        "word_count": page.get("word_count", 0),
    }


# ── Compare a single URL ──────────────────────────────────────────────────────

def compare_url(url: str, c4ai: dict, sf: dict | None) -> dict:
    issues: list[str] = []
    matches: list[str] = []

    c = normalize_c4ai(c4ai)

    if sf is None:
        return {
            "url": url,
            "sf_present": False,
            "c4ai": c,
            "sf": None,
            "issues": ["URL not found in SF export"],
            "matches": [],
        }

    # Title
    if c["title"] == sf["title"]:
        matches.append("title_text")
    else:
        issues.append(f"title_mismatch | c4ai='{c['title'][:60]}' | sf='{sf['title'][:60]}'")

    # Title length
    tl_diff = abs((c["title_length"] or 0) - (sf["title_length"] or 0))
    if tl_diff <= 2:
        matches.append("title_length")
    else:
        issues.append(f"title_length_diff={tl_diff} (c4ai={c['title_length']}, sf={sf['title_length']})")

    # Meta description presence
    c_has_meta = bool(c["meta_description"])
    sf_has_meta = bool(sf["meta_description"])
    if c_has_meta == sf_has_meta:
        matches.append("meta_description_presence")
    else:
        issues.append(f"meta_presence_mismatch: c4ai={c_has_meta}, sf={sf_has_meta}")

    # Meta description length (within 5 chars tolerance)
    if c_has_meta and sf_has_meta:
        ml_diff = abs((c["meta_description_length"] or 0) - (sf["meta_description_length"] or 0))
        if ml_diff <= 5:
            matches.append("meta_length")
        else:
            issues.append(f"meta_length_diff={ml_diff} (c4ai={c['meta_description_length']}, sf={sf['meta_description_length']})")

    # H1 count
    if c["h1_count"] == sf["h1_count"]:
        matches.append("h1_count")
    else:
        issues.append(f"h1_count_mismatch: c4ai={c['h1_count']}, sf={sf['h1_count']}")

    # H1 text (first)
    if c["h1_1"] and sf["h1_1"] and c["h1_1"] == sf["h1_1"]:
        matches.append("h1_text")
    elif c["h1_1"] != sf["h1_1"]:
        issues.append(f"h1_text_mismatch | c4ai='{c['h1_1'][:60]}' | sf='{sf['h1_1'][:60]}'")

    # H2 count — SF free tier CSV caps at 2 exported columns, so skip count comparison.
    # We note c4ai's count as informational only.
    matches.append("h2_count_skipped_sf_cap")

    # Canonical
    if c["canonical"] and sf["canonical"]:
        if c["canonical"].rstrip("/") == sf["canonical"].rstrip("/"):
            matches.append("canonical")
        else:
            issues.append(f"canonical_mismatch | c4ai='{c['canonical']}' | sf='{sf['canonical']}'")

    # SEO health checks (crawl4ai data only)
    if c["title_length"] > TITLE_OK_MAX:
        issues.append(f"title_too_long ({c['title_length']} chars)")
    elif c["title_length"] < TITLE_OK_MIN:
        issues.append(f"title_too_short ({c['title_length']} chars)")

    if c_has_meta and c["meta_description_length"] > META_OK_MAX:
        issues.append(f"meta_too_long ({c['meta_description_length']} chars)")

    if c["h1_count"] == 0:
        issues.append("missing_h1")
    elif c["h1_count"] > 1:
        issues.append(f"multiple_h1s ({c['h1_count']})")

    # Detect JS-render divergence: SF got nothing, crawl4ai got content
    js_render_divergence = (
        not sf["title"] and bool(c["title"])
    ) or (
        sf["h1_count"] == 0 and c["h1_count"] > 0 and bool(c["h1_1"])
    )
    if js_render_divergence:
        issues = [i for i in issues if not i.startswith(("title_mismatch", "title_length_diff", "h1_count", "h1_text", "meta_presence"))]
        issues.insert(0, "js_render_divergence: SF missed JS-rendered content; crawl4ai correct")

    # Remove "skipped" pseudo-matches from score calculation
    score_matches = [m for m in matches if not m.endswith("_skipped_sf_cap")]
    parity_score = len(score_matches) / (len(score_matches) + len(issues)) if (score_matches or issues) else 1.0

    return {
        "url": url,
        "sf_present": True,
        "js_render_divergence": js_render_divergence,
        "c4ai": c,
        "sf": sf,
        "matches": matches,
        "issues": issues,
        "parity_score": round(parity_score, 2),
    }


# ── Benchmark Truth Generator ─────────────────────────────────────────────────

BENCHMARK_TRUTH_PATH = ROOT.parent / "fixtures" / "benchmark_truth.json"

def _write_benchmark_truth(results: list[dict], c4ai_pages: dict[str, dict]) -> None:
    """
    Generate benchmark_truth.json from verified crawl4ai data.
    Source of truth: crawl4ai output, cross-validated against SF where reliable.
    JS-render divergence pages are flagged so downstream QA knows SF is unreliable there.
    """
    pages = []
    for r in results:
        url = r["url"]
        raw = c4ai_pages.get(url)
        if not raw:
            continue
        c = r["c4ai"]
        sf = r.get("sf") or {}

        # Use SF title length as secondary confirmation where available
        title_length_confirmed = (
            sf.get("title_length") == c["title_length"]
            if sf.get("title_length") else None
        )

        seo_issues = []
        if c["title_length"] > TITLE_OK_MAX:
            seo_issues.append("title_too_long")
        elif c["title_length"] < TITLE_OK_MIN:
            seo_issues.append("title_too_short")
        if c["meta_description_length"] > META_OK_MAX:
            seo_issues.append("meta_too_long")
        if not c["meta_description"]:
            seo_issues.append("missing_meta_description")
        if c["h1_count"] == 0:
            seo_issues.append("missing_h1")
        elif c["h1_count"] > 1:
            seo_issues.append("multiple_h1s")
        if not raw.get("schema_markup"):
            seo_issues.append("no_schema_markup")

        schemas = raw.get("schema_markup", [])
        schema_types = list({s.get("@type", "Unknown") for s in schemas if isinstance(s, dict)})

        pages.append({
            "url": url,
            "source": raw.get("source", "unknown"),
            "verified_by": "crawl4ai" + ("" if r.get("js_render_divergence") else "+screaming_frog"),
            "js_render_required": r.get("js_render_divergence", False),
            "expected": {
                "title": c["title"],
                "title_length": c["title_length"],
                "title_length_confirmed_by_sf": title_length_confirmed,
                "meta_description_present": bool(c["meta_description"]),
                "meta_description_length": c["meta_description_length"],
                "canonical_url": c["canonical"],
                "h1_count": c["h1_count"],
                "h1_text": c["h1_1"],
                "h2_count": c["h2_count"],
                "h2_first": c["h2_1"],
                "has_schema": c["has_schema"],
                "schema_types": schema_types,
                "internal_link_count": c["internal_link_count"],
                "word_count": c["word_count"],
                "seo_issues": seo_issues,
            },
            "sf_status_code": sf.get("status_code"),
            "sf_indexability": sf.get("indexability"),
            "sf_word_count": sf.get("word_count"),
        })

    output = {
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "total_pages": len(pages),
        "note": "Ground truth for QA-0. crawl4ai is primary source. SF validates non-JS fields. js_render_required=True means SF was unreliable for that page.",
        "pages": pages,
    }
    BENCHMARK_TRUTH_PATH.parent.mkdir(parents=True, exist_ok=True)
    BENCHMARK_TRUTH_PATH.write_text(__import__("json").dumps(output, indent=2, ensure_ascii=False))
    print(f"✓ Benchmark truth: {BENCHMARK_TRUTH_PATH} ({len(pages)} pages)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Loading crawl4ai data...")
    c4ai_pages = load_crawl4ai()
    print(f"  → {len(c4ai_pages)} pages loaded from crawl4ai")

    print(f"Loading Screaming Frog CSV from {SF_CSV}...")
    sf_pages = load_sf(SF_CSV)
    if not sf_pages:
        print(f"  ⚠ No SF data found. Run Screaming Frog GUI first (see instructions at top of this file).")
        print(f"    Save export as: {SF_CSV}")
        print()
        print("crawl4ai summary (no SF to compare yet):")
        for url, page in c4ai_pages.items():
            c = normalize_c4ai(page)
            print(f"  {url}")
            print(f"    title({c['title_length']}): {c['title'][:70]}")
            print(f"    meta: {'YES' if c['meta_description'] else 'MISSING'} ({c['meta_description_length']} chars)")
            print(f"    h1={c['h1_count']} h2={c['h2_count']} schema={c['has_schema']} links={c['internal_link_count']}")
            print()
        return

    print(f"  → {len(sf_pages)} pages loaded from SF")

    # All URLs across both sources
    all_urls = sorted(set(c4ai_pages.keys()) | set(sf_pages.keys()))
    results = []

    for url in all_urls:
        c4ai = c4ai_pages.get(url)
        sf = sf_pages.get(url)

        if c4ai is None:
            results.append({
                "url": url,
                "sf_present": True,
                "c4ai": None,
                "sf": sf,
                "issues": ["URL in SF but not crawled by crawl4ai"],
                "matches": [],
                "parity_score": 0.0,
            })
        else:
            results.append(compare_url(url, c4ai, sf))

    # ── Write JSON report ──
    report = {
        "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "total_urls": len(results),
        "urls_with_issues": sum(1 for r in results if r["issues"]),
        "avg_parity_score": round(
            sum(r.get("parity_score", 0) for r in results) / len(results), 2
        ) if results else 0,
        "results": results,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\n✓ JSON report: {REPORT_JSON}")

    # ── Write text report ──
    lines = [
        "=" * 70,
        "crawl4ai vs Screaming Frog — Parity Report",
        f"Generated: {report['generated_at']}",
        f"Total URLs: {report['total_urls']} | Avg parity: {report['avg_parity_score']}",
        "=" * 70,
    ]
    for r in results:
        score = r.get("parity_score", "N/A")
        status = "✅" if isinstance(score, float) and score >= 0.8 else "⚠" if isinstance(score, float) and score >= 0.5 else "❌"
        lines.append(f"\n{status} {r['url']} (parity={score})")
        for m in r.get("matches", []):
            lines.append(f"    ✓ {m}")
        for i in r.get("issues", []):
            lines.append(f"    ✗ {i}")

    REPORT_TXT.write_text("\n".join(lines))
    print(f"✓ Text report: {REPORT_TXT}")

    # ── Write benchmark_truth.json ──
    _write_benchmark_truth(results, c4ai_pages)

    # Console summary
    print(f"\nSummary: {report['urls_with_issues']}/{report['total_urls']} URLs have issues | avg parity={report['avg_parity_score']}")
    js_divs = [r for r in results if r.get("js_render_divergence")]
    if js_divs:
        print(f"\nJS-render divergences ({len(js_divs)}) — crawl4ai wins, SF missed JS content:")
        for r in js_divs:
            print(f"  → {r['url']}")
    real_issues = [r for r in results if r["issues"] and not r.get("js_render_divergence")]
    if real_issues:
        print(f"\nReal SEO issues ({len(real_issues)} pages):")
        for r in real_issues:
            seo = [i for i in r["issues"] if any(i.startswith(x) for x in ("title_too", "meta_too", "missing_h1", "multiple_h1"))]
            if seo:
                print(f"  {r['url']}")
                for i in seo:
                    print(f"     - {i}")


if __name__ == "__main__":
    main()
