"""
Tests for utils/cross_signal_scorer.py

Covers:
  1.  test_entity_action_score_own_coverage_returns_zero
  2.  test_entity_action_score_all_signals_high
  3.  test_entity_action_score_no_signals
  4.  test_entity_action_score_custom_weights
  5.  test_section_action_score_own_has_section_returns_zero
  6.  test_section_action_score_high_signals
  7.  test_page_action_score_funnel_imbalance_boosts
  8.  test_build_scored_actions_basic
  9.  test_build_scored_actions_entity_actions_have_signals
  10. test_build_scored_actions_sorted_by_score
  11. test_build_scored_actions_orphan_link_suggestions
  12. test_normalize_demand
"""
from __future__ import annotations

import pytest

from utils.cross_signal_scorer import (
    compute_entity_action_score,
    compute_section_action_score,
    compute_page_action_score,
    build_scored_actions,
    _normalize_demand,
    DEFAULT_ENTITY_WEIGHTS,
)


# ---------------------------------------------------------------------------
# Mock Knowledge Graph
# ---------------------------------------------------------------------------

class MockKnowledgeGraph:
    def __init__(
        self,
        gap_entities=None,
        entity_demand=None,
        competitor_coverage=None,
        page_entities=None,
    ):
        self._gap_entities = gap_entities or []
        self._entity_demand = entity_demand or {}
        self._competitor_coverage = competitor_coverage or {}
        self._page_entities = page_entities or {}

    def query_gap_entities(self, competitor_types=None, own_page_types=None):
        return self._gap_entities

    def query_entity_demand(self, entity_name):
        return self._entity_demand.get(
            entity_name,
            {"entity": entity_name, "related_keywords": [], "demand_signals": {}},
        )

    def get_competitor_coverage(self, entity_name, competitor_type=None):
        return self._competitor_coverage.get(
            entity_name,
            {"entity": entity_name, "total_competitors": 0, "competitors": []},
        )

    def get_page_entities(self, page_url):
        return self._page_entities.get(
            page_url, {"url": page_url, "present": [], "missing": []}
        )


# ---------------------------------------------------------------------------
# Minimal fixtures reused across tests
# ---------------------------------------------------------------------------

MINIMAL_ANALYSIS_PREP = {
    "funnel_balance": {
        "tofu": {"count": 0, "pct": 0},
        "mofu": {"count": 0, "pct": 0},
        "bofu": {"count": 10, "pct": 100},
    },
    "pages": [
        {
            "url": "https://ecowell.in/products/diabevita",
            "page_type": "product",
            "product_slug": "diabevita",
            "entities_found": ["ashwagandha"],
            "entity_gaps": ["gymnema", "berberine"],
            "competitor_entity_pool": {"gymnema": 4, "berberine": 7},
            "coverage_score": 6,
        }
    ],
}

MINIMAL_COMPETITOR_CACHE = {
    "pages": [
        {
            "url": "https://healthline.com/nutrition/gymnema",
            "competitor_type": "editorial",
            "competitor_domain": "healthline.com",
            "product_slug": None,
        },
        {
            "url": "https://webmd.com/nutrition/berberine",
            "competitor_type": "editorial",
            "competitor_domain": "webmd.com",
            "product_slug": None,
        },
        {
            "url": "https://ranker.com/gymnema",
            "competitor_type": "seo",
            "competitor_domain": "ranker.com",
            "product_slug": None,
        },
    ]
}

MINIMAL_SITE_TOPOLOGY = {
    "pages": [
        {
            "url": "https://ecowell.in/products/diabevita",
            "pagerank": 0.04,
            "is_orphan": False,
            "incoming_content_links": 3,
        }
    ],
    "orphaned_pages": [],
}

MINIMAL_QUERY_MAP = {"clusters": []}


# ---------------------------------------------------------------------------
# 1. test_entity_action_score_own_coverage_returns_zero
# ---------------------------------------------------------------------------

def test_entity_action_score_own_coverage_returns_zero():
    score = compute_entity_action_score(
        entity="gymnema",
        editorial_presence=0.8,
        serp_presence=0.9,
        query_demand=0.7,
        competitor_frequency=8,
        own_coverage=True,
    )
    assert score == 0.0


# ---------------------------------------------------------------------------
# 2. test_entity_action_score_all_signals_high
# ---------------------------------------------------------------------------

def test_entity_action_score_all_signals_high():
    score = compute_entity_action_score(
        entity="berberine",
        editorial_presence=1.0,
        serp_presence=1.0,
        query_demand=1.0,
        competitor_frequency=10,
        own_coverage=False,
    )
    # All signals at maximum → should be 10.0
    assert score == 10.0


# ---------------------------------------------------------------------------
# 3. test_entity_action_score_no_signals
# ---------------------------------------------------------------------------

def test_entity_action_score_no_signals():
    score = compute_entity_action_score(
        entity="chromium",
        editorial_presence=0.0,
        serp_presence=0.0,
        query_demand=0.0,
        competitor_frequency=0,
        own_coverage=False,
    )
    assert score == 0.0


# ---------------------------------------------------------------------------
# 4. test_entity_action_score_custom_weights
# ---------------------------------------------------------------------------

def test_entity_action_score_custom_weights():
    custom_weights = {
        "editorial_presence": 1.0,
        "serp_presence": 0.0,
        "query_demand": 0.0,
        "competitor_frequency": 0.0,
    }
    score = compute_entity_action_score(
        entity="ashwagandha",
        editorial_presence=0.5,
        serp_presence=1.0,
        query_demand=1.0,
        competitor_frequency=10,
        own_coverage=False,
        weights=custom_weights,
    )
    # raw = 0.5 * 1.0 = 0.5 → 5.0
    assert score == 5.0


# ---------------------------------------------------------------------------
# 5. test_section_action_score_own_has_section_returns_zero
# ---------------------------------------------------------------------------

def test_section_action_score_own_has_section_returns_zero():
    score = compute_section_action_score(
        section_topic="blood sugar benefits",
        editorial_has_section=0.9,
        serp_ranker_has_section=0.8,
        related_query_demand=0.7,
        own_has_section=True,
    )
    assert score == 0.0


# ---------------------------------------------------------------------------
# 6. test_section_action_score_high_signals
# ---------------------------------------------------------------------------

def test_section_action_score_high_signals():
    score = compute_section_action_score(
        section_topic="mechanism of action",
        editorial_has_section=1.0,
        serp_ranker_has_section=1.0,
        related_query_demand=1.0,
        own_has_section=False,
    )
    assert score == 10.0


def test_section_action_score_partial_signals():
    score = compute_section_action_score(
        section_topic="dosage",
        editorial_has_section=0.5,
        serp_ranker_has_section=0.5,
        related_query_demand=0.5,
        own_has_section=False,
    )
    # raw = 0.5*0.35 + 0.5*0.30 + 0.5*0.35 = 0.5 → 5.0
    assert score == 5.0


# ---------------------------------------------------------------------------
# 7. test_page_action_score_funnel_imbalance_boosts
# ---------------------------------------------------------------------------

def test_page_action_score_funnel_imbalance_boosts():
    """A stage at 0% should get maximum funnel_bonus (1.0)."""
    score_imbalanced = compute_page_action_score(
        page_type="blog",
        editorial_coverage=0.5,
        serp_gap_value=0.5,
        funnel_stage="tofu",
        current_funnel_balance={"tofu": 0, "mofu": 20, "bofu": 80},
    )
    score_balanced = compute_page_action_score(
        page_type="blog",
        editorial_coverage=0.5,
        serp_gap_value=0.5,
        funnel_stage="tofu",
        current_funnel_balance={"tofu": 50, "mofu": 25, "bofu": 25},
    )
    # Imbalanced (0% tofu) should score higher than balanced (50% tofu)
    assert score_imbalanced > score_balanced


def test_page_action_score_balanced_funnel_no_bonus():
    """A stage already at 50% should get zero funnel bonus."""
    score = compute_page_action_score(
        page_type="blog",
        editorial_coverage=0.5,
        serp_gap_value=0.5,
        funnel_stage="tofu",
        current_funnel_balance={"tofu": 50},
    )
    # funnel_bonus = max(0, (50-50)/50) = 0
    # raw = 0.5*0.30 + 0.5*0.35 + 0*0.35 = 0.15 + 0.175 = 0.325 → 3.25
    assert score == pytest.approx(3.2, abs=0.2)


# ---------------------------------------------------------------------------
# 8. test_build_scored_actions_basic — output schema validation
# ---------------------------------------------------------------------------

def test_build_scored_actions_basic():
    kg = MockKnowledgeGraph(
        gap_entities=[
            {
                "entity": "gymnema",
                "competitor_count": 2,
                "competitor_types": ["editorial"],
                "own_pages_missing": ["https://ecowell.in/products/diabevita"],
            }
        ],
        entity_demand={
            "gymnema": {
                "entity": "gymnema",
                "related_keywords": ["gymnema sylvestre", "gymnema benefits"],
                "demand_signals": {"high": 2, "medium": 1, "low": 0},
            }
        },
        competitor_coverage={
            "gymnema": {"entity": "gymnema", "total_competitors": 1, "competitors": [{"url": "r.com", "domain": "r.com", "type": "seo"}]}
        },
    )

    results = build_scored_actions(
        knowledge_graph=kg,
        analysis_prep=MINIMAL_ANALYSIS_PREP,
        query_map=MINIMAL_QUERY_MAP,
        competitor_cache=MINIMAL_COMPETITOR_CACHE,
        site_topology=MINIMAL_SITE_TOPOLOGY,
    )

    assert isinstance(results, list)
    assert len(results) >= 1

    required_keys = {"action", "target_url", "action_type", "score", "signals", "content_type", "effort_hours", "quadrant", "evidence"}
    for action in results:
        assert required_keys.issubset(action.keys()), f"Missing keys in action: {action.keys()}"
        assert isinstance(action["score"], float)
        assert 0.0 <= action["score"] <= 10.0
        assert isinstance(action["evidence"], list)


# ---------------------------------------------------------------------------
# 9. test_build_scored_actions_entity_actions_have_signals
# ---------------------------------------------------------------------------

def test_build_scored_actions_entity_actions_have_signals():
    kg = MockKnowledgeGraph(
        gap_entities=[
            {
                "entity": "berberine",
                "competitor_count": 2,
                "competitor_types": ["editorial"],
                "own_pages_missing": ["https://ecowell.in/products/diabevita"],
            }
        ],
        entity_demand={
            "berberine": {
                "entity": "berberine",
                "related_keywords": ["berberine blood sugar"],
                "demand_signals": {"high": 3, "medium": 2, "low": 1},
            }
        },
    )

    results = build_scored_actions(
        knowledge_graph=kg,
        analysis_prep=MINIMAL_ANALYSIS_PREP,
        query_map=MINIMAL_QUERY_MAP,
        competitor_cache=MINIMAL_COMPETITOR_CACHE,
        site_topology=MINIMAL_SITE_TOPOLOGY,
    )

    entity_actions = [a for a in results if a["action_type"] == "entity_add"]
    assert len(entity_actions) >= 1

    ea = entity_actions[0]
    signals = ea["signals"]
    # Must have all four signal keys
    assert "editorial_presence" in signals
    assert "serp_presence" in signals
    assert "query_demand" in signals
    assert "competitor_frequency" in signals

    # Each signal must have value and detail
    for sig_name, sig_data in signals.items():
        assert "value" in sig_data, f"Signal '{sig_name}' missing 'value'"
        assert "detail" in sig_data, f"Signal '{sig_name}' missing 'detail'"
        assert isinstance(sig_data["detail"], str)


# ---------------------------------------------------------------------------
# 10. test_build_scored_actions_sorted_by_score
# ---------------------------------------------------------------------------

def test_build_scored_actions_sorted_by_score():
    kg = MockKnowledgeGraph(
        gap_entities=[
            {
                "entity": "gymnema",
                "competitor_count": 1,
                "competitor_types": ["editorial"],
                "own_pages_missing": ["https://ecowell.in/products/diabevita"],
            },
            {
                "entity": "berberine",
                "competitor_count": 2,
                "competitor_types": ["editorial"],
                "own_pages_missing": ["https://ecowell.in/products/diabevita"],
            },
        ],
        entity_demand={
            "berberine": {
                "entity": "berberine",
                "related_keywords": ["berberine benefits"],
                "demand_signals": {"high": 5, "medium": 3, "low": 0},
            }
        },
        competitor_coverage={
            "berberine": {"entity": "berberine", "total_competitors": 1, "competitors": [{"url": "x.com", "domain": "x.com", "type": "seo"}]},
        },
    )

    results = build_scored_actions(
        knowledge_graph=kg,
        analysis_prep=MINIMAL_ANALYSIS_PREP,
        query_map=MINIMAL_QUERY_MAP,
        competitor_cache=MINIMAL_COMPETITOR_CACHE,
        site_topology=MINIMAL_SITE_TOPOLOGY,
    )

    scores = [a["score"] for a in results]
    assert scores == sorted(scores, reverse=True), "Actions must be sorted by score descending"


# ---------------------------------------------------------------------------
# 11. test_build_scored_actions_orphan_link_suggestions
# ---------------------------------------------------------------------------

def test_build_scored_actions_orphan_link_suggestions():
    orphan_url = "https://ecowell.in/blogs/berberine-guide"
    kg = MockKnowledgeGraph(
        gap_entities=[],
        page_entities={
            orphan_url: {
                "url": orphan_url,
                "entities_present": ["berberine"],
                "entities_missing": [],
            }
        },
    )

    analysis_prep_with_berberine = {
        "funnel_balance": {
            "tofu": {"count": 5, "pct": 25},
            "mofu": {"count": 4, "pct": 20},
            "bofu": {"count": 11, "pct": 55},
        },
        "pages": [
            {
                "url": "https://ecowell.in/products/diabevita",
                "page_type": "product",
                "entities_found": ["berberine", "ashwagandha"],
                "entity_gaps": [],
                "competitor_entity_pool": {},
                "coverage_score": 7,
            },
            {
                "url": orphan_url,
                "page_type": "blog",
                "entities_found": ["berberine"],
                "entity_gaps": [],
                "competitor_entity_pool": {},
                "coverage_score": 5,
            },
        ],
    }

    topology_with_orphan = {
        "pages": [
            {
                "url": "https://ecowell.in/products/diabevita",
                "pagerank": 0.05,
                "is_orphan": False,
                "incoming_content_links": 5,
            },
            {
                "url": orphan_url,
                "pagerank": 0.01,
                "is_orphan": True,
                "incoming_content_links": 0,
            },
        ],
        "orphaned_pages": [orphan_url],
    }

    results = build_scored_actions(
        knowledge_graph=kg,
        analysis_prep=analysis_prep_with_berberine,
        query_map=MINIMAL_QUERY_MAP,
        competitor_cache={"pages": []},
        site_topology=topology_with_orphan,
    )

    link_actions = [a for a in results if a["action_type"] == "internal_link_add"]
    assert len(link_actions) >= 1, "Should suggest at least one internal link for orphan page"

    link_action = link_actions[0]
    assert link_action["target_url"] == orphan_url
    assert "evidence" in link_action
    assert any("orphan" in e.lower() for e in link_action["evidence"])


# ---------------------------------------------------------------------------
# 12. test_normalize_demand
# ---------------------------------------------------------------------------

def test_normalize_demand_all_high():
    result = _normalize_demand({"high": 10, "medium": 0, "low": 0})
    assert result == 1.0


def test_normalize_demand_all_low():
    result = _normalize_demand({"high": 0, "medium": 0, "low": 10})
    assert result == pytest.approx(0.2, abs=0.01)


def test_normalize_demand_empty():
    result = _normalize_demand({})
    assert result == 0.0


def test_normalize_demand_zero_total():
    result = _normalize_demand({"high": 0, "medium": 0, "low": 0})
    assert result == 0.0


def test_normalize_demand_mixed():
    # h=1, m=1, l=1 → (1.0 + 0.5 + 0.2) / 3 = 1.7/3 ≈ 0.567
    result = _normalize_demand({"high": 1, "medium": 1, "low": 1})
    assert result == pytest.approx(1.7 / 3, abs=0.01)


def test_normalize_demand_caps_at_one():
    # Should never exceed 1.0 even with extreme values
    result = _normalize_demand({"high": 1000, "medium": 0, "low": 0})
    assert result <= 1.0
