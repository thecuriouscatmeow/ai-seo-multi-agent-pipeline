"""
Test Scoring Utilities
======================
Tests for utils/scoring.py — pure functions for traffic value, impact/effort,
growth stage, and quadrant classification.

Run:
    python -m pytest tests/test_scoring.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.scoring import (
    get_intent_weight,
    estimate_ctr_by_position,
    compute_traffic_value,
    compute_impact_score,
    compute_effort_score,
    classify_quadrant,
    compute_entity_dominance,
    detect_growth_stage,
    compute_cluster_opportunity_score,
)


# ── Intent Weight ────────────────────────────────────────────────────────────

class TestGetIntentWeight:
    def test_known_intents(self):
        assert get_intent_weight("informational") == 0.2
        assert get_intent_weight("commercial") == 0.9
        assert get_intent_weight("comparison") == 0.6
        assert get_intent_weight("navigational") == 0.1

    def test_case_insensitive(self):
        assert get_intent_weight("COMMERCIAL") == 0.9
        assert get_intent_weight("Informational") == 0.2

    def test_unknown_intent_returns_default(self):
        assert get_intent_weight("transactional") == 0.2

    def test_custom_weights(self):
        custom = {"informational": 0.5, "commercial": 1.0}
        assert get_intent_weight("informational", custom) == 0.5
        assert get_intent_weight("commercial", custom) == 1.0


# ── CTR Curve ────────────────────────────────────────────────────────────────

class TestEstimateCtrByPosition:
    def test_all_positions(self):
        assert estimate_ctr_by_position(1) == 0.317
        assert estimate_ctr_by_position(5) == 0.095
        assert estimate_ctr_by_position(10) == 0.025

    def test_none_position(self):
        assert estimate_ctr_by_position(None) == 0.01

    def test_position_beyond_10(self):
        assert estimate_ctr_by_position(11) == 0.01
        assert estimate_ctr_by_position(50) == 0.01

    def test_position_below_1(self):
        assert estimate_ctr_by_position(0) == 0.317
        assert estimate_ctr_by_position(-1) == 0.317

    def test_custom_curve(self):
        custom = {1: 0.5, None: 0.001}
        assert estimate_ctr_by_position(1, custom) == 0.5
        assert estimate_ctr_by_position(None, custom) == 0.001


# ── Traffic Value ────────────────────────────────────────────────────────────

class TestComputeTrafficValue:
    def test_basic_computation(self):
        result = compute_traffic_value(volume=1000, ctr=0.317, cpc=2.0, intent_weight=0.9)
        assert result == pytest.approx(570.6, rel=0.01)

    def test_zero_volume(self):
        assert compute_traffic_value(0, 0.317, 2.0, 0.9) == 0.0

    def test_zero_cpc(self):
        assert compute_traffic_value(1000, 0.317, 0.0, 0.9) == 0.0


# ── Impact Score ─────────────────────────────────────────────────────────────

class TestComputeImpactScore:
    def test_max_inputs(self):
        score = compute_impact_score(1.0, 1.0, 1.0, 0.0)
        assert score == 10.0

    def test_min_inputs(self):
        score = compute_impact_score(0.0, 0.0, 0.0, 1.0)
        assert score == 0.0

    def test_mid_range(self):
        score = compute_impact_score(0.5, 0.5, 0.5, 0.5)
        assert 0 <= score <= 10

    def test_clamped_to_range(self):
        score = compute_impact_score(2.0, 2.0, 2.0, -1.0)
        assert score <= 10


# ── Effort Score ─────────────────────────────────────────────────────────────

class TestComputeEffortScore:
    def test_known_content_types(self):
        assert compute_effort_score("new_blog_post") == 3
        assert compute_effort_score("page_section_add") == 1
        assert compute_effort_score("landing_page") == 4

    def test_dev_required_adds_one(self):
        assert compute_effort_score("page_section_add", dev_required=True) == 2

    def test_dependencies_add_effort(self):
        assert compute_effort_score("page_section_add", dependencies=2) == 3

    def test_clamped_to_5(self):
        assert compute_effort_score("landing_page", dev_required=True, dependencies=5) == 5

    def test_unknown_type_defaults_to_2(self):
        assert compute_effort_score("unknown_type") == 2


# ── Quadrant Classification ─────────────────────────────────────────────────

class TestClassifyQuadrant:
    def test_quick_win(self):
        assert classify_quadrant(impact=8.0, effort=1) == "quick_win"
        assert classify_quadrant(impact=7.0, effort=2) == "quick_win"

    def test_strategic_bet(self):
        assert classify_quadrant(impact=9.0, effort=4) == "strategic_bet"
        assert classify_quadrant(impact=7.0, effort=3) == "strategic_bet"

    def test_fill_in(self):
        assert classify_quadrant(impact=5.0, effort=1) == "fill_in"
        assert classify_quadrant(impact=6.9, effort=2) == "fill_in"

    def test_deprioritize(self):
        assert classify_quadrant(impact=3.0, effort=4) == "deprioritize"
        assert classify_quadrant(impact=6.0, effort=3) == "deprioritize"


# ── Entity Dominance ─────────────────────────────────────────────────────────

class TestComputeEntityDominance:
    def test_equal_split(self):
        assert compute_entity_dominance(10, 10) == 0.5

    def test_full_dominance(self):
        assert compute_entity_dominance(10, 0) == 1.0

    def test_no_dominance(self):
        assert compute_entity_dominance(0, 10) == 0.0

    def test_both_zero(self):
        assert compute_entity_dominance(0, 0) == 0.0


# ── Growth Stage ─────────────────────────────────────────────────────────────

class TestDetectGrowthStage:
    def test_launch(self):
        assert detect_growth_stage(3, 10, 100, 5) == "launch"

    def test_early_growth_young_site(self):
        assert detect_growth_stage(8, 50, 500, 20) == "early_growth"

    def test_early_growth_few_keywords(self):
        assert detect_growth_stage(18, 80, 1000, 60) == "early_growth"

    def test_growth(self):
        assert detect_growth_stage(24, 200, 5000, 100) == "growth"

    def test_mature(self):
        # age >= 12, keywords >= 100, but content <= 50
        assert detect_growth_stage(24, 150, 5000, 30) == "mature"

    def test_boundary_launch(self):
        # age=5, kw=19 → launch
        assert detect_growth_stage(5, 19, 0, 0) == "launch"
        # age=6 → no longer launch
        assert detect_growth_stage(6, 19, 0, 0) == "early_growth"

    def test_boundary_early_growth(self):
        # age=11, kw=99 → early_growth (both conditions met)
        assert detect_growth_stage(11, 99, 0, 0) == "early_growth"
        # age=12, kw=100 → mature (not growth because content=0)
        assert detect_growth_stage(12, 100, 0, 0) == "mature"


# ── Cluster Opportunity Score ────────────────────────────────────────────────

class TestComputeClusterOpportunityScore:
    def test_high_opportunity(self):
        cluster = {"avg_demand": 0.9, "avg_intent_weight": 0.8, "gap_ratio": 1.0, "query_count": 20}
        score = compute_cluster_opportunity_score(cluster)
        assert score > 7

    def test_low_opportunity(self):
        cluster = {"avg_demand": 0.1, "avg_intent_weight": 0.1, "gap_ratio": 0.1, "query_count": 1}
        score = compute_cluster_opportunity_score(cluster)
        assert score < 3

    def test_empty_cluster(self):
        score = compute_cluster_opportunity_score({})
        assert score == 0.0

    def test_score_in_range(self):
        cluster = {"avg_demand": 0.5, "avg_intent_weight": 0.5, "gap_ratio": 0.5, "query_count": 5}
        score = compute_cluster_opportunity_score(cluster)
        assert 0 <= score <= 10
