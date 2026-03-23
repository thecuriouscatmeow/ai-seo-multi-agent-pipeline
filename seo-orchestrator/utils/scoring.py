"""
Scoring Utilities — Strategy Intelligence
==========================================
Pure functions for computing traffic value, impact/effort scores,
growth stage detection, and quadrant classification.

Design: No I/O, no logging, no side effects. Same pattern as utils/extractors.py.
"""

from __future__ import annotations


# ── Default Constants ────────────────────────────────────────────────────────

DEFAULT_INTENT_WEIGHTS: dict[str, float] = {
    "informational": 0.2,
    "comparison": 0.6,
    "commercial": 0.9,
    "navigational": 0.1,
}

DEFAULT_CTR_CURVE: dict[int | None, float] = {
    1: 0.317,
    2: 0.241,
    3: 0.187,
    4: 0.131,
    5: 0.095,
    6: 0.062,
    7: 0.044,
    8: 0.033,
    9: 0.028,
    10: 0.025,
    None: 0.01,
}

DEFAULT_IMPACT_WEIGHTS: dict[str, float] = {
    "search_demand": 0.4,
    "commercial_intent": 0.3,
    "gap_size": 0.2,
    "competition": 0.1,
}

DEFAULT_EFFORT_SCALE: dict[str, int] = {
    "new_blog_post": 3,
    "page_section_add": 1,
    "page_rewrite": 2,
    "schema_change": 1,
    "landing_page": 4,
}

DEFAULT_EFFORT_HOURS: dict[str, int] = {
    "new_blog_post": 8,
    "page_section_add": 3,
    "schema_change": 2,
    "page_rewrite": 6,
    "landing_page": 10,
}


# ── Intent & CTR ─────────────────────────────────────────────────────────────

def get_intent_weight(intent: str, weights: dict[str, float] | None = None) -> float:
    """Return weight for a search intent category."""
    w = weights or DEFAULT_INTENT_WEIGHTS
    return w.get(intent.lower(), 0.2)


def estimate_ctr_by_position(position: int | None, curve: dict | None = None) -> float:
    """Estimate CTR based on SERP position. None means not ranking."""
    c = curve or DEFAULT_CTR_CURVE
    if position is None:
        return c.get(None, 0.01)
    # Clamp to 1-10 range; beyond 10 use the None/default value
    if position < 1:
        return c.get(1, 0.317)
    if position > 10:
        return c.get(None, 0.01)
    return c.get(position, 0.01)


# ── Traffic Value ────────────────────────────────────────────────────────────

def compute_traffic_value(
    volume: float,
    ctr: float,
    cpc: float,
    intent_weight: float,
) -> float:
    """
    Estimate monthly traffic value for a keyword.

    Formula: volume * ctr * cpc * intent_weight
    """
    return round(volume * ctr * cpc * intent_weight, 2)


# ── Impact & Effort ──────────────────────────────────────────────────────────

def compute_impact_score(
    demand: float,
    intent_weight: float,
    gap: float,
    competition: float,
    weights: dict[str, float] | None = None,
) -> float:
    """
    Compute 0–10 impact score from normalised components.

    All inputs should be 0–1 normalised values.
    Returns a float 0–10.
    """
    w = weights or DEFAULT_IMPACT_WEIGHTS
    raw = (
        demand * w.get("search_demand", 0.4)
        + intent_weight * w.get("commercial_intent", 0.3)
        + gap * w.get("gap_size", 0.2)
        + (1 - competition) * w.get("competition", 0.1)
    )
    return round(min(max(raw * 10, 0), 10), 2)


def compute_effort_score(
    content_type: str,
    dev_required: bool = False,
    dependencies: int = 0,
    scale: dict[str, int] | None = None,
) -> int:
    """
    Compute 1–5 effort score based on content type + modifiers.

    Returns an integer 1–5.
    """
    s = scale or DEFAULT_EFFORT_SCALE
    base = s.get(content_type, 2)
    if dev_required:
        base += 1
    if dependencies > 0:
        base += min(dependencies, 2)
    return min(max(base, 1), 5)


# ── Quadrant Classification ─────────────────────────────────────────────────

def classify_quadrant(impact: float, effort: int) -> str:
    """
    Classify an action into a strategic quadrant.

    - quick_win: high impact (>=7), low effort (<=2)
    - strategic_bet: high impact (>=7), higher effort (>2)
    - fill_in: lower impact (<7), low effort (<=2)
    - deprioritize: lower impact, higher effort
    """
    if impact >= 7 and effort <= 2:
        return "quick_win"
    if impact >= 7 and effort > 2:
        return "strategic_bet"
    if impact < 7 and effort <= 2:
        return "fill_in"
    return "deprioritize"


# ── Entity Dominance ─────────────────────────────────────────────────────────

def compute_entity_dominance(ours: int, competitors: int) -> float:
    """
    Compute entity dominance ratio.

    Returns 0.0 if no entities found at all, else ours / (ours + competitors).
    """
    total = ours + competitors
    if total == 0:
        return 0.0
    return round(ours / total, 3)


# ── Growth Stage ─────────────────────────────────────────────────────────────

def detect_growth_stage(
    domain_age_months: int,
    ranked_keywords: int,
    organic_traffic_proxy: float,
    content_volume: int,
) -> str:
    """
    Detect the site's growth stage.

    Stages:
    - launch: age < 6 AND keywords < 20
    - early_growth: age < 12 OR keywords < 100
    - growth: keywords > 100 AND content > 50
    - mature: everything else
    """
    if domain_age_months < 6 and ranked_keywords < 20:
        return "launch"
    if domain_age_months < 12 or ranked_keywords < 100:
        return "early_growth"
    if ranked_keywords > 100 and content_volume > 50:
        return "growth"
    return "mature"


# ── Cluster Opportunity Score ────────────────────────────────────────────────

def compute_cluster_opportunity_score(cluster: dict) -> float:
    """
    Compute a weighted opportunity score for a query cluster.

    Expected cluster keys:
    - avg_demand (0-1 normalised)
    - avg_intent_weight (0-1)
    - gap_ratio (0-1, fraction of queries we don't rank for)
    - query_count (int)

    Returns 0–10 float.
    """
    demand = cluster.get("avg_demand", 0)
    intent = cluster.get("avg_intent_weight", 0)
    gap = cluster.get("gap_ratio", 0)
    count = cluster.get("query_count", 0)

    # Size bonus: log-ish scaling for cluster size
    size_bonus = min(count / 10, 1.0)

    raw = (demand * 0.3 + intent * 0.3 + gap * 0.3 + size_bonus * 0.1) * 10
    return round(min(max(raw, 0), 10), 2)
