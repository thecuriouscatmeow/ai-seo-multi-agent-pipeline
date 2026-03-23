"""
Test crawler/competitor_crawler.py — editorial crawl additions
==============================================================
Covers:
  - _append_competitor_cache(): deduplication, append, create-from-scratch
  - crawl_editorial_competitors(): filters editorial/seo types, caps at 3 URLs

Run:
    python -m pytest agents/tests/test_competitor_crawler_editorial.py -v
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from crawler.competitor_crawler import _append_competitor_cache, crawl_editorial_competitors


# ── _append_competitor_cache ─────────────────────────────────────────────────

class TestAppendCompetitorCache:
    def test_creates_cache_when_missing(self, tmp_path: Path):
        pages = [{"url": "https://healthline.com/diabetes", "title": "Diabetes Guide"}]
        _append_competitor_cache(tmp_path, pages)

        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        assert data["page_count"] == 1
        assert data["pages"][0]["url"] == "https://healthline.com/diabetes"

    def test_appends_new_pages_to_existing_cache(self, tmp_path: Path):
        existing = {
            "crawled_at": "2026-01-01T00:00:00+00:00",
            "page_count": 1,
            "pages": [{"url": "https://kapiva.in/product", "title": "Kapiva"}],
        }
        (tmp_path / "competitor_cache.json").write_text(json.dumps(existing))

        new_page = {"url": "https://healthline.com/article", "title": "Healthline"}
        _append_competitor_cache(tmp_path, [new_page])

        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        assert data["page_count"] == 2
        urls = {p["url"] for p in data["pages"]}
        assert "https://kapiva.in/product" in urls
        assert "https://healthline.com/article" in urls

    def test_deduplicates_by_url(self, tmp_path: Path):
        existing = {
            "crawled_at": "2026-01-01T00:00:00+00:00",
            "page_count": 1,
            "pages": [{"url": "https://healthline.com/article", "title": "Old"}],
        }
        (tmp_path / "competitor_cache.json").write_text(json.dumps(existing))

        duplicate = {"url": "https://healthline.com/article", "title": "New version"}
        _append_competitor_cache(tmp_path, [duplicate])

        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        # Should still be 1 page — duplicate rejected
        assert data["page_count"] == 1
        assert data["pages"][0]["title"] == "Old"

    def test_page_count_matches_pages_list_length(self, tmp_path: Path):
        pages = [
            {"url": "https://a.com/1"},
            {"url": "https://b.com/2"},
            {"url": "https://c.com/3"},
        ]
        _append_competitor_cache(tmp_path, pages)

        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        assert data["page_count"] == len(data["pages"])

    def test_empty_new_pages_does_not_lose_existing(self, tmp_path: Path):
        existing = {
            "crawled_at": "2026-01-01T00:00:00+00:00",
            "page_count": 1,
            "pages": [{"url": "https://existing.com/page"}],
        }
        (tmp_path / "competitor_cache.json").write_text(json.dumps(existing))

        _append_competitor_cache(tmp_path, [])

        data = json.loads((tmp_path / "competitor_cache.json").read_text())
        assert data["page_count"] == 1


# ── crawl_editorial_competitors ──────────────────────────────────────────────

EDITORIAL_DISCOVERY = {
    "top_discoveries": [
        {
            "domain": "healthline.com",
            "domain_type": "editorial",
            "threat_score": 2.5,
            "examples": [
                {"url": "https://healthline.com/diabetes-1", "snippet": "Diabetes guide"},
                {"url": "https://healthline.com/diabetes-2", "snippet": "Blood sugar tips"},
                {"url": "https://healthline.com/diabetes-3", "snippet": "HbA1c info"},
                {"url": "https://healthline.com/diabetes-4", "snippet": "Fourth URL — should be skipped"},
            ],
        },
        {
            "domain": "brandsite.com",
            "domain_type": "brand",
            "threat_score": 1.0,
            "examples": [
                {"url": "https://brandsite.com/product", "snippet": "Buy now"},
            ],
        },
    ]
}


class TestCrawlEditorialCompetitors:
    @pytest.mark.asyncio
    async def test_crawls_only_editorial_and_seo_types(self, tmp_path: Path):
        (tmp_path / "discovered_competitors.json").write_text(json.dumps(EDITORIAL_DISCOVERY))

        crawled_urls: list[str] = []

        async def mock_crawl_page(url, config, source="competitor"):
            crawled_urls.append(url)
            return {"url": url, "title": "Page", "content": ""}

        with patch("crawler.competitor_crawler.crawl_page", side_effect=mock_crawl_page):
            config = {"memory_dir": str(tmp_path)}
            await crawl_editorial_competitors(config)

        # Only healthline (editorial) crawled; brandsite (brand) skipped
        assert all("healthline.com" in u for u in crawled_urls)
        assert not any("brandsite.com" in u for u in crawled_urls)

    @pytest.mark.asyncio
    async def test_caps_at_three_urls_per_domain(self, tmp_path: Path):
        (tmp_path / "discovered_competitors.json").write_text(json.dumps(EDITORIAL_DISCOVERY))

        crawled_urls: list[str] = []

        async def mock_crawl_page(url, config, source="competitor"):
            crawled_urls.append(url)
            return {"url": url, "title": "Page", "content": ""}

        with patch("crawler.competitor_crawler.crawl_page", side_effect=mock_crawl_page):
            config = {"memory_dir": str(tmp_path)}
            await crawl_editorial_competitors(config)

        # healthline has 4 examples but only top 3 should be crawled
        assert len(crawled_urls) == 3
        assert "https://healthline.com/diabetes-4" not in crawled_urls

    @pytest.mark.asyncio
    async def test_pages_tagged_editorial(self, tmp_path: Path):
        (tmp_path / "discovered_competitors.json").write_text(json.dumps(EDITORIAL_DISCOVERY))

        async def mock_crawl_page(url, config, source="competitor"):
            return {"url": url, "title": "Page", "content": ""}

        with patch("crawler.competitor_crawler.crawl_page", side_effect=mock_crawl_page):
            config = {"memory_dir": str(tmp_path)}
            await crawl_editorial_competitors(config)

        if (tmp_path / "competitor_cache.json").exists():
            cache = json.loads((tmp_path / "competitor_cache.json").read_text())
            for page in cache["pages"]:
                assert page["competitor_type"] in ("editorial", "seo")
                assert page["product_slug"] is None

    @pytest.mark.asyncio
    async def test_no_crawl_if_no_editorial_entries(self, tmp_path: Path):
        no_editorial = {
            "top_discoveries": [
                {
                    "domain": "brandsite.com",
                    "domain_type": "brand",
                    "examples": [{"url": "https://brandsite.com/p", "snippet": ""}],
                }
            ]
        }
        (tmp_path / "discovered_competitors.json").write_text(json.dumps(no_editorial))

        crawled_urls: list[str] = []

        async def mock_crawl_page(url, config, source="competitor"):
            crawled_urls.append(url)
            return {"url": url, "title": "Page", "content": ""}

        with patch("crawler.competitor_crawler.crawl_page", side_effect=mock_crawl_page):
            config = {"memory_dir": str(tmp_path)}
            await crawl_editorial_competitors(config)

        assert crawled_urls == []

    @pytest.mark.asyncio
    async def test_no_op_if_discovered_file_missing(self, tmp_path: Path):
        # No discovered_competitors.json written — should return silently
        async def mock_crawl_page(url, config, source="competitor"):  # pragma: no cover
            raise AssertionError("crawl_page should not be called")

        with patch("crawler.competitor_crawler.crawl_page", side_effect=mock_crawl_page):
            config = {"memory_dir": str(tmp_path)}
            await crawl_editorial_competitors(config)  # No error
