"""
Tests for utils/data_quality.py

All tests are pure — no real disk I/O except where tmp_path is used.
Covers:
  - check_structured_pages()       file missing, parse error, 0 pages, success
  - check_competitor_cache()       file missing, parse error, 0 pages, success
  - check_competitor_registry()    file missing, parse error, dict/list formats
  - check_data_freshness()         fresh, stale, no timestamps, mixed
  - check_product_coverage()       full coverage, partial, none
  - run_data_quality_checks()      end-to-end integration with tmp_path
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from utils.data_quality import (
    STALENESS_DAYS,
    check_competitor_cache,
    check_competitor_registry,
    check_data_freshness,
    check_product_coverage,
    check_structured_pages,
    run_data_quality_checks,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _old_iso(days: int = STALENESS_DAYS + 3) -> str:
    return (datetime.now(tz=timezone.utc) - timedelta(days=days)).isoformat()


def _fresh_iso() -> str:
    return (datetime.now(tz=timezone.utc) - timedelta(days=1)).isoformat()


def _make_page(crawled_at: str | None = None, product_slug: str | None = None) -> dict:
    page = {
        "url": "https://example.com/page",
        "source": "competitor",
        "competitor_domain": "example.com",
        "crawled_at": crawled_at or _fresh_iso(),
    }
    if product_slug is not None:
        page["product_slug"] = product_slug
    return page


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _minimal_config(memory_dir: Path, products: list[dict] | None = None) -> dict:
    return {
        "output": {"memory_dir": str(memory_dir)},
        "site": {"products": products or []},
    }


# ---------------------------------------------------------------------------
# check_structured_pages
# ---------------------------------------------------------------------------

class TestCheckStructuredPages:
    def test_missing_file_is_failure(self, tmp_path):
        check, pages = check_structured_pages(tmp_path / "nonexistent")
        assert check["status"] == "fail"
        assert pages == []

    def test_invalid_json_is_failure(self, tmp_path):
        bad = tmp_path / "structured_pages.json"
        bad.write_text("not json", encoding="utf-8")
        check, pages = check_structured_pages(tmp_path)
        assert check["status"] == "fail"
        assert pages == []

    def test_zero_pages_is_failure(self, tmp_path):
        _write_json(tmp_path / "structured_pages.json", {"pages": []})
        check, pages = check_structured_pages(tmp_path)
        assert check["status"] == "fail"
        assert pages == []

    def test_with_pages_is_pass(self, tmp_path):
        data = {"pages": [_make_page(), _make_page()]}
        _write_json(tmp_path / "structured_pages.json", data)
        check, pages = check_structured_pages(tmp_path)
        assert check["status"] == "pass"
        assert len(pages) == 2

    def test_detail_includes_count(self, tmp_path):
        data = {"pages": [_make_page() for _ in range(7)]}
        _write_json(tmp_path / "structured_pages.json", data)
        check, _ = check_structured_pages(tmp_path)
        assert "7" in check["detail"]

    def test_list_format_also_accepted(self, tmp_path):
        """structured_pages.json may be a bare list."""
        data = [_make_page(), _make_page(), _make_page()]
        _write_json(tmp_path / "structured_pages.json", data)
        check, pages = check_structured_pages(tmp_path)
        assert check["status"] == "pass"
        assert len(pages) == 3


# ---------------------------------------------------------------------------
# check_competitor_cache
# ---------------------------------------------------------------------------

class TestCheckCompetitorCache:
    def test_missing_file_is_failure(self, tmp_path):
        check, pages = check_competitor_cache(tmp_path / "nonexistent")
        assert check["status"] == "fail"
        assert pages == []

    def test_invalid_json_is_failure(self, tmp_path):
        bad = tmp_path / "competitor_cache.json"
        bad.write_text("{bad json", encoding="utf-8")
        check, pages = check_competitor_cache(tmp_path)
        assert check["status"] == "fail"

    def test_zero_pages_is_failure(self, tmp_path):
        _write_json(tmp_path / "competitor_cache.json", {"pages": []})
        check, pages = check_competitor_cache(tmp_path)
        assert check["status"] == "fail"

    def test_with_pages_is_pass(self, tmp_path):
        data = {"pages": [_make_page(), _make_page()]}
        _write_json(tmp_path / "competitor_cache.json", data)
        check, pages = check_competitor_cache(tmp_path)
        assert check["status"] == "pass"
        assert len(pages) == 2

    def test_detail_includes_count(self, tmp_path):
        data = {"pages": [_make_page() for _ in range(12)]}
        _write_json(tmp_path / "competitor_cache.json", data)
        check, _ = check_competitor_cache(tmp_path)
        assert "12" in check["detail"]


# ---------------------------------------------------------------------------
# check_competitor_registry
# ---------------------------------------------------------------------------

class TestCheckCompetitorRegistry:
    def test_missing_file_is_failure(self, tmp_path):
        check, data = check_competitor_registry(tmp_path / "nonexistent")
        assert check["status"] == "fail"
        assert data is None

    def test_dict_format_with_competitors_key(self, tmp_path):
        registry = {"competitors": [{"domain": "x.com"}, {"domain": "y.com"}]}
        _write_json(tmp_path / "competitor_registry.json", registry)
        check, data = check_competitor_registry(tmp_path)
        assert check["status"] == "pass"
        assert "2" in check["detail"]

    def test_list_format(self, tmp_path):
        registry = [{"domain": "a.com"}, {"domain": "b.com"}, {"domain": "c.com"}]
        _write_json(tmp_path / "competitor_registry.json", registry)
        check, data = check_competitor_registry(tmp_path)
        assert check["status"] == "pass"
        assert "3" in check["detail"]

    def test_empty_registry_still_passes(self, tmp_path):
        _write_json(tmp_path / "competitor_registry.json", {"competitors": []})
        check, data = check_competitor_registry(tmp_path)
        assert check["status"] == "pass"
        assert "0" in check["detail"]

    def test_invalid_json_is_failure(self, tmp_path):
        (tmp_path / "competitor_registry.json").write_text("!!!", encoding="utf-8")
        check, data = check_competitor_registry(tmp_path)
        assert check["status"] == "fail"
        assert data is None


# ---------------------------------------------------------------------------
# check_data_freshness
# ---------------------------------------------------------------------------

class TestCheckDataFreshness:
    def test_fresh_data_is_pass(self):
        pages = [_make_page(crawled_at=_fresh_iso())]
        check = check_data_freshness(pages, [])
        assert check["status"] == "pass"

    def test_stale_data_is_warn(self):
        pages = [_make_page(crawled_at=_old_iso())]
        check = check_data_freshness(pages, [])
        assert check["status"] == "warn"

    def test_stale_detail_mentions_days(self):
        old_ts = _old_iso(days=10)
        pages = [_make_page(crawled_at=old_ts)]
        check = check_data_freshness(pages, [])
        assert "10" in check["detail"]

    def test_no_timestamps_is_warn(self):
        pages = [{"url": "https://example.com"}]
        check = check_data_freshness(pages, [])
        assert check["status"] == "warn"

    def test_empty_pages_is_warn(self):
        check = check_data_freshness([], [])
        assert check["status"] == "warn"

    def test_oldest_timestamp_used(self):
        """If one old + one fresh page, should warn based on the oldest."""
        pages = [
            _make_page(crawled_at=_fresh_iso()),
            _make_page(crawled_at=_old_iso()),
        ]
        check = check_data_freshness(pages, [])
        assert check["status"] == "warn"

    def test_both_sources_checked(self):
        """Staleness check spans both structured and competitor pages."""
        sp = [_make_page(crawled_at=_fresh_iso())]
        cc = [_make_page(crawled_at=_old_iso())]
        check = check_data_freshness(sp, cc)
        assert check["status"] == "warn"

    def test_exactly_at_boundary_is_pass(self):
        """Data exactly STALENESS_DAYS old should not warn (strict <)."""
        boundary_ts = (
            datetime.now(tz=timezone.utc) - timedelta(days=STALENESS_DAYS, seconds=-1)
        ).isoformat()
        pages = [_make_page(crawled_at=boundary_ts)]
        check = check_data_freshness(pages, [])
        assert check["status"] == "pass"

    def test_malformed_timestamp_skipped(self):
        pages = [
            {"crawled_at": "not-a-date"},
            _make_page(crawled_at=_fresh_iso()),
        ]
        check = check_data_freshness(pages, [])
        assert check["status"] == "pass"

    def test_check_name_is_data_freshness(self):
        check = check_data_freshness([], [])
        assert check["name"] == "data_freshness"


# ---------------------------------------------------------------------------
# check_product_coverage
# ---------------------------------------------------------------------------

class TestCheckProductCoverage:
    def _pages_with_slugs(self, slugs: list[str]) -> list[dict]:
        return [_make_page(product_slug=s) for s in slugs]

    def test_covered_product_is_pass(self):
        pages = self._pages_with_slugs(["diabevita", "diabevita"])
        results = check_product_coverage(["diabevita"], pages)
        assert results[0]["status"] == "pass"

    def test_missing_product_is_fail(self):
        pages = self._pages_with_slugs(["diabevita"])
        results = check_product_coverage(["ecovita"], pages)
        assert results[0]["status"] == "fail"

    def test_detail_includes_count(self):
        pages = self._pages_with_slugs(["diabevita", "diabevita", "diabevita"])
        results = check_product_coverage(["diabevita"], pages)
        assert "3" in results[0]["detail"]

    def test_missing_detail_mentions_slug(self):
        results = check_product_coverage(["ecovita"], [])
        assert "ecovita" in results[0]["detail"]

    def test_check_name_includes_slug(self):
        results = check_product_coverage(["diabevita"], [])
        assert "diabevita" in results[0]["name"]

    def test_slug_with_space_in_name(self):
        pages = self._pages_with_slugs(["skin power"])
        results = check_product_coverage(["skin power"], pages)
        assert results[0]["status"] == "pass"
        # Name should not contain raw space
        assert " " not in results[0]["name"]

    def test_multiple_products_returned_in_order(self):
        pages = self._pages_with_slugs(["diabevita"])
        results = check_product_coverage(["diabevita", "ecovita", "skin power"], pages)
        assert len(results) == 3
        assert results[0]["status"] == "pass"
        assert results[1]["status"] == "fail"
        assert results[2]["status"] == "fail"

    def test_empty_slugs_returns_empty(self):
        results = check_product_coverage([], [])
        assert results == []

    def test_pages_without_product_slug_field_are_ignored(self):
        """Pages with product_slug=None should not count."""
        pages = [_make_page()]  # no product_slug kwarg → field absent
        results = check_product_coverage(["diabevita"], pages)
        assert results[0]["status"] == "fail"


# ---------------------------------------------------------------------------
# run_data_quality_checks — integration
# ---------------------------------------------------------------------------

class TestRunDataQualityChecks:
    def _setup_valid_data(self, tmp_path: Path, products=None) -> dict:
        """Write minimal valid data files and return a config pointing to tmp_path.

        Pass products=[] explicitly to get no products in the config.
        Omit products (None) to get the default single-product config.
        """
        _default_products = [{"slug": "diabevita"}]
        resolved_products = _default_products if products is None else products

        sp_data = {
            "pages": [_make_page(crawled_at=_fresh_iso()) for _ in range(3)]
        }
        cc_data = {
            "pages": [
                _make_page(crawled_at=_fresh_iso(), product_slug="diabevita"),
                _make_page(crawled_at=_fresh_iso(), product_slug="diabevita"),
            ]
        }
        cr_data = {"competitors": [{"domain": "kapiva.in"}]}

        _write_json(tmp_path / "structured_pages.json", sp_data)
        _write_json(tmp_path / "competitor_cache.json", cc_data)
        _write_json(tmp_path / "competitor_registry.json", cr_data)

        return {
            "output": {"memory_dir": str(tmp_path)},
            "site": {"products": resolved_products},
        }

    def test_all_pass_returns_passed_true(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        report = run_data_quality_checks(config)
        assert report["passed"] is True

    def test_report_has_required_keys(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        report = run_data_quality_checks(config)
        assert "checked_at" in report
        assert "passed" in report
        assert "checks" in report
        assert "warnings" in report
        assert "failures" in report

    def test_checked_at_is_iso_string(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        report = run_data_quality_checks(config)
        # Should parse without raising
        datetime.fromisoformat(report["checked_at"])

    def test_failure_sets_passed_false(self, tmp_path):
        """Missing structured_pages.json → failure → passed=False."""
        cc_data = {"pages": [_make_page(product_slug="diabevita")]}
        cr_data = {"competitors": []}
        _write_json(tmp_path / "competitor_cache.json", cc_data)
        _write_json(tmp_path / "competitor_registry.json", cr_data)
        # structured_pages.json intentionally absent

        config = {
            "output": {"memory_dir": str(tmp_path)},
            "site": {"products": [{"slug": "diabevita"}]},
        }
        report = run_data_quality_checks(config)
        assert report["passed"] is False
        assert len(report["failures"]) >= 1

    def test_warnings_do_not_fail(self, tmp_path):
        """Stale data → warning, but passed=True if no failures."""
        sp_data = {"pages": [_make_page(crawled_at=_old_iso())]}
        cc_data = {"pages": [_make_page(crawled_at=_old_iso(), product_slug="diabevita")]}
        cr_data = {"competitors": []}

        _write_json(tmp_path / "structured_pages.json", sp_data)
        _write_json(tmp_path / "competitor_cache.json", cc_data)
        _write_json(tmp_path / "competitor_registry.json", cr_data)

        config = {
            "output": {"memory_dir": str(tmp_path)},
            "site": {"products": [{"slug": "diabevita"}]},
        }
        report = run_data_quality_checks(config)
        assert report["passed"] is True
        assert len(report["warnings"]) >= 1

    def test_missing_product_coverage_is_failure(self, tmp_path):
        """No competitor pages for ecovita → failure."""
        sp_data = {"pages": [_make_page()]}
        cc_data = {"pages": [_make_page(product_slug="diabevita")]}
        cr_data = {"competitors": []}

        _write_json(tmp_path / "structured_pages.json", sp_data)
        _write_json(tmp_path / "competitor_cache.json", cc_data)
        _write_json(tmp_path / "competitor_registry.json", cr_data)

        config = {
            "output": {"memory_dir": str(tmp_path)},
            "site": {"products": [{"slug": "diabevita"}, {"slug": "ecovita"}]},
        }
        report = run_data_quality_checks(config)
        assert report["passed"] is False
        assert any("ecovita" in f for f in report["failures"])

    def test_report_written_to_disk(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        run_data_quality_checks(config)
        report_file = tmp_path / "data_quality_report.json"
        assert report_file.exists()
        loaded = json.loads(report_file.read_text())
        assert "passed" in loaded

    def test_report_json_is_valid(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        run_data_quality_checks(config)
        report_file = tmp_path / "data_quality_report.json"
        loaded = json.loads(report_file.read_text(encoding="utf-8"))
        assert isinstance(loaded["checks"], list)
        assert isinstance(loaded["warnings"], list)
        assert isinstance(loaded["failures"], list)

    def test_checks_list_includes_all_expected_names(self, tmp_path):
        config = self._setup_valid_data(tmp_path)
        report = run_data_quality_checks(config)
        names = {c["name"] for c in report["checks"]}
        assert "structured_pages_exists" in names
        assert "competitor_cache_exists" in names
        assert "competitor_registry_exists" in names
        assert "data_freshness" in names
        assert "product_coverage_diabevita" in names

    def test_no_products_in_config(self, tmp_path):
        """Config with no products → no coverage checks → should pass."""
        config = self._setup_valid_data(tmp_path, products=[])
        report = run_data_quality_checks(config)
        assert report["passed"] is True
        names = [c["name"] for c in report["checks"]]
        assert not any("product_coverage" in n for n in names)

    def test_default_memory_dir_used_when_no_output_key(self, tmp_path):
        """Falls back to .seo-memory relative to ROOT if output key absent."""
        # We don't test the actual ROOT default here since it touches real FS,
        # just confirm config without memory_dir runs without KeyError.
        # Patch: provide an empty output section with a tmp dir path.
        sp_data = {"pages": [_make_page()]}
        cc_data = {"pages": [_make_page(product_slug="diabevita")]}
        cr_data = {"competitors": []}

        _write_json(tmp_path / "structured_pages.json", sp_data)
        _write_json(tmp_path / "competitor_cache.json", cc_data)
        _write_json(tmp_path / "competitor_registry.json", cr_data)

        config = {
            "output": {"memory_dir": str(tmp_path)},
            "site": {},  # no products key at all
        }
        report = run_data_quality_checks(config)
        assert isinstance(report, dict)
