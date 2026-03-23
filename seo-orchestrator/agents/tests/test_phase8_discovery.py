"""
Test Phase 8 — Competitor Discovery Agent
=========================================
Verifies that the CompetitorDiscoveryAgent correctly processes keyword seeds
built from product names + .seo-context keyword files and ranks discovered
domains based on threat score.

Mocks the SERPService to avoid API dependency.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase8_discovery.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.competitor_discovery import CompetitorDiscoveryAgent

# ── Fixture Data ─────────────────────────────────────────────────────────────

# A minimal {slug}_keywords.json in the new tiered format.
FIXTURE_KEYWORDS = {
    "tier1": [
        {"keyword": "berberine", "vol_india": 5000},
        {"keyword": "sugar free supplement", "vol_india": 3000},
    ],
    "tier2": [
        {"keyword": "diabetes powder", "vol_india": 2000},
    ],
}

MOCK_SERP_RESULTS = {
    "testproduct": [
        {"domain": "new-competitor.com", "title": "Test Product Review", "url": "https://new-competitor.com/test"},
    ],
    "berberine": [
        {"domain": "new-competitor.com", "title": "Best Berberine", "url": "https://new-competitor.com/best"},
        {"domain": "amazon.com", "title": "Buy Berberine", "url": "https://amazon.com/buy"},
    ],
    "sugar free supplement": [
        {"domain": "new-competitor.com", "title": "Sugar Free Life", "url": "https://new-competitor.com/sugar-free"},
        {"domain": "wellbeingnutrition.com", "title": "Wellbeing Sugar Free", "url": "https://wellbeingnutrition.com/1"},
    ],
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_dirs(tmp_path: Path):
    """Set up both .seo-memory and .seo-context dirs with fixture files."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()

    ctx = tmp_path / ".seo-context" / "testproduct"
    ctx.mkdir(parents=True)
    (ctx / "testproduct_keywords.json").write_text(
        json.dumps(FIXTURE_KEYWORDS), encoding="utf-8"
    )

    return mem, ctx


@pytest.fixture
def mock_config(tmp_dirs):
    mem, ctx = tmp_dirs
    # Derive context_dir from the parent of the slug-named subfolder.
    context_dir = str(ctx.parent)
    return {
        "site": {
            "base_url": "https://ecowellonline.com",
            "products": [
                {"slug": "testproduct"},
            ],
        },
        "brand_competitors": [
            {"name": "Wellbeing", "base_url": "https://wellbeingnutrition.com"}
        ],
        "product_competitors": [],
        "output": {
            "memory_dir": str(mem),
            "context_dir": context_dir,
        },
    }

# ── Tests ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_discovery_agent_logic(tmp_dirs, mock_config: dict) -> None:
    mem, _ = tmp_dirs

    with patch("agents.competitor_discovery.SERPService.search", new_callable=AsyncMock) as mock_search:

        def side_effect(query, num_results=10):
            return MOCK_SERP_RESULTS.get(query, [])

        mock_search.side_effect = side_effect

        agent = CompetitorDiscoveryAgent(mock_config)
        result = await agent.run()

        assert result["agent"] == "CompetitorDiscoveryAgent"
        assert result["summary"]["new_competitors_found"] > 0

        # Verify ranking
        discoveries = result["top_discoveries"]
        domains = [d["domain"] for d in discoveries]

        # 'new-competitor.com' should be found (it ranks for multiple keywords)
        assert "new-competitor.com" in domains

        # 'amazon.com' should be ignored (it's in noise_domains)
        assert "amazon.com" not in domains

        # 'wellbeingnutrition.com' should be ignored (it's a known competitor)
        assert "wellbeingnutrition.com" not in domains

        # Verify legacy output file
        assert (mem / "discovered_competitors.json").exists()

        # Verify registry is written
        assert (mem / "competitor_registry.json").exists()


@pytest.mark.asyncio
async def test_discovery_uses_product_slug_as_seed(tmp_dirs, mock_config: dict) -> None:
    """The product slug itself should be one of the seed queries."""
    mem, _ = tmp_dirs

    searched_queries: list[str] = []

    async def _mock_search(query, num_results=10):
        searched_queries.append(query)
        return []

    with patch("agents.competitor_discovery.SERPService.search", new_callable=AsyncMock) as mock_search:
        mock_search.side_effect = _mock_search

        agent = CompetitorDiscoveryAgent(mock_config)
        await agent.run()

    assert "testproduct" in searched_queries


@pytest.mark.asyncio
async def test_discovery_uses_top_volume_keywords(tmp_dirs, mock_config: dict) -> None:
    """Top-volume keywords from keywords.json should appear in seed queries."""
    mem, _ = tmp_dirs

    searched_queries: list[str] = []

    async def _mock_search(query, num_results=10):
        searched_queries.append(query)
        return []

    with patch("agents.competitor_discovery.SERPService.search", new_callable=AsyncMock) as mock_search:
        mock_search.side_effect = _mock_search

        agent = CompetitorDiscoveryAgent(mock_config)
        await agent.run()

    # "berberine" has the highest vol_india in the fixture, so must be seeded.
    assert "berberine" in searched_queries


@pytest.mark.asyncio
async def test_discovery_no_products_returns_no_keywords_found(tmp_path: Path) -> None:
    """If config has no products, run() should return status=no_keywords_found."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    config = {
        "site": {"base_url": "https://ecowellonline.com", "products": []},
        "brand_competitors": [],
        "product_competitors": [],
        "output": {"memory_dir": str(mem)},
    }

    with patch("agents.competitor_discovery.SERPService.search", new_callable=AsyncMock):
        agent = CompetitorDiscoveryAgent(config)
        result = await agent.run()

    assert result.get("status") == "no_keywords_found"
