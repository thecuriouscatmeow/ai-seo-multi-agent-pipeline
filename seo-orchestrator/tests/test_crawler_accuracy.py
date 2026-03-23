"""
test_crawler_accuracy.py — QA-1A: Site Crawler Validation
==========================================================
Covers:
  1A.1 + 1A.2 : Compare crawl output against benchmark_truth.json
  1A.3        : extract_page_data() determinism (Crawl4AI vs httpx path)
  1A.4        : Lighthouse graceful fallback
  1A.5        : Output JSON structure (audit_state, tech_metrics, site_structure)
  1A.6        : Edge case extraction (no H1, multiple H1, broken schema, 4xx, timeout)

All tests are deterministic — no live crawling.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.site_crawler import (
    _analyse_headings,
    _analyse_url,
    _flesch_score,
    extract_page_data,
    run_lighthouse,
)

# ── Paths ────────────────────────────────────────────────────────────────────

FIXTURES = Path(__file__).parent / "fixtures"
MEMORY = Path(__file__).parent.parent / ".seo-memory"

BENCHMARK_TRUTH = FIXTURES / "benchmark_truth.json"
AUDIT_STATE = MEMORY / "audit_state.json"
COMPETITOR_CACHE = MEMORY / "competitor_cache.json"
TECH_METRICS = MEMORY / "tech_metrics.json"
SITE_STRUCTURE = MEMORY / "site_structure.json"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _load_json(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def _extract_schema_types(schema_markup: list) -> list[str]:
    """Mirror the type extraction logic used in benchmark_truth.json generation."""
    types = []
    for schema in schema_markup:
        if not isinstance(schema, dict):
            continue
        t = schema.get("@type")
        if isinstance(t, list):
            types.extend(t)
        elif t:
            types.append(t)
    return types


def _build_crawl_index() -> dict[str, dict]:
    """Merge audit_state + competitor_cache into url → page dict."""
    index: dict[str, dict] = {}

    audit = _load_json(AUDIT_STATE)
    for page in audit["pages"]:
        index[page["url"]] = page

    competitor = _load_json(COMPETITOR_CACHE)
    for page in competitor["pages"]:
        # Normalise missing derived fields
        page.setdefault("title_length", len(page.get("title", "")))
        page.setdefault("internal_link_count", len(page.get("internal_links", [])))
        page.setdefault("meta_description_length", len(page.get("meta_description", "")))
        index[page["url"]] = page

    return index


# ── 1A.5 — Output JSON Structure ─────────────────────────────────────────────

class TestOutputStructure:
    """Verify all three output files have the expected top-level schema."""

    def test_audit_state_schema(self):
        data = _load_json(AUDIT_STATE)
        assert "crawled_at" in data, "audit_state.json missing 'crawled_at'"
        assert "page_count" in data, "audit_state.json missing 'page_count'"
        assert "pages" in data, "audit_state.json missing 'pages'"
        assert isinstance(data["pages"], list), "'pages' must be a list"
        assert data["page_count"] == len(data["pages"]), (
            f"page_count={data['page_count']} != actual pages={len(data['pages'])}"
        )

    def test_audit_state_page_fields(self):
        """Every page must have mandatory SEO fields."""
        required = {
            "url", "title", "meta_description", "canonical_url",
            "headings", "schema_markup", "internal_links", "internal_link_count",
            "seo_issues", "word_count", "status_code",
        }
        data = _load_json(AUDIT_STATE)
        for page in data["pages"]:
            missing = required - set(page.keys())
            assert not missing, f"Page {page.get('url')} missing fields: {missing}"

    def test_audit_state_has_seven_ecowell_pages(self):
        data = _load_json(AUDIT_STATE)
        urls = [p["url"] for p in data["pages"]]
        ecowell = [u for u in urls if "ecowellonline.com" in u]
        assert len(ecowell) == 7, f"Expected 7 Ecowell pages, got {len(ecowell)}: {ecowell}"

    def test_tech_metrics_schema(self):
        data = _load_json(TECH_METRICS)
        assert "crawled_at" in data
        assert "pages" in data
        for page in data["pages"]:
            assert "url" in page, f"tech_metrics page missing 'url': {page}"
            # lcp_ms may be None if Lighthouse was disabled but key must exist or be absent gracefully
            # Accept both: key present with numeric value, or key present as None
            for field in ("lcp_ms", "cls_score", "performance_score", "seo_score"):
                if field in page:
                    val = page[field]
                    assert val is None or isinstance(val, (int, float)), (
                        f"{field} must be numeric or None, got {type(val)}"
                    )

    def test_site_structure_schema(self):
        data = _load_json(SITE_STRUCTURE)
        assert "url_tree" in data, "site_structure.json missing 'url_tree'"
        assert "internal_link_graph" in data, "site_structure.json missing 'internal_link_graph'"
        assert isinstance(data["url_tree"], list)
        assert isinstance(data["internal_link_graph"], dict)

    def test_site_structure_graph_keys_match_tree(self):
        data = _load_json(SITE_STRUCTURE)
        tree_urls = set(data["url_tree"])
        graph_keys = set(data["internal_link_graph"].keys())
        assert tree_urls == graph_keys, (
            f"url_tree and internal_link_graph keys differ.\n"
            f"Only in tree: {tree_urls - graph_keys}\n"
            f"Only in graph: {graph_keys - tree_urls}"
        )

    def test_site_structure_all_graph_destinations_are_strings(self):
        data = _load_json(SITE_STRUCTURE)
        for src, dests in data["internal_link_graph"].items():
            assert isinstance(dests, list), f"Destinations for {src} must be a list"
            for d in dests:
                assert isinstance(d, str), f"Destination must be str, got {type(d)}: {d}"


# ── 1A.1 + 1A.2 — Ground Truth Comparison ────────────────────────────────────

def _benchmark_pages():
    truth = _load_json(BENCHMARK_TRUTH)
    return [(p["url"], p) for p in truth["pages"]]


@pytest.mark.parametrize("url,truth", _benchmark_pages(), ids=[p[0] for p in _benchmark_pages()])
class TestGroundTruthComparison:
    """
    Field-by-field comparison of crawl output vs benchmark_truth.json.
    Tolerances match QA-1A spec:
      - H1 count: exact
      - H2 count: ±1
      - internal_link_count: ±3
      - word_count: ±20% (known paragraph-only limitation)
    """

    def _get_page(self, url: str) -> dict:
        idx = _build_crawl_index()
        assert url in idx, (
            f"URL not found in crawl output: {url}\n"
            f"Available URLs: {list(idx.keys())}"
        )
        return idx[url]

    def test_title_exact(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["title"]
        actual = page.get("title", "")
        assert actual == expected, (
            f"[{url}] title mismatch\n  expected: {expected!r}\n  actual:   {actual!r}"
        )

    def test_title_length(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["title_length"]
        actual = page.get("title_length", len(page.get("title", "")))
        assert actual == expected, (
            f"[{url}] title_length: expected={expected}, actual={actual}"
        )

    def test_meta_description_present(self, url, truth):
        page = self._get_page(url)
        expected_present = truth["expected"]["meta_description_present"]
        actual_present = bool(page.get("meta_description", ""))
        assert actual_present == expected_present, (
            f"[{url}] meta_description_present: expected={expected_present}, actual={actual_present}"
        )

    def test_meta_description_length(self, url, truth):
        page = self._get_page(url)
        expected_len = truth["expected"]["meta_description_length"]
        actual_len = page.get("meta_description_length", len(page.get("meta_description", "")))
        if expected_len == 0:
            assert actual_len == 0, (
                f"[{url}] expected no meta_description, got length={actual_len}"
            )
        else:
            assert actual_len == expected_len, (
                f"[{url}] meta_description_length: expected={expected_len}, actual={actual_len}"
            )

    def test_canonical_url(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["canonical_url"]
        actual = page.get("canonical_url", "")
        assert actual == expected, (
            f"[{url}] canonical_url\n  expected: {expected!r}\n  actual:   {actual!r}"
        )

    def test_h1_count_exact(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["h1_count"]
        actual = len(page.get("headings", {}).get("h1", []))
        assert actual == expected, (
            f"[{url}] h1_count: expected={expected}, actual={actual}"
        )

    def test_h1_text(self, url, truth):
        page = self._get_page(url)
        expected_text = truth["expected"]["h1_text"]
        h1s = page.get("headings", {}).get("h1", [])
        actual_text = h1s[0] if h1s else ""
        assert actual_text == expected_text, (
            f"[{url}] h1_text\n  expected: {expected_text!r}\n  actual:   {actual_text!r}"
        )

    def test_h2_count_within_one(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["h2_count"]
        actual = len(page.get("headings", {}).get("h2", []))
        assert abs(actual - expected) <= 1, (
            f"[{url}] h2_count: expected={expected} (±1), actual={actual}"
        )

    def test_h2_first(self, url, truth):
        page = self._get_page(url)
        expected_first = truth["expected"]["h2_first"]
        h2s = page.get("headings", {}).get("h2", [])
        actual_first = h2s[0] if h2s else ""
        if expected_first == "":
            assert actual_first == "", (
                f"[{url}] expected no h2_first, got: {actual_first!r}"
            )
        else:
            assert actual_first == expected_first, (
                f"[{url}] h2_first\n  expected: {expected_first!r}\n  actual:   {actual_first!r}"
            )

    def test_has_schema(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["has_schema"]
        actual = len(page.get("schema_markup", [])) > 0
        assert actual == expected, (
            f"[{url}] has_schema: expected={expected}, actual={actual}"
        )

    def test_schema_types_when_js_not_required(self, url, truth):
        """Schema type check — skip for JS-rendered pages (crawl4ai may differ from benchmark)."""
        if truth.get("js_render_required"):
            pytest.skip(f"Skipping schema_types for JS-rendered page: {url}")
        page = self._get_page(url)
        expected_types = set(truth["expected"]["schema_types"])
        actual_types = set(_extract_schema_types(page.get("schema_markup", [])))
        assert actual_types == expected_types, (
            f"[{url}] schema_types\n  expected: {sorted(expected_types)}\n  actual:   {sorted(actual_types)}"
        )

    def test_internal_link_count_within_tolerance(self, url, truth):
        page = self._get_page(url)
        expected = truth["expected"]["internal_link_count"]
        actual = page.get("internal_link_count", len(page.get("internal_links", [])))
        assert abs(actual - expected) <= 3, (
            f"[{url}] internal_link_count: expected={expected} (±3), actual={actual}"
        )

    def test_word_count_within_tolerance(self, url, truth):
        """word_count uses paragraph-only extraction; allow ±20% tolerance."""
        page = self._get_page(url)
        expected = truth["expected"]["word_count"]
        actual = page.get("word_count", 0)
        if expected == 0:
            # Some JS pages reported 0 — just verify we're also near 0
            assert actual <= 50, (
                f"[{url}] word_count: expected ~0, got {actual}"
            )
        else:
            tolerance = max(20, int(expected * 0.20))
            assert abs(actual - expected) <= tolerance, (
                f"[{url}] word_count: expected={expected} (±{tolerance}), actual={actual}"
            )


# ── 1A.3 — extract_page_data() Determinism ───────────────────────────────────

DETERMINISTIC_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Determinism Test Page</title>
  <meta name="description" content="This is a test meta description for QA.">
  <link rel="canonical" href="https://example.com/test">
  <script type="application/ld+json">{"@type": "Product", "name": "Test"}</script>
  <meta property="og:title" content="OG Title">
</head>
<body>
  <h1>Main Heading</h1>
  <h2>Section One</h2>
  <h2>Section Two</h2>
  <p>This is a paragraph with enough words to pass the twenty character threshold for counting.</p>
  <a href="/internal-page">Internal Link</a>
  <a href="https://external.com/page">External Link</a>
  <img src="/img/test.jpg" alt="Test image" width="100" height="100">
</body>
</html>"""

TEST_URL = "https://example.com/test"


class TestExtractPageDataDeterminism:
    """
    1A.3: extract_page_data() must produce identical output for identical HTML input.
    Simulates Crawl4AI vs httpx paths (both call extract_page_data with same HTML).
    """

    def test_identical_output_same_input(self):
        result_a = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        result_b = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        # Exclude crawled_at (timestamp differs per call)
        for key in result_a:
            if key == "crawled_at":
                continue
            assert result_a[key] == result_b[key], (
                f"Non-deterministic field '{key}': {result_a[key]!r} != {result_b[key]!r}"
            )

    def test_title_extraction(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert result["title"] == "Determinism Test Page"
        assert result["title_length"] == len("Determinism Test Page")

    def test_meta_description_extraction(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert result["meta_description"] == "This is a test meta description for QA."
        assert result["meta_description_length"] == len("This is a test meta description for QA.")

    def test_canonical_extraction(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert result["canonical_url"] == "https://example.com/test"
        assert result["canonical_is_self"] is True
        assert result["canonical_is_different"] is False

    def test_heading_counts(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert len(result["headings"]["h1"]) == 1
        assert result["headings"]["h1"][0] == "Main Heading"
        assert len(result["headings"]["h2"]) == 2

    def test_schema_type_detection(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert len(result["schema_markup"]) == 1
        assert result["schema_markup"][0]["@type"] == "Product"

    def test_og_tags_extraction(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert "og:title" in result["og_tags"]
        assert result["og_tags"]["og:title"] == "OG Title"

    def test_internal_vs_external_link_separation(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert result["internal_link_count"] == 1
        assert result["internal_links"][0]["destination_url"] == "https://example.com/internal-page"
        assert result["external_link_count"] == 1
        assert result["external_links"][0]["destination_url"] == "https://external.com/page"

    def test_image_alt_text_detection(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert len(result["media"]) == 1
        img = result["media"][0]
        assert img["alt_text"] == "Test image"
        assert img["missing_alt_attribute"] is False
        assert img["missing_alt_text"] is False

    def test_https_detection(self):
        result = extract_page_data(TEST_URL, DETERMINISTIC_HTML)
        assert result["is_https"] is True

    def test_http_url_flagged(self):
        result = extract_page_data("http://example.com/insecure", DETERMINISTIC_HTML)
        assert result["is_https"] is False
        assert "http_url_not_https" in result["seo_issues"]


# ── 1A.4 — Lighthouse Graceful Fallback ──────────────────────────────────────

class TestLighthouseFallback:
    """
    1A.4: run_lighthouse() must degrade gracefully when CLI is unavailable.
    We test the fallback path without actually invoking Lighthouse.
    """

    def test_tech_metrics_pages_have_url_field(self):
        """tech_metrics.json: every page must have 'url' (minimal structure check)."""
        data = _load_json(TECH_METRICS)
        for page in data["pages"]:
            assert "url" in page, f"tech_metrics page missing 'url': {page}"

    def test_tech_metrics_lighthouse_fields_are_numeric_or_none(self):
        """Lighthouse fields must be numeric or None — never strings or dicts."""
        data = _load_json(TECH_METRICS)
        lighthouse_fields = ("lcp_ms", "cls_score", "fid_ms", "tbt_ms",
                             "performance_score", "seo_score")
        for page in data["pages"]:
            for field in lighthouse_fields:
                if field in page:
                    val = page[field]
                    assert val is None or isinstance(val, (int, float)), (
                        f"[{page['url']}] {field} must be numeric or None, got {type(val).__name__}: {val!r}"
                    )

    def test_run_lighthouse_returns_empty_dict_when_not_installed(self, monkeypatch):
        """run_lighthouse() must return {} gracefully when 'lighthouse' binary is absent."""
        import subprocess
        original_run = subprocess.run

        def mock_run(*args, **kwargs):
            raise FileNotFoundError("lighthouse not found")

        monkeypatch.setattr(subprocess, "run", mock_run)
        result = run_lighthouse("https://example.com/test")
        assert result == {}, f"Expected empty dict on missing CLI, got: {result}"

    def test_run_lighthouse_returns_empty_dict_on_timeout(self, monkeypatch):
        """run_lighthouse() must return {} gracefully on timeout."""
        import subprocess

        def mock_run(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="lighthouse", timeout=90)

        monkeypatch.setattr(subprocess, "run", mock_run)
        result = run_lighthouse("https://example.com/test")
        assert result == {}, f"Expected empty dict on timeout, got: {result}"


# ── 1A.6 — Edge Case Extraction ──────────────────────────────────────────────

class TestEdgeCaseExtraction:
    """
    1A.6: extract_page_data() must not crash on malformed or unusual inputs.
    Validates graceful handling per spec.
    """

    def test_page_with_no_h1(self):
        html = """<html><head><title>No H1 Page</title></head>
        <body><h2>Subtitle Only</h2><p>Some content here that is long enough.</p></body></html>"""
        result = extract_page_data("https://example.com/no-h1", html)
        assert result["headings"]["h1"] == [], "Should have empty h1 list, not crash"
        assert "h1_missing" in result["seo_issues"]

    def test_page_with_multiple_h1s(self):
        html = """<html><head><title>Multiple H1</title></head>
        <body>
          <h1>First H1</h1>
          <h1>Second H1</h1>
          <h1>Third H1</h1>
        </body></html>"""
        result = extract_page_data("https://example.com/multi-h1", html)
        assert len(result["headings"]["h1"]) == 3, "Should capture all 3 H1s"
        h1_issues = [i for i in result["seo_issues"] if "h1_multiple" in i]
        assert h1_issues, "Should flag h1_multiple in seo_issues"

    def test_broken_schema_json_skipped_gracefully(self):
        html = """<html><head>
          <script type="application/ld+json">{invalid json ~~~}</script>
          <script type="application/ld+json">{"@type": "Product", "name": "Valid"}</script>
        </head><body><h1>Test</h1></body></html>"""
        result = extract_page_data("https://example.com/broken-schema", html)
        # Broken JSON should be skipped; valid one should be captured
        assert len(result["schema_markup"]) == 1, (
            f"Expected 1 valid schema, got {len(result['schema_markup'])}: {result['schema_markup']}"
        )
        assert result["schema_markup"][0]["@type"] == "Product"

    def test_page_with_no_title(self):
        html = """<html><head></head><body><h1>Heading</h1></body></html>"""
        result = extract_page_data("https://example.com/no-title", html)
        assert result["title"] == ""
        assert result["title_length"] == 0
        assert "title_missing" in result["seo_issues"]

    def test_page_with_no_meta_description(self):
        html = """<html><head><title>No Meta</title></head><body></body></html>"""
        result = extract_page_data("https://example.com/no-meta", html)
        assert result["meta_description"] == ""
        assert "meta_description_missing" in result["seo_issues"]

    def test_page_with_no_canonical(self):
        html = """<html><head><title>No Canonical</title></head><body></body></html>"""
        result = extract_page_data("https://example.com/no-canonical", html)
        assert result["canonical_url"] == ""
        assert result["canonical_is_self"] is False
        assert result["canonical_is_different"] is False

    def test_redirect_status_code_flagged(self):
        html = """<html><head><title>Redirect</title></head><body></body></html>"""
        result = extract_page_data(
            "https://example.com/redirect",
            html,
            status_code=301,
            redirected_url="https://example.com/new-location",
        )
        redirect_issues = [i for i in result["seo_issues"] if "redirect_301" in i]
        assert redirect_issues, "Should flag 301 redirect in seo_issues"

    def test_4xx_status_code_handled(self):
        """extract_page_data with 4xx status_code must not crash."""
        html = """<html><head><title>Not Found</title></head><body></body></html>"""
        result = extract_page_data(
            "https://example.com/missing",
            html,
            status_code=404,
        )
        assert result["status_code"] == 404
        assert isinstance(result["seo_issues"], list)

    def test_empty_html_does_not_crash(self):
        result = extract_page_data("https://example.com/empty", "")
        assert result["title"] == ""
        assert result["headings"]["h1"] == []
        assert result["schema_markup"] == []

    def test_image_missing_alt_attribute_detected(self):
        html = """<html><head><title>Images</title></head>
        <body>
          <img src="/no-alt.jpg">
          <img src="/empty-alt.jpg" alt="">
          <img src="/has-alt.jpg" alt="Descriptive text">
        </body></html>"""
        result = extract_page_data("https://example.com/images", html)
        missing_attr = [m for m in result["media"] if m["missing_alt_attribute"]]
        missing_text = [m for m in result["media"] if m["missing_alt_text"]]
        assert len(missing_attr) == 1, f"Expected 1 img missing alt attribute, got {len(missing_attr)}"
        assert len(missing_text) == 1, f"Expected 1 img with empty alt text, got {len(missing_text)}"

    def test_unsafe_cross_origin_link_detected(self):
        html = """<html><head><title>Test</title></head>
        <body>
          <a href="https://external.com" target="_blank">Unsafe Link</a>
          <a href="https://safe.com" target="_blank" rel="noopener noreferrer">Safe Link</a>
        </body></html>"""
        result = extract_page_data("https://example.com/links", html)
        unsafe = [l for l in result["external_links"] if l.get("unsafe_cross_origin")]
        safe = [l for l in result["external_links"] if not l.get("unsafe_cross_origin")]
        assert len(unsafe) == 1, f"Expected 1 unsafe cross-origin link, got {len(unsafe)}"
        assert len(safe) == 1, f"Expected 1 safe link, got {len(safe)}"
        assert "unsafe_cross_origin_links (1)" in result["seo_issues"]

    def test_protocol_relative_resource_detected(self):
        html = """<html><head>
          <script src="//cdn.example.com/script.js"></script>
        </head><body><h1>Test</h1></body></html>"""
        result = extract_page_data("https://example.com/proto-relative", html)
        assert len(result["protocol_relative_resources"]) >= 1
        proto_issues = [i for i in result["seo_issues"] if "protocol_relative" in i]
        assert proto_issues, "Should flag protocol-relative resources"

    def test_long_title_flagged(self):
        long_title = "A" * 65  # > TITLE_MAX_CHARS (60)
        html = f"""<html><head><title>{long_title}</title></head><body></body></html>"""
        result = extract_page_data("https://example.com/long-title", html)
        title_issues = [i for i in result["seo_issues"] if "title_over_60_chars" in i]
        assert title_issues, f"Expected title_over_60_chars issue, got: {result['seo_issues']}"

    def test_long_meta_description_flagged(self):
        long_meta = "B" * 160  # > META_MAX_CHARS (155)
        html = f"""<html><head>
          <title>Test</title>
          <meta name="description" content="{long_meta}">
        </head><body></body></html>"""
        result = extract_page_data("https://example.com/long-meta", html)
        meta_issues = [i for i in result["seo_issues"] if "meta_description_over" in i]
        assert meta_issues, f"Expected meta_description_over issue, got: {result['seo_issues']}"

    def test_url_with_underscores_flagged(self):
        result = extract_page_data("https://example.com/page_with_underscores", DETERMINISTIC_HTML)
        assert "url_contains_underscores" in result["seo_issues"]

    def test_url_with_uppercase_flagged(self):
        result = extract_page_data("https://example.com/PageWithUppercase", DETERMINISTIC_HTML)
        assert "url_contains_uppercase" in result["seo_issues"]

    def test_heading_hierarchy_non_sequential_flagged(self):
        html = """<html><head><title>Test</title></head>
        <body>
          <h1>Main</h1>
          <h3>Skipped H2</h3>
        </body></html>"""
        result = extract_page_data("https://example.com/non-seq-heading", html)
        non_seq = [i for i in result["seo_issues"] if "heading_non_sequential" in i]
        assert non_seq, f"Expected heading_non_sequential issue, got: {result['seo_issues']}"

    def test_canonicalised_page_flagged(self):
        """canonical pointing to a different URL should be flagged."""
        html = """<html><head>
          <title>Test</title>
          <link rel="canonical" href="https://example.com/canonical-target">
        </head><body></body></html>"""
        result = extract_page_data("https://example.com/original-page", html)
        assert result["canonical_is_different"] is True
        canonical_issues = [i for i in result["seo_issues"] if "canonical_canonicalised" in i]
        assert canonical_issues, f"Expected canonical_canonicalised issue, got: {result['seo_issues']}"


# ── Flesch Score Sanity ───────────────────────────────────────────────────────

class TestFleschScore:
    """Quick sanity checks for the readability scorer."""

    def test_very_easy_text(self):
        text = "I am a boy. The cat is big. We run fast."
        score = _flesch_score(text)
        assert score is not None
        assert score > 70, f"Simple text should score > 70, got {score}"

    def test_returns_none_for_empty_text(self):
        assert _flesch_score("") is None
        assert _flesch_score("   ") is None

    def test_score_clamped_between_0_and_100(self):
        # Extremely long sentences with complex words
        complex_text = "Antidisestablishmentarianism electroencephalographically supercalifragilisticexpialidocious. " * 5
        score = _flesch_score(complex_text)
        if score is not None:
            assert 0.0 <= score <= 100.0, f"Score out of range: {score}"
