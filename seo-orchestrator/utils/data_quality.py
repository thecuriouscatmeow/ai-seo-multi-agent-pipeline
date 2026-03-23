"""
Data Quality — Pre-analysis Validation
=======================================
Lightweight validation module that checks data quality before analysis.
Checks required files exist, data freshness, product coverage, and minimum
data thresholds.

Usage:
    from utils.data_quality import run_data_quality_checks
    report = run_data_quality_checks(config)

Output:
    dict — validation report (also written to .seo-memory/data_quality_report.json)
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("data_quality")

ROOT = Path(__file__).parent.parent
STALENESS_DAYS = 7
REPORT_FILENAME = "data_quality_report.json"


# ---------------------------------------------------------------------------
# Internal types
# ---------------------------------------------------------------------------

def _make_check(name: str, status: str, detail: str) -> dict[str, str]:
    """Return a single check result dict."""
    return {"name": name, "status": status, "detail": detail}


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_file_exists_and_parses(path: Path, check_name: str) -> tuple[dict, Any]:
    """
    Verify a JSON file exists and can be parsed.

    Returns (check_result, parsed_data_or_None).
    """
    if not path.exists():
        return _make_check(check_name, "fail", f"File not found: {path.name}"), None

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return None, data  # defer detail reporting to caller
    except json.JSONDecodeError as exc:
        return _make_check(check_name, "fail", f"JSON parse error in {path.name}: {exc}"), None


def check_structured_pages(memory_dir: Path) -> tuple[dict, list]:
    """Check structured_pages.json exists, parses, and has ≥1 page."""
    path = memory_dir / "structured_pages.json"
    parse_fail, data = check_file_exists_and_parses(path, "structured_pages_exists")
    if parse_fail:
        return parse_fail, []

    pages: list = data.get("pages", []) if isinstance(data, dict) else data
    count = len(pages)

    if count < 1:
        return _make_check("structured_pages_exists", "fail", "structured_pages.json has 0 pages"), []

    return _make_check("structured_pages_exists", "pass", f"{count} pages found"), pages


def check_competitor_cache(memory_dir: Path) -> tuple[dict, list]:
    """Check competitor_cache.json exists, parses, and has ≥1 page."""
    path = memory_dir / "competitor_cache.json"
    parse_fail, data = check_file_exists_and_parses(path, "competitor_cache_exists")
    if parse_fail:
        return parse_fail, []

    pages: list = data.get("pages", []) if isinstance(data, dict) else data
    count = len(pages)

    if count < 1:
        return _make_check("competitor_cache_exists", "fail", "competitor_cache.json has 0 pages"), []

    return _make_check("competitor_cache_exists", "pass", f"{count} pages found"), pages


def check_competitor_registry(memory_dir: Path) -> tuple[dict, dict | list | None]:
    """Check competitor_registry.json exists and parses."""
    path = memory_dir / "competitor_registry.json"
    parse_fail, data = check_file_exists_and_parses(path, "competitor_registry_exists")
    if parse_fail:
        return parse_fail, None

    # Count competitors in registry
    if isinstance(data, dict) and "competitors" in data:
        count = len(data["competitors"])
    elif isinstance(data, list):
        count = len(data)
    else:
        count = 0

    return _make_check("competitor_registry_exists", "pass", f"{count} competitors registered"), data


def check_data_freshness(structured_pages: list, competitor_pages: list) -> dict:
    """
    Warn if any crawl timestamps are older than STALENESS_DAYS days.
    Uses crawled_at timestamps from both structured_pages and competitor_cache pages.
    """
    now = datetime.now(tz=timezone.utc)
    cutoff = now - timedelta(days=STALENESS_DAYS)

    oldest: datetime | None = None
    for page in structured_pages + competitor_pages:
        raw_ts = page.get("crawled_at")
        if not raw_ts:
            continue
        try:
            ts = datetime.fromisoformat(raw_ts)
            # Ensure timezone-aware for comparison
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if oldest is None or ts < oldest:
                oldest = ts
        except (ValueError, TypeError):
            continue

    if oldest is None:
        return _make_check("data_freshness", "warn", "No crawled_at timestamps found — cannot verify freshness")

    age_days = (now - oldest).days
    if oldest < cutoff:
        return _make_check("data_freshness", "warn", f"Crawl data is {age_days} days old")

    return _make_check("data_freshness", "pass", f"Crawl data is {age_days} days old")


def check_product_coverage(
    product_slugs: list[str],
    competitor_pages: list[dict],
) -> list[dict]:
    """
    For each product slug in config, check that at least one competitor page
    covers that product (via the product_slug field on cache pages).

    Returns one check result per product slug.
    """
    # Build set of slugs that have coverage
    covered_slugs: set[str] = set()
    for page in competitor_pages:
        slug = page.get("product_slug")
        if slug:
            covered_slugs.add(slug)

    results = []
    for slug in product_slugs:
        check_name = f"product_coverage_{slug.replace(' ', '_')}"
        count = sum(1 for p in competitor_pages if p.get("product_slug") == slug)
        if slug in covered_slugs:
            results.append(_make_check(check_name, "pass", f"{count} competitor pages found"))
        else:
            results.append(_make_check(check_name, "fail", f"No competitor data for {slug}"))

    return results


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_data_quality_checks(config: dict) -> dict:
    """
    Run all data quality checks. Returns report dict.
    Also writes .seo-memory/data_quality_report.json.

    Args:
        config: Parsed config dict (from config.yaml).

    Returns:
        {
            "checked_at": "<ISO timestamp>",
            "passed": bool,
            "checks": [...],
            "warnings": [...],
            "failures": [...]
        }
    """
    memory_dir_name: str = config.get("output", {}).get("memory_dir", ".seo-memory")
    memory_dir = ROOT / memory_dir_name

    checks: list[dict] = []
    warnings: list[str] = []
    failures: list[str] = []

    # ── 1. Required file checks ───────────────────────────────────────────
    sp_check, structured_pages = check_structured_pages(memory_dir)
    checks.append(sp_check)

    cc_check, competitor_pages = check_competitor_cache(memory_dir)
    checks.append(cc_check)

    cr_check, _registry_data = check_competitor_registry(memory_dir)
    checks.append(cr_check)

    # ── 2. Data freshness ─────────────────────────────────────────────────
    freshness_check = check_data_freshness(structured_pages, competitor_pages)
    checks.append(freshness_check)

    # ── 3. Product coverage ───────────────────────────────────────────────
    products: list[dict] = config.get("site", {}).get("products", [])
    product_slugs: list[str] = [p["slug"] for p in products if p.get("slug")]

    if product_slugs:
        coverage_checks = check_product_coverage(product_slugs, competitor_pages)
        checks.extend(coverage_checks)

    # ── Collect warnings and failures ─────────────────────────────────────
    for check in checks:
        if check["status"] == "fail":
            failures.append(check["detail"])
        elif check["status"] == "warn":
            warnings.append(check["detail"])

    passed = len(failures) == 0

    report: dict = {
        "checked_at": datetime.now(tz=timezone.utc).isoformat(),
        "passed": passed,
        "checks": checks,
        "warnings": warnings,
        "failures": failures,
    }

    # ── Write report to disk ──────────────────────────────────────────────
    memory_dir.mkdir(parents=True, exist_ok=True)
    report_path = memory_dir / REPORT_FILENAME
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    logger.info("Data quality report written to %s", report_path)

    return report
