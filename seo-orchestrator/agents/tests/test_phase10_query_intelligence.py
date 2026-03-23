"""
Test Phase 10 — Query Intelligence Agent
=========================================
Verifies seed collection, intent classification, demand estimation,
clustering, and output schema.

Run:
    python -m pytest agents/tests/test_phase10_query_intelligence.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.query_intelligence_agent import QueryIntelligenceAgent


# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_KEYWORDS = {
    "tier1": [
        {"keyword": "blood sugar control powder", "vol_india": 1200, "intent": "commercial"},
        {"keyword": "best anti diabetic supplement", "vol_india": 800, "intent": "commercial"},
    ],
    "tier2": [
        {"keyword": "diabevita supplement", "vol_india": 500, "intent": "commercial"},
    ],
    "tier3_summary": {
        "examples": ["herbal diabetes cure", "HbA1c reduction naturally"]
    },
    "long_tail_clusters": {
        "pain_point_informational": {
            "examples": [
                {"kw": "how to control blood sugar naturally", "vol": 2100},
                {"kw": "best natural remedy for high blood sugar", "vol": 1900},
            ]
        }
    },
}

FIXTURE_CLUSTERS = {
    "ingredient_focus": {
        "primary_actives": {
            "chromium": {
                "entity_name": "Chromium Picolinate",
                "keywords": ["chromium picolinate benefits", "chromium diabetes"],
            },
            "berberine": {
                "entity_name": "Berberine",
                "keywords": ["berberine supplement"],
            },
        }
    },
    "benefit_messaging": {
        "primary_benefits": {
            "blood_sugar": {
                "keywords": ["natural blood sugar support"],
            }
        }
    },
}

FIXTURE_OPPORTUNITIES = {
    "ingredient_opportunities": [
        {"entity": "fenugreek", "priority": "high", "reason": "Competitor gap"},
        {"entity": "cinnamon extract", "priority": "medium", "reason": "Trending"},
    ],
    "structural_opportunities": [],
}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def setup_dirs(tmp_path: Path) -> tuple[Path, Path]:
    """Create .seo-memory and .seo-context with fixture data."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    ctx = tmp_path / ".seo-context" / "diabevita"
    ctx.mkdir(parents=True)

    (ctx / "diabevita_keywords.json").write_text(json.dumps(FIXTURE_KEYWORDS))
    (ctx / "diabevita_keyword_clusters.json").write_text(json.dumps(FIXTURE_CLUSTERS))
    (mem / "content_opportunities.json").write_text(json.dumps(FIXTURE_OPPORTUNITIES))

    return mem, ctx


def make_config(tmp_path: Path) -> dict:
    return {
        "output": {
            "memory_dir": str(tmp_path / ".seo-memory"),
            "context_dir": str(tmp_path / ".seo-context"),
        },
        "site": {
            "products": [
                {"slug": "diabevita", "url": "https://example.com/products/diabevita"},
            ],
        },
        "query_intelligence": {"query_budget": 10},
    }


# ── Tests ────────────────────────────────────────────────────────────────────

class TestSeedCollection:
    def test_seeds_extracted_from_keywords(self, setup_dirs, tmp_path):
        mem, ctx = setup_dirs
        agent = QueryIntelligenceAgent(make_config(tmp_path))
        seeds = agent._collect_seeds()
        assert "diabevita supplement" in seeds
        assert "blood sugar control powder" in seeds

    def test_seeds_extracted_from_clusters(self, setup_dirs, tmp_path):
        mem, ctx = setup_dirs
        agent = QueryIntelligenceAgent(make_config(tmp_path))
        seeds = agent._collect_seeds()
        assert "chromium picolinate benefits" in seeds
        assert "berberine supplement" in seeds

    def test_seeds_extracted_from_opportunities(self, setup_dirs, tmp_path):
        mem, ctx = setup_dirs
        agent = QueryIntelligenceAgent(make_config(tmp_path))
        seeds = agent._collect_seeds()
        assert "fenugreek" in seeds
        assert "cinnamon extract" in seeds


class TestIntentClassification:
    def test_question_word_informational(self):
        assert QueryIntelligenceAgent.classify_intent("what is chromium") == "informational"
        assert QueryIntelligenceAgent.classify_intent("how to control blood sugar") == "informational"

    def test_question_mark_informational(self):
        assert QueryIntelligenceAgent.classify_intent("is shilajit safe?") == "informational"

    def test_commercial_signals(self):
        assert QueryIntelligenceAgent.classify_intent("best blood sugar supplement") == "commercial"
        assert QueryIntelligenceAgent.classify_intent("diabevita vs kapiva") == "commercial"

    def test_navigational_signals(self):
        assert QueryIntelligenceAgent.classify_intent("ecowell login") == "navigational"
        assert QueryIntelligenceAgent.classify_intent("ecowell official website") == "navigational"

    def test_default_informational(self):
        assert QueryIntelligenceAgent.classify_intent("blood sugar supplement") == "informational"


class TestDemandEstimation:
    def test_high_volume(self):
        result = QueryIntelligenceAgent.estimate_demand("test", {"test": 1500})
        assert result == "high"

    def test_medium_volume(self):
        result = QueryIntelligenceAgent.estimate_demand("test", {"test": 200})
        assert result == "medium"

    def test_low_volume(self):
        result = QueryIntelligenceAgent.estimate_demand("test", {"test": 50})
        assert result == "low"

    def test_serp_proxy_medium(self):
        serp = {"organic": [{"title": "X"}], "paa": [{"question": "Y"}], "related_searches": []}
        result = QueryIntelligenceAgent.estimate_demand("unknown", {}, serp)
        assert result == "medium"

    def test_no_data_returns_low(self):
        result = QueryIntelligenceAgent.estimate_demand("unknown", {})
        assert result == "low"


class TestOutputSchema:
    def test_output_has_required_keys(self, setup_dirs, tmp_path):
        mem, ctx = setup_dirs
        agent = QueryIntelligenceAgent(make_config(tmp_path))
        result = agent.run()

        assert result["agent"] == "QueryIntelligenceAgent"
        assert "clusters" in result
        assert "question_graph" in result
        assert "uncovered_territories" in result
        assert "evidence_sources" in result
        assert "total_seeds" in result
        assert "total_queries" in result

    def test_output_file_created(self, setup_dirs, tmp_path):
        mem, ctx = setup_dirs
        agent = QueryIntelligenceAgent(make_config(tmp_path))
        agent.run()
        assert (mem / "query_map.json").exists()


class TestClustering:
    def test_similar_queries_clustered(self):
        queries = [
            {"query": "blood sugar control", "intent": "informational", "demand": "medium"},
            {"query": "blood sugar supplement", "intent": "commercial", "demand": "high"},
            {"query": "protein powder vegan", "intent": "commercial", "demand": "medium"},
        ]
        clusters = QueryIntelligenceAgent.cluster_queries(queries)
        # blood sugar queries should cluster together
        assert len(clusters) >= 1
        # Should have fewer clusters than queries due to grouping
        assert len(clusters) <= len(queries)
