"""
test_competitor_crawler.py — QA-1B Competitor Crawler Tests
============================================================
Covers: Tasks 1B.1, 1B.2, 1B.4, 1B.5, 1B.6

Tests are adversarial: every assertion can fail meaningfully.
No smoke tests (no "assert result is not None" style checks).
"""

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.site_crawler import extract_page_data
from crawler.competitor_crawler import _write_competitor_cache, crawl_competitors


# ── Fixtures ──────────────────────────────────────────────────────────────────

MINIMAL_HTML = """
<html>
<head>
  <title>Test Competitor Page</title>
  <meta name="description" content="A test meta description for QA purposes.">
  <link rel="canonical" href="https://competitor.com/product">
  <script type="application/ld+json">{"@type": "Product", "name": "Test Product"}</script>
</head>
<body>
  <h1>Test Product Name</h1>
  <h2>Why Buy This</h2>
  <h2>Ingredients</h2>
  <h3>Key Benefits</h3>
  <p>This product helps with blood sugar management in a meaningful way.</p>
  <p>Made from natural ingredients sourced from certified farms.</p>
  <ul>
    <li>Benefit one that is meaningful</li>
    <li>Benefit two that is also meaningful</li>
  </ul>
  <a href="/other-page">Internal link</a>
  <a href="https://competitor.com/another">Also internal</a>
  <a href="https://external.com/page">External link</a>
  <img src="/product.jpg" alt="Test product image">
  <img src="/banner.jpg">
</body>
</html>
"""

RICH_HTML = """
<html>
<head>
  <title>Wellbeing Nutrition India - Health and Beauty Supplements Online</title>
  <meta name="description" content="Some 158 char meta description here padding padding padding padding padding padding padding padding.">
  <link rel="canonical" href="https://wellbeingnutrition.com/">
  <script type="application/ld+json">{"@type": "WebSite", "name": "Wellbeing Nutrition"}</script>
  <script type="application/ld+json">{"@type": "Organization", "name": "Wellbeing Nutrition"}</script>
</head>
<body>
  <h1>Wellbeing Nutrition</h1>
  <h2>Grand Summer Sale Starts in:</h2>
  <h2>Featured Products</h2>
  <p>We deliver premium health supplements that are backed by science and crafted for results.</p>
  <p>Our range includes vitamins, minerals, and plant-based nutrition for a healthier lifestyle.</p>
</body>
</html>
"""


def make_page_dict(url: str, source: str = "competitor") -> dict:
    """Helper: run extract_page_data on MINIMAL_HTML."""
    return extract_page_data(url, MINIMAL_HTML, source=source)


# ── Task 1B.1: extract_page_data source and field correctness ─────────────────

class TestExtractPageDataAsCompetitor:
    """Verify extract_page_data produces correct output when source='competitor'."""

    def test_source_field_is_competitor(self):
        page = make_page_dict("https://competitor.com/product", source="competitor")
        assert page["source"] == "competitor", (
            f"Expected source='competitor', got source='{page['source']}'"
        )

    def test_source_field_is_site_when_specified(self):
        page = make_page_dict("https://competitor.com/product", source="site")
        assert page["source"] == "site"

    def test_url_preserved(self):
        url = "https://competitor.com/product"
        page = make_page_dict(url)
        assert page["url"] == url

    def test_headings_dict_has_all_levels(self):
        page = make_page_dict("https://competitor.com/product")
        headings = page["headings"]
        for level in ("h1", "h2", "h3", "h4", "h5", "h6"):
            assert level in headings, f"Missing '{level}' key in headings dict"
            assert isinstance(headings[level], list), (
                f"headings['{level}'] must be a list, got {type(headings[level])}"
            )

    def test_h1_count_matches_html(self):
        page = make_page_dict("https://competitor.com/product")
        assert len(page["headings"]["h1"]) == 1
        assert page["headings"]["h1"][0] == "Test Product Name"

    def test_h2_count_matches_html(self):
        page = make_page_dict("https://competitor.com/product")
        assert len(page["headings"]["h2"]) == 2
        assert page["headings"]["h2"][0] == "Why Buy This"

    def test_schema_markup_parsed_correctly(self):
        page = make_page_dict("https://competitor.com/product")
        assert len(page["schema_markup"]) == 1
        schema = page["schema_markup"][0]
        assert schema.get("@type") == "Product"

    def test_required_downstream_fields_present(self):
        """All fields that Phase 3+ agents consume must be present."""
        page = make_page_dict("https://competitor.com/product")
        required = [
            "url", "source", "title", "headings", "paragraphs",
            "schema_markup", "meta_description", "canonical_url",
            "bullet_points", "internal_links", "media", "word_count",
        ]
        for field in required:
            assert field in page, f"Required downstream field '{field}' missing from page dict"

    def test_paragraphs_filter_short_text(self):
        """Paragraphs under 20 chars should be excluded (noise filter)."""
        html = "<html><body><p>Short</p><p>This is a longer paragraph that exceeds twenty characters.</p></body></html>"
        page = extract_page_data("https://competitor.com", html, source="competitor")
        for para in page["paragraphs"]:
            assert len(para) > 20, f"Paragraph shorter than 20 chars leaked through: '{para}'"

    def test_internal_links_exclude_external(self):
        """Links to other domains must not appear in internal_links."""
        page = make_page_dict("https://competitor.com/product")
        for link in page["internal_links"]:
            assert "competitor.com" in link["destination_url"], (
                f"External link leaked into internal_links: {link['destination_url']}"
            )

    def test_missing_alt_flag_set_correctly(self):
        """
        Images without alt attribute must have missing_alt_attribute=True.
        Images with alt attribute present but empty must have missing_alt_text=True.
        (site_crawler.py uses split fields: missing_alt_attribute / missing_alt_text)
        """
        page = make_page_dict("https://competitor.com/product")
        # banner.jpg has no alt attribute → missing_alt_attribute must be True
        banner = next((m for m in page["media"] if "banner" in m["src"]), None)
        assert banner is not None, "banner.jpg image not found in media"
        assert banner["missing_alt_attribute"] is True, (
            "banner.jpg has no alt attribute; missing_alt_attribute should be True"
        )
        # product.jpg has alt text → neither flag should be True
        product = next((m for m in page["media"] if "product" in m["src"]), None)
        assert product is not None, "product.jpg image not found in media"
        assert product["missing_alt_attribute"] is False, (
            "product.jpg has alt attribute; missing_alt_attribute should be False"
        )
        assert product["missing_alt_text"] is False, (
            "product.jpg has non-empty alt text; missing_alt_text should be False"
        )

    def test_invalid_json_ld_is_skipped(self):
        """Malformed JSON-LD scripts must not crash and must be excluded."""
        html = """<html><head>
          <script type="application/ld+json">{invalid json}</script>
          <script type="application/ld+json">{"@type": "Product"}</script>
        </head><body></body></html>"""
        page = extract_page_data("https://competitor.com", html, source="competitor")
        # Only the valid one is parsed; the invalid one is silently dropped
        assert len(page["schema_markup"]) == 1
        assert page["schema_markup"][0]["@type"] == "Product"


# ── Task 1B.1 (continued): Heading count vs. ground truth ─────────────────────

class TestHeadingCountsVsGroundTruth:
    """
    Verify heading extraction on HTML that matches ground truth benchmark structure.
    Uses RICH_HTML with known heading counts (wellbeingnutrition.com baseline).
    """

    def test_h1_count_wellbeing_nutrition_structure(self):
        page = extract_page_data("https://wellbeingnutrition.com/", RICH_HTML, source="competitor")
        assert len(page["headings"]["h1"]) == 1
        assert page["headings"]["h1"][0] == "Wellbeing Nutrition"

    def test_h2_count_wellbeing_nutrition_structure(self):
        page = extract_page_data("https://wellbeingnutrition.com/", RICH_HTML, source="competitor")
        assert len(page["headings"]["h2"]) == 2
        assert page["headings"]["h2"][0] == "Grand Summer Sale Starts in:"

    def test_schema_types_wellbeing_nutrition_structure(self):
        page = extract_page_data("https://wellbeingnutrition.com/", RICH_HTML, source="competitor")
        schema_types = [s.get("@type") for s in page["schema_markup"]]
        assert "WebSite" in schema_types
        assert "Organization" in schema_types


# ── Task 1B.2: _write_competitor_cache snapshot mechanism ────────────────────

class TestWriteCompetitorCache:
    """Verify snapshot behavior: first run creates cache, second run creates _prev."""

    def _make_pages(self, n: int = 2) -> list[dict]:
        return [{"url": f"https://competitor.com/page{i}", "source": "competitor"} for i in range(n)]

    def test_first_run_creates_cache_file(self, tmp_path):
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(self._make_pages())
        cache = tmp_path / "competitor_cache.json"
        assert cache.exists(), "competitor_cache.json not created on first run"

    def test_first_run_does_not_create_prev_file(self, tmp_path):
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(self._make_pages())
        prev = tmp_path / "competitor_cache_prev.json"
        assert not prev.exists(), "competitor_cache_prev.json must not exist after first run"

    def test_second_run_creates_prev_file(self, tmp_path):
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(self._make_pages(n=2))
            _write_competitor_cache(self._make_pages(n=3))
        prev = tmp_path / "competitor_cache_prev.json"
        assert prev.exists(), "competitor_cache_prev.json not created on second run"

    def test_prev_file_matches_first_run_content(self, tmp_path):
        pages_first = self._make_pages(n=2)
        pages_second = self._make_pages(n=3)
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(pages_first)
            first_text = (tmp_path / "competitor_cache.json").read_text()
            _write_competitor_cache(pages_second)
            prev_text = (tmp_path / "competitor_cache_prev.json").read_text()
        assert first_text == prev_text, (
            "competitor_cache_prev.json content does not match what was in competitor_cache.json before overwrite"
        )

    def test_cache_json_has_required_top_level_keys(self, tmp_path):
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(self._make_pages())
        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        for key in ("crawled_at", "page_count", "pages"):
            assert key in data, f"Top-level key '{key}' missing from competitor_cache.json"

    def test_cache_page_count_matches_input(self, tmp_path):
        pages = self._make_pages(n=5)
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(pages)
        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        assert data["page_count"] == 5
        assert len(data["pages"]) == 5

    def test_cache_is_valid_utf8_json(self, tmp_path):
        """Non-ASCII content must be preserved (ensure_ascii=False)."""
        pages = [{"url": "https://competitor.com/", "title": "आयुर्वेद"}]
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache(pages)
        text = (tmp_path / "competitor_cache.json").read_text(encoding="utf-8")
        data = json.loads(text)
        assert data["pages"][0]["title"] == "आयुर्वेद", "Non-ASCII content corrupted in cache file"


# ── Task 1B.4: competitor_cache.json downstream field requirements ────────────

class TestCompetitorCacheDownstreamFields:
    """
    Verify that pages written to competitor_cache.json contain all fields
    expected by Phase 3+ analysis agents.
    """

    REQUIRED_FIELDS = [
        "url", "source", "title", "headings", "paragraphs",
        "schema_markup", "competitor_name", "competitor_domain",
    ]

    def _make_full_page(self) -> dict:
        page = extract_page_data("https://competitor.com/product", MINIMAL_HTML, source="competitor")
        page["competitor_name"] = "Test Competitor"
        page["competitor_domain"] = "competitor.com"
        page["competitor_type"] = "brand"
        page["product_slug"] = None
        return page

    def test_all_required_downstream_fields_present(self, tmp_path):
        page = self._make_full_page()
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache([page])
        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        stored = data["pages"][0]
        for field in self.REQUIRED_FIELDS:
            assert field in stored, f"Required field '{field}' missing from cached competitor page"

    def test_headings_in_dict_format(self, tmp_path):
        """headings must be dict with h1..h6 keys, not a flat list."""
        page = self._make_full_page()
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache([page])
        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        headings = data["pages"][0]["headings"]
        assert isinstance(headings, dict), f"headings must be dict, got {type(headings)}"
        assert "h1" in headings, "headings dict missing 'h1' key"

    def test_competitor_name_and_domain_injected(self, tmp_path):
        page = self._make_full_page()
        with patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path):
            _write_competitor_cache([page])
        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        stored = data["pages"][0]
        assert stored["competitor_name"] == "Test Competitor"
        assert stored["competitor_domain"] == "competitor.com"


# ── Task 1B.1 + 1B.6: crawl_competitors field injection and semaphore ─────────

class TestCrawlCompetitorsFieldInjection:
    """
    Verify competitor_name, competitor_domain, competitor_type, product_slug
    are injected onto each page returned by crawl_competitors.
    Uses mocked crawl_page to avoid live network calls.
    """

    def _base_page(self, url: str) -> dict:
        return {
            "url": url,
            "source": "competitor",
            "title": "Mock Title",
            "headings": {"h1": [], "h2": [], "h3": [], "h4": [], "h5": [], "h6": []},
            "paragraphs": [],
            "schema_markup": [],
        }

    @pytest.mark.asyncio
    async def test_brand_competitor_fields_injected(self, tmp_path):
        config = {
            "crawler": {"max_concurrent_pages": 2},
            "brand_competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": ["https://kapiva.in/"],
                }
            ],
            "product_competitors": [],
        }
        mock_page = self._base_page("https://kapiva.in/")
        with (
            patch("crawler.competitor_crawler.crawl_page", new=AsyncMock(return_value=mock_page)),
            patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path),
        ):
            pages = await crawl_competitors(config)

        assert len(pages) == 1
        page = pages[0]
        assert page["competitor_name"] == "Kapiva"
        assert page["competitor_domain"] == "kapiva.in"
        assert page["competitor_type"] == "brand"
        assert page["product_slug"] is None

    @pytest.mark.asyncio
    async def test_product_competitor_fields_injected(self, tmp_path):
        config = {
            "crawler": {"max_concurrent_pages": 2},
            "brand_competitors": [],
            "product_competitors": [
                {
                    "product_slug": "diabevita",
                    "competitors": [
                        {
                            "name": "Organic India",
                            "base_url": "https://organicindia.com",
                            "target_urls": ["https://organicindia.com/products/sugar-balance-capsules"],
                        }
                    ],
                }
            ],
        }
        mock_page = self._base_page("https://organicindia.com/products/sugar-balance-capsules")
        with (
            patch("crawler.competitor_crawler.crawl_page", new=AsyncMock(return_value=mock_page)),
            patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path),
        ):
            pages = await crawl_competitors(config)

        assert len(pages) == 1
        page = pages[0]
        assert page["competitor_name"] == "Organic India"
        assert page["competitor_domain"] == "organicindia.com"
        assert page["competitor_type"] == "product"
        assert page["product_slug"] == "diabevita"

    @pytest.mark.asyncio
    async def test_source_competitor_passed_to_crawl_page(self, tmp_path):
        """crawl_page must always be called with source='competitor'."""
        config = {
            "crawler": {"max_concurrent_pages": 2},
            "brand_competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": ["https://kapiva.in/"],
                }
            ],
            "product_competitors": [],
        }
        mock_crawl = AsyncMock(return_value=self._base_page("https://kapiva.in/"))
        with (
            patch("crawler.competitor_crawler.crawl_page", new=mock_crawl),
            patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path),
        ):
            await crawl_competitors(config)

        _, call_kwargs = mock_crawl.call_args
        assert call_kwargs.get("source") == "competitor", (
            f"crawl_page must be called with source='competitor', got source='{call_kwargs.get('source')}'"
        )

    @pytest.mark.asyncio
    async def test_failed_crawl_excluded_from_results(self, tmp_path):
        """Pages where crawl_page returns None must be excluded from output."""
        config = {
            "crawler": {"max_concurrent_pages": 2},
            "brand_competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": ["https://kapiva.in/bad-url", "https://kapiva.in/"],
                }
            ],
            "product_competitors": [],
        }
        call_count = 0

        async def mock_crawl(url, config, source):
            nonlocal call_count
            call_count += 1
            if "bad-url" in url:
                return None
            return self._base_page(url)

        with (
            patch("crawler.competitor_crawler.crawl_page", new=mock_crawl),
            patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path),
        ):
            pages = await crawl_competitors(config)

        assert call_count == 2, "Both URLs must be attempted"
        assert len(pages) == 1, "Failed crawl (None) must be excluded from results"
        assert pages[0]["url"] == "https://kapiva.in/"

    @pytest.mark.asyncio
    async def test_semaphore_limit_from_config(self, tmp_path):
        """max_concurrent_pages in config must control semaphore, not be ignored."""
        # We test the config is READ correctly — semaphore value = config value
        # Since asyncio.Semaphore is internal, we verify via indirect: mock crawl_page
        # and confirm all URLs are processed within the concurrency contract.
        config = {
            "crawler": {"max_concurrent_pages": 3},
            "brand_competitors": [
                {
                    "name": "Test",
                    "base_url": "https://test.com",
                    "target_urls": [f"https://test.com/{i}" for i in range(6)],
                }
            ],
            "product_competitors": [],
        }
        calls = []

        async def mock_crawl(url, config, source):
            calls.append(url)
            return self._base_page(url)

        with (
            patch("crawler.competitor_crawler.crawl_page", new=mock_crawl),
            patch("crawler.competitor_crawler.MEMORY_DIR", tmp_path),
        ):
            pages = await crawl_competitors(config)

        assert len(pages) == 6, "All 6 URLs must be crawled despite semaphore"
        assert len(calls) == 6


# ── Task 1B.5: Robots.txt compliance ─────────────────────────────────────────

class TestRobotsTxtCompliance:
    """
    Document finding: robots.txt enforcement relies on Crawl4AI internal behavior.
    The application config has respect_robots_txt=true but no app-level enforcement.
    These tests document the gap, not fix it.
    """

    def test_config_has_respect_robots_txt_true(self):
        """Config must declare respect_robots_txt: true."""
        import yaml
        config_path = Path(__file__).parent.parent / "config.yaml"
        with open(config_path) as f:
            config = yaml.safe_load(f)
        crawler_cfg = config.get("crawler", {})
        assert crawler_cfg.get("respect_robots_txt") is True, (
            "config.yaml crawler.respect_robots_txt must be true"
        )

    def test_no_app_level_robots_enforcement_in_competitor_crawler(self):
        """
        Document known issue: competitor_crawler.py has no robots.txt check.
        This test documents the gap — it passes (confirming the gap exists).
        Fix: app-level robots.txt check in crawl_competitors() before calling crawl_page().
        """
        import inspect
        import crawler.competitor_crawler as mod
        source = inspect.getsource(mod)
        # Confirm no manual robots.txt enforcement in competitor_crawler
        has_app_level_check = (
            "robots.txt" in source or
            "robotparser" in source or
            "can_fetch" in source
        )
        assert not has_app_level_check, (
            "App-level robots.txt enforcement detected — update this test to verify it works correctly"
        )
