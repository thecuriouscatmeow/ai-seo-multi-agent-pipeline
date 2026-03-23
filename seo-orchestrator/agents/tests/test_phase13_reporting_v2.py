"""
Test Phase 13 — Executive Report Compiler
==========================================
Verifies that all 3 executive reports are created with expected content.

Run:
    python -m pytest agents/tests/test_phase13_reporting_v2.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from reporting.compiler_v2 import ExecutiveReportCompiler


# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_MARKET_INTEL = {
    "agent": "MarketIntelligenceAgent",
    "growth_stage": "early_growth",
    "site_scorecard": {
        "avg_eat_score": 4.5,
        "avg_serp_coverage_score": 6.0,
        "funnel_balance": {
            "tofu": {"count": 1, "pct": 14.3},
            "mofu": {"count": 0, "pct": 0},
            "bofu": {"count": 6, "pct": 85.7},
        },
        "page_count": 7,
        "expert_count": 0,
        "citation_count": 3,
    },
    "traffic_value_analysis": [
        {"cluster_id": "c0", "cluster_name": "blood sugar", "query_count": 5, "primary_intent": "commercial", "estimated_monthly_value": 150.0},
    ],
    "competitive_positioning": [
        {"product_slug": "diabevita", "entity_dominance": 0.35, "competitor_count": 3},
    ],
    "product_deep_dives": [
        {"product_slug": "diabevita", "action_count": 3, "top_actions": ["Add trust signals", "Add schema"]},
    ],
}

FIXTURE_QUERY_MAP = {
    "total_seeds": 15,
    "total_queries": 20,
    "clusters": [
        {"cluster_id": "c0", "cluster_name": "blood sugar", "query_count": 5, "primary_intent": "commercial"},
    ],
    "question_graph": [
        {"parent": "blood sugar", "children": ["how to control blood sugar", "what is normal blood sugar"]},
    ],
    "uncovered_territories": ["fenugreek dosage", "berberine side effects"],
}

FIXTURE_STRATEGY = {
    "agent": "StrategyEngine",
    "growth_stage": "early_growth",
    "impact_effort_matrix": [
        {"action": "Add schema", "quadrant": "quick_win", "impact_score": 8.0, "effort_score": 1},
        {"action": "Create blog post", "quadrant": "strategic_bet", "impact_score": 7.5, "effort_score": 3},
    ],
    "strategic_options": [
        {
            "option_id": "quick_wins_first",
            "name": "Quick Wins First",
            "description": "Focus on quick wins",
            "action_count": 5,
            "timeline": "30-60 days",
            "estimated_traffic_value": 200,
        },
        {
            "option_id": "strategic_growth",
            "name": "Strategic Growth",
            "description": "Invest in strategic bets",
            "action_count": 8,
            "timeline": "60-120 days",
            "estimated_traffic_value": 500,
        },
    ],
    "recommended_option": "quick_wins_first",
}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()

    (mem / "market_intelligence.json").write_text(json.dumps(FIXTURE_MARKET_INTEL))
    (mem / "query_map.json").write_text(json.dumps(FIXTURE_QUERY_MAP))
    (mem / "strategy.json").write_text(json.dumps(FIXTURE_STRATEGY))
    (mem / "structured_pages.json").write_text(json.dumps([
        {"url": "https://example.com/", "page_type": "homepage"},
    ]))

    return mem


def make_config(tmp_path: Path) -> dict:
    exec_dir = tmp_path / "reports" / "executive"
    return {
        "output": {
            "memory_dir": str(tmp_path / ".seo-memory"),
            "context_dir": str(tmp_path / ".seo-context"),
            "executive_reports_dir": str(exec_dir),
        },
        "site": {"products": []},
    }


# ── Tests ────────────────────────────────────────────────────────────────────

class TestReportGeneration:
    def test_all_three_reports_created(self, memory_dir, tmp_path):
        config = make_config(tmp_path)
        agent = ExecutiveReportCompiler(config)
        result = agent.run()

        reports = result["reports"]
        for key in ("state_report", "opportunity_report", "strategy_report"):
            assert key in reports
            assert Path(reports[key]).exists(), f"{key} not created at {reports[key]}"


class TestStateReport:
    def test_contains_scorecard(self, memory_dir, tmp_path):
        config = make_config(tmp_path)
        agent = ExecutiveReportCompiler(config)
        result = agent.run()

        content = Path(result["reports"]["state_report"]).read_text()
        assert "Scorecard" in content
        assert "4.5" in content  # avg_eat_score


class TestOpportunityReport:
    def test_contains_cluster_data(self, memory_dir, tmp_path):
        config = make_config(tmp_path)
        agent = ExecutiveReportCompiler(config)
        result = agent.run()

        content = Path(result["reports"]["opportunity_report"]).read_text()
        assert "blood sugar" in content
        assert "Cluster" in content or "cluster" in content


class TestStrategyReport:
    def test_contains_recommended_strategy(self, memory_dir, tmp_path):
        config = make_config(tmp_path)
        agent = ExecutiveReportCompiler(config)
        result = agent.run()

        content = Path(result["reports"]["strategy_report"]).read_text()
        assert "quick_wins_first" in content
        assert "Recommended" in content
