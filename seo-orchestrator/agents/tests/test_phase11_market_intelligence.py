"""
Test Phase 11 — Market Intelligence Agent
==========================================
Verifies scorecard aggregation, growth stage detection, traffic value,
and output schema.

Run:
    python -m pytest agents/tests/test_phase11_market_intelligence.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.market_intelligence_agent import MarketIntelligenceAgent


# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_QUERY_MAP = {
    "agent": "QueryIntelligenceAgent",
    "total_seeds": 10,
    "total_queries": 10,
    "clusters": [
        {
            "cluster_id": "cluster_0",
            "cluster_name": "blood sugar",
            "query_count": 3,
            "queries": ["blood sugar control", "blood sugar supplement", "blood sugar powder"],
            "intent_breakdown": {"informational": 1, "commercial": 2},
            "demand_breakdown": {"high": 1, "medium": 2},
            "primary_intent": "commercial",
        }
    ],
    "question_graph": [],
    "uncovered_territories": [],
}

FIXTURE_EAT = {
    "agent": "EEATAgent",
    "average_eat_score": 4.5,
    "pages": [
        {
            "url": "https://example.com/product",
            "page_type": "product",
            "eat_score": 4.5,
            "signals": {
                "expertise": {"count": 2, "score": 4},
                "trust": {"count": 1, "score": 3},
                "authorship": {"count": 0, "score": 0},
                "authority_references": {"count": 3, "score": 5},
            },
        }
    ],
}

FIXTURE_SERP = {
    "agent": "SERPAgent",
    "pages": [
        {
            "url": "https://example.com/product",
            "heading_coverage": {"coverage_score": 6},
        }
    ],
}

FIXTURE_FUNNEL = {
    "agent": "FunnelAgent",
    "funnel_balance": {
        "tofu": {"count": 1, "pct": 14.3},
        "mofu": {"count": 0, "pct": 0},
        "bofu": {"count": 6, "pct": 85.7},
    },
}

FIXTURE_SYNTHESIS = {
    "agent": "SynthesisAgent",
    "page_specific_actions": [
        {"target_url": "https://example.com/products/diabevita", "action": "Add trust signals", "priority": "high"},
    ],
    "site_wide_actions": [],
}

FIXTURE_STRUCTURED_PAGES = [
    {"url": "https://example.com/", "page_type": "homepage"},
    {"url": "https://example.com/product", "page_type": "product"},
]


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()

    (mem / "query_map.json").write_text(json.dumps(FIXTURE_QUERY_MAP))
    (mem / "eat_analysis.json").write_text(json.dumps(FIXTURE_EAT))
    (mem / "serp_analysis.json").write_text(json.dumps(FIXTURE_SERP))
    (mem / "funnel_analysis.json").write_text(json.dumps(FIXTURE_FUNNEL))
    (mem / "synthesis.json").write_text(json.dumps(FIXTURE_SYNTHESIS))
    (mem / "structured_pages.json").write_text(json.dumps(FIXTURE_STRUCTURED_PAGES))

    return mem


def make_config(tmp_path: Path) -> dict:
    return {
        "output": {"memory_dir": str(tmp_path / ".seo-memory"), "context_dir": str(tmp_path / ".seo-context")},
        "site": {
            "products": [
                {"slug": "diabevita", "url": "https://example.com/products/diabevita"},
            ],
        },
        "growth_stage": {"domain_age_months": 8},
    }


# ── Tests ────────────────────────────────────────────────────────────────────

class TestScorecardAggregation:
    def test_scorecard_has_required_fields(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()
        sc = result["site_scorecard"]

        assert "avg_eat_score" in sc
        assert "avg_serp_coverage_score" in sc
        assert "funnel_balance" in sc
        assert "page_count" in sc
        assert "expert_count" in sc
        assert "citation_count" in sc

    def test_eat_score_matches_input(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()
        assert result["site_scorecard"]["avg_eat_score"] == 4.5

    def test_page_count_matches(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()
        assert result["site_scorecard"]["page_count"] == 2


class TestGrowthStage:
    def test_detects_early_growth(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()
        # domain_age=8, queries=10, pages=2 → early_growth
        assert result["growth_stage"] == "early_growth"


class TestTrafficValue:
    def test_traffic_value_computed(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()
        tv = result["traffic_value_analysis"]
        assert len(tv) > 0
        assert "estimated_monthly_value" in tv[0]
        assert tv[0]["estimated_monthly_value"] >= 0


class TestOutputSchema:
    def test_output_has_required_keys(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        result = agent.run()

        assert result["agent"] == "MarketIntelligenceAgent"
        assert "growth_stage" in result
        assert "site_scorecard" in result
        assert "traffic_value_analysis" in result
        assert "competitive_positioning" in result
        assert "product_deep_dives" in result
        assert "evidence_sources" in result

    def test_output_file_created(self, memory_dir, tmp_path):
        agent = MarketIntelligenceAgent(make_config(tmp_path))
        agent.run()
        assert (memory_dir / "market_intelligence.json").exists()
