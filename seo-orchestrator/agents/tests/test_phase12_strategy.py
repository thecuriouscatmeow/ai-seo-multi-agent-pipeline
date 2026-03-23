"""
Test Phase 12 — Strategy Engine
================================
Verifies impact/effort scoring, quadrant classification,
strategic options generation, and output schema.

Run:
    python -m pytest agents/tests/test_phase12_strategy.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.strategy_engine import StrategyEngine


# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_MARKET_INTEL = {
    "agent": "MarketIntelligenceAgent",
    "growth_stage": "early_growth",
    "site_scorecard": {"avg_eat_score": 4.5, "page_count": 7},
    "traffic_value_analysis": [
        {"cluster_id": "cluster_0", "cluster_name": "blood sugar", "estimated_monthly_value": 120.0},
    ],
    "competitive_positioning": [],
    "product_deep_dives": [],
}

FIXTURE_SYNTHESIS = {
    "agent": "SynthesisAgent",
    "summary": {"total_actions_identified": 5, "pages_requiring_updates": 2},
    "page_specific_actions": [
        {
            "target_url": "https://example.com/product",
            "action": "Add schema markup for Product structured data",
            "reason": "Missing structured data",
            "evidence": ["EEATAgent found missing schema"],
            "priority": "high",
        },
        {
            "target_url": "https://example.com/product",
            "action": "Add a section covering chromium benefits",
            "reason": "Entity gap",
            "evidence": ["EntityAgent found missing entity"],
            "priority": "medium",
        },
        {
            "target_url": "https://example.com/product",
            "action": "Rewrite product description with benefit framing",
            "reason": "Weak psychology score",
            "evidence": ["PsychologyAgent: low benefit ratio"],
            "priority": "medium",
        },
    ],
    "site_wide_actions": [
        {
            "target_type": "new_page_or_section",
            "action": "Create content addressing fenugreek",
            "reason": "Competitor gap",
            "evidence": ["OpportunityDetector: fenugreek is high-frequency competitor term"],
            "priority": "high",
        },
        {
            "target_type": "new_page_cluster",
            "action": "Develop Product Comparison Guides (X vs Y)",
            "reason": "Structural gap",
            "evidence": ["OpportunityDetector: competitors use vs pages"],
            "priority": "high",
        },
    ],
}

FIXTURE_QUERY_MAP = {
    "agent": "QueryIntelligenceAgent",
    "total_seeds": 10,
    "total_queries": 10,
    "clusters": [],
}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()

    (mem / "market_intelligence.json").write_text(json.dumps(FIXTURE_MARKET_INTEL))
    (mem / "synthesis.json").write_text(json.dumps(FIXTURE_SYNTHESIS))
    (mem / "query_map.json").write_text(json.dumps(FIXTURE_QUERY_MAP))

    return mem


def make_config(tmp_path: Path) -> dict:
    return {
        "output": {"memory_dir": str(tmp_path / ".seo-memory"), "context_dir": str(tmp_path / ".seo-context")},
        "site": {"products": []},
    }


# ── Tests ────────────────────────────────────────────────────────────────────

class TestImpactEffortScoring:
    def test_all_actions_get_scores(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()
        matrix = result["impact_effort_matrix"]

        assert len(matrix) == 5  # 3 page-specific + 2 site-wide
        for action in matrix:
            assert "impact_score" in action
            assert "effort_score" in action
            assert 0 <= action["impact_score"] <= 10
            assert 1 <= action["effort_score"] <= 5


class TestQuadrantClassification:
    def test_all_actions_classified(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()
        matrix = result["impact_effort_matrix"]

        valid_quadrants = {"quick_win", "strategic_bet", "fill_in", "deprioritize"}
        for action in matrix:
            assert action["quadrant"] in valid_quadrants


class TestStrategicOptions:
    def test_at_least_two_options(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()

        assert len(result["strategic_options"]) >= 2

    def test_recommended_is_valid(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()

        option_ids = {o["option_id"] for o in result["strategic_options"]}
        assert result["recommended_option"] in option_ids

    def test_early_growth_recommends_quick_wins(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()
        # Fixture has growth_stage=early_growth → should recommend quick_wins_first
        assert result["recommended_option"] == "quick_wins_first"


class TestOutputSchema:
    def test_output_has_required_keys(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        result = agent.run()

        assert result["agent"] == "StrategyEngine"
        assert "impact_effort_matrix" in result
        assert "strategic_options" in result
        assert "recommended_option" in result
        assert "growth_stage" in result
        assert "evidence_sources" in result

    def test_output_file_created(self, memory_dir, tmp_path):
        agent = StrategyEngine(make_config(tmp_path))
        agent.run()
        assert (memory_dir / "strategy.json").exists()
