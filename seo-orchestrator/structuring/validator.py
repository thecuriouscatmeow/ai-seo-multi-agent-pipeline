"""
structuring/validator.py — Schema Validator (Phase 2, Step 7)

Reads:  .seo-memory/structured_pages.json
Validates every page against CanonicalPage Pydantic model.

Exits:
  0 — all pages pass
  1 — one or more pages fail

Run standalone:
    python -m structuring.validator
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from structuring.schema import CanonicalPage

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
MEMORY_DIR = ROOT / ".seo-memory"
INPUT_FILE = MEMORY_DIR / "structured_pages.json"


# ── Validator ─────────────────────────────────────────────────────────────────

def run_validator() -> bool:
    """
    Validate all pages in structured_pages.json against CanonicalPage schema.
    Returns True if all pass, False if any fail.
    """
    if not INPUT_FILE.exists():
        print(
            f"❌ structured_pages.json not found at {INPUT_FILE}\n"
            "   Run the normalizer first: python -m structuring.normalizer",
            file=sys.stderr,
        )
        return False

    with open(INPUT_FILE, encoding="utf-8") as f:
        data = json.load(f)

    pages = data.get("pages", [])
    if not pages:
        print("⚠️  No pages to validate in structured_pages.json.")
        return True

    failures: list[tuple[str, str]] = []

    for raw_page in pages:
        url = raw_page.get("url", "<unknown>")
        try:
            CanonicalPage.model_validate(raw_page)
        except ValidationError as exc:
            failures.append((url, exc.json(indent=2)))

    if failures:
        print(f"\n❌ {len(failures)} page(s) failed schema validation:\n", file=sys.stderr)
        for url, errors in failures:
            print(f"  URL: {url}", file=sys.stderr)
            print(f"  Errors: {errors}", file=sys.stderr)
            print("", file=sys.stderr)
        return False

    print(f"✅ All {len(pages)} page(s) passed schema validation.")
    return True


# ── SEO Summary Report ────────────────────────────────────────────────────────

def print_seo_summary() -> None:
    """Print a human-readable summary of SEO issues found across all pages."""
    if not INPUT_FILE.exists():
        return

    with open(INPUT_FILE, encoding="utf-8") as f:
        data = json.load(f)

    pages = data.get("pages", [])
    if not pages:
        return

    print("\n── SEO Issue Summary ──────────────────────────────────────")
    issue_totals: dict[str, int] = {}
    for page in pages:
        for issue in page.get("seo_issues", []):
            issue_totals[issue] = issue_totals.get(issue, 0) + 1

    if not issue_totals:
        print("  ✅ No SEO issues detected.")
    else:
        for issue, count in sorted(issue_totals.items(), key=lambda x: -x[1]):
            print(f"  ⚠️  {issue}: {count} page(s)")
    print("───────────────────────────────────────────────────────────\n")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    passed = run_validator()
    print_seo_summary()
    sys.exit(0 if passed else 1)
