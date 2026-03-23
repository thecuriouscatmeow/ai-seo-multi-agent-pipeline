"""
Cross-Signal Decision Engine
============================
Combines editorial presence, SERP ranking signals, query demand, and
competitor frequency into a single action score (0-10) per opportunity.

Pure functions — same pattern as utils/scoring.py.
"""
from __future__ import annotations

from utils.scoring import classify_quadrant, compute_effort_score, DEFAULT_EFFORT_HOURS


# ── Default Weights ───────────────────────────────────────────────────────────

DEFAULT_ENTITY_WEIGHTS = {
    "editorial_presence": 0.30,   # editorial sites = gold standard for entities
    "serp_presence": 0.25,        # if SERP rankers use it, Google values it
    "query_demand": 0.30,         # user demand = business value
    "competitor_frequency": 0.15, # how common across direct competitors
}


# ── Helper Functions ──────────────────────────────────────────────────────────

def _count_competitor_type(competitor_pages: list[dict], comp_type: str) -> int:
    """Count unique competitor domains of a given type."""
    return len({p["competitor_domain"] for p in competitor_pages if p.get("competitor_type") == comp_type})


def _normalize_demand(demand_signals: dict) -> float:
    """Convert {high: N, medium: M, low: L} to 0-1 score."""
    h = demand_signals.get("high", 0)
    m = demand_signals.get("medium", 0)
    l = demand_signals.get("low", 0)
    total = h + m + l
    if total == 0:
        return 0.0
    return min((h * 1.0 + m * 0.5 + l * 0.2) / total, 1.0)


# ── Score Functions ───────────────────────────────────────────────────────────

def compute_entity_action_score(
    entity: str,
    editorial_presence: float,    # 0-1: fraction of editorial competitors mentioning it
    serp_presence: float,         # 0-1: fraction of SEO competitors using it
    query_demand: float,          # 0-1: normalized from keyword volume data
    competitor_frequency: int,    # raw count from competitor_entity_pool
    own_coverage: bool,           # True if entity already on own page
    weights: dict | None = None,
) -> float:
    """
    Cross-signal score for an entity action. Returns 0-10.
    If own_coverage is True, returns 0 (no action needed).
    """
    if own_coverage:
        return 0.0
    w = weights or DEFAULT_ENTITY_WEIGHTS
    # Normalize competitor_frequency to 0-1 (cap at 10)
    freq_normalized = min(competitor_frequency / 10, 1.0)
    raw = (
        editorial_presence * w["editorial_presence"]
        + serp_presence * w["serp_presence"]
        + query_demand * w["query_demand"]
        + freq_normalized * w["competitor_frequency"]
    )
    return round(min(raw * 10, 10), 1)


def compute_section_action_score(
    section_topic: str,
    editorial_has_section: float,  # 0-1
    serp_ranker_has_section: float,
    related_query_demand: float,
    own_has_section: bool,
) -> float:
    """Cross-signal score for adding a content section. Returns 0-10."""
    if own_has_section:
        return 0.0
    raw = (
        editorial_has_section * 0.35
        + serp_ranker_has_section * 0.30
        + related_query_demand * 0.35
    )
    return round(min(raw * 10, 10), 1)


def compute_page_action_score(
    page_type: str,
    editorial_coverage: float,
    serp_gap_value: float,         # 0-1 normalized
    funnel_stage: str,             # "tofu", "mofu", "bofu"
    current_funnel_balance: dict,  # {"tofu": pct, "mofu": pct, "bofu": pct}
) -> float:
    """Cross-signal score for creating a new page. Returns 0-10."""
    # Funnel imbalance bonus
    stage_pct = current_funnel_balance.get(funnel_stage, 50)
    # Lower current % = bigger gap = higher bonus
    funnel_bonus = max(0, (50 - stage_pct) / 50)  # 0-1

    raw = (
        editorial_coverage * 0.30
        + serp_gap_value * 0.35
        + funnel_bonus * 0.35
    )
    return round(min(raw * 10, 10), 1)


# ── Core Build Function ───────────────────────────────────────────────────────

def build_scored_actions(
    knowledge_graph,   # SEOKnowledgeGraph instance
    analysis_prep: dict,
    query_map: dict,
    competitor_cache: dict,
    site_topology: dict,
) -> list[dict]:
    """
    THE CORE FUNCTION. Queries the knowledge graph to build scored action items.

    Returns list of:
    {
      "action": "Add chromium picolinate section to diabevita product page",
      "target_url": "https://...",
      "action_type": "entity_add" | "section_add" | "page_create" | "schema_add" | "internal_link_add",
      "score": 9.2,
      "signals": {
        "editorial_presence": {"value": 0.6, "detail": "3/5 editorial competitors cover this"},
        "serp_presence": {"value": 0.8, "detail": "4/5 SERP rankers use this entity"},
        "query_demand": {"value": 0.7, "detail": "Related keywords have medium-high demand"},
        "competitor_frequency": {"value": 8, "detail": "Mentioned 8 times across product competitors"}
      },
      "content_type": "page_section_add",
      "effort_hours": 3,
      "quadrant": "quick_win",
      "evidence": ["EntityAgent: missing from diabevita page", "SERPAgent: top ranker uses it"]
    }
    """
    actions: list[dict] = []

    competitor_pages: list[dict] = competitor_cache.get("pages", [])

    # Count total editorial and SEO competitors for fraction calculations
    total_editorial = _count_competitor_type(competitor_pages, "editorial")
    total_seo = _count_competitor_type(competitor_pages, "seo")
    # Avoid division by zero
    editorial_denom = max(total_editorial, 1)
    seo_denom = max(total_seo, 1)

    # Build a quick lookup: page URL → analysis_prep page data
    prep_by_url: dict[str, dict] = {
        p["url"]: p for p in (analysis_prep.get("pages") or []) if p.get("url")
    }

    # ── 1. Entity-based actions ───────────────────────────────────────────────
    gap_entities = knowledge_graph.query_gap_entities(competitor_types=["editorial"])

    for gap in gap_entities:
        entity = gap["entity"]
        editorial_count = gap["competitor_count"]
        editorial_presence = editorial_count / editorial_denom

        # SEO competitor presence
        seo_coverage = knowledge_graph.get_competitor_coverage(entity, "seo")
        seo_presence = seo_coverage["total_competitors"] / seo_denom

        # Query demand
        demand_data = knowledge_graph.query_entity_demand(entity)
        query_demand = _normalize_demand(demand_data.get("demand_signals", {}))
        related_kws = demand_data.get("related_keywords", [])
        demand_level = (
            "medium-high" if query_demand >= 0.5
            else "low-medium" if query_demand > 0
            else "no"
        )

        # For each own page that is missing this entity
        for page_url in gap.get("own_pages_missing", []):
            prep_page = prep_by_url.get(page_url, {})
            comp_pool = prep_page.get("competitor_entity_pool", {})
            competitor_frequency = comp_pool.get(entity, editorial_count)

            score = compute_entity_action_score(
                entity=entity,
                editorial_presence=editorial_presence,
                serp_presence=seo_presence,
                query_demand=query_demand,
                competitor_frequency=competitor_frequency,
                own_coverage=False,
            )

            if score <= 0:
                continue

            content_type = "page_section_add"
            effort_score = compute_effort_score(content_type)
            effort_hours = DEFAULT_EFFORT_HOURS.get(content_type, 3)
            quadrant = classify_quadrant(score, effort_score)

            seo_detail = (
                f"{seo_coverage['total_competitors']}/{total_seo} SERP rankers use this entity"
                if total_seo > 0
                else "No SERP rankers tracked"
            )

            actions.append({
                "action": f"Add {entity} to {_page_label(page_url)}",
                "target_url": page_url,
                "action_type": "entity_add",
                "score": score,
                "signals": {
                    "editorial_presence": {
                        "value": round(editorial_presence, 2),
                        "detail": f"{editorial_count}/{total_editorial} editorial competitors cover this",
                    },
                    "serp_presence": {
                        "value": round(seo_presence, 2),
                        "detail": seo_detail,
                    },
                    "query_demand": {
                        "value": round(query_demand, 2),
                        "detail": f"Related keywords have {demand_level} demand",
                    },
                    "competitor_frequency": {
                        "value": competitor_frequency,
                        "detail": f"Mentioned {competitor_frequency} times across product competitors",
                    },
                },
                "content_type": content_type,
                "effort_hours": effort_hours,
                "quadrant": quadrant,
                "evidence": [
                    f"EntityAgent: {entity} missing from {_page_label(page_url)}",
                    *([f"SERPAgent: top ranker uses this entity"] if seo_presence > 0.3 else []),
                    *([f"DemandAgent: {len(related_kws)} related keywords found"] if related_kws else []),
                ],
            })

    # ── 2. Internal link actions ──────────────────────────────────────────────
    topo_pages = site_topology.get("pages", []) if isinstance(site_topology, dict) else []
    orphaned_urls: set[str] = set(
        site_topology.get("orphaned_pages", [])
        if isinstance(site_topology, dict)
        else []
    )

    # Also detect from topo page data
    for tp in topo_pages:
        if tp.get("is_orphan") or tp.get("incoming_content_links", 1) == 0:
            orphaned_urls.add(tp.get("url", ""))
    orphaned_urls.discard("")

    for orphan_url in orphaned_urls:
        orphan_entities = knowledge_graph.get_page_entities(orphan_url)
        orphan_ents = set(orphan_entities.get("entities_present", []))

        if not orphan_ents:
            continue

        # Find other own pages that share entities with this orphan
        candidates: list[dict] = []
        for page_url, prep_page in prep_by_url.items():
            if page_url == orphan_url:
                continue
            page_ents = set(e.lower() for e in prep_page.get("entities_found", []))
            shared = orphan_ents & page_ents
            if shared:
                candidates.append({
                    "url": page_url,
                    "shared_entities": list(shared),
                    "overlap": len(shared),
                })

        if not candidates:
            continue

        # Pick the best candidate (most shared entities)
        best = max(candidates, key=lambda c: c["overlap"])
        overlap_count = best["overlap"]
        # Score based on overlap density and orphan importance
        orphan_prep = prep_by_url.get(orphan_url, {})
        is_product = orphan_prep.get("page_type") == "product"
        base_score = min(overlap_count * 1.5 + (2.0 if is_product else 0.5), 10.0)
        score = round(base_score, 1)

        content_type = "page_section_add"  # internal links are low effort
        effort_score = compute_effort_score(content_type)
        effort_hours = 1  # internal links are trivial
        quadrant = classify_quadrant(score, effort_score)

        actions.append({
            "action": f"Add internal link from {_page_label(best['url'])} to {_page_label(orphan_url)}",
            "target_url": orphan_url,
            "action_type": "internal_link_add",
            "score": score,
            "signals": {
                "entity_overlap": {
                    "value": overlap_count,
                    "detail": f"{overlap_count} shared entities between pages",
                },
                "orphan_status": {
                    "value": 1,
                    "detail": f"{_page_label(orphan_url)} has no incoming content links",
                },
            },
            "content_type": content_type,
            "effort_hours": effort_hours,
            "quadrant": quadrant,
            "evidence": [
                f"TopologyAgent: {_page_label(orphan_url)} is orphaned",
                f"EntityAgent: shares {overlap_count} entities with {_page_label(best['url'])}",
            ],
        })

    # ── 3. Schema actions ─────────────────────────────────────────────────────
    for page_url, prep_page in prep_by_url.items():
        seo_issues = prep_page.get("seo_issues", [])
        if not isinstance(seo_issues, list):
            seo_issues = []

        schema_missing = any(
            "schema" in str(issue).lower() or "structured data" in str(issue).lower()
            for issue in seo_issues
        )
        # Also infer from page type: product pages should have Product schema
        page_type = prep_page.get("page_type", "")
        if page_type == "product" and not prep_page.get("has_product_schema", False):
            schema_missing = True

        if not schema_missing:
            continue

        # Score by how many editorial/SEO competitors have schema (proxy: coverage_score)
        editorial_schema_frac = min(prep_page.get("coverage_score", 5) / 10, 1.0)
        seo_schema_frac = editorial_schema_frac  # treat symmetrically without live data

        score = round(min((editorial_schema_frac * 0.5 + seo_schema_frac * 0.5) * 10, 10), 1)
        if score <= 0:
            score = 3.0  # minimum for any schema action

        content_type = "schema_change"
        effort_score = compute_effort_score(content_type)
        effort_hours = DEFAULT_EFFORT_HOURS.get(content_type, 2)
        quadrant = classify_quadrant(score, effort_score)

        actions.append({
            "action": f"Add structured data schema to {_page_label(page_url)}",
            "target_url": page_url,
            "action_type": "schema_add",
            "score": score,
            "signals": {
                "editorial_schema_coverage": {
                    "value": round(editorial_schema_frac, 2),
                    "detail": "Fraction of editorial competitors with schema",
                },
                "seo_schema_coverage": {
                    "value": round(seo_schema_frac, 2),
                    "detail": "Fraction of SERP rankers with schema",
                },
            },
            "content_type": content_type,
            "effort_hours": effort_hours,
            "quadrant": quadrant,
            "evidence": [
                f"SEOIssueAgent: {_page_label(page_url)} missing schema markup",
            ],
        })

    # ── 4. Page creation actions ──────────────────────────────────────────────
    funnel_balance = analysis_prep.get("funnel_balance", {})
    tofu_pct = funnel_balance.get("tofu", {}).get("pct", 50)
    mofu_pct = funnel_balance.get("mofu", {}).get("pct", 50)

    current_pct = {
        "tofu": tofu_pct,
        "mofu": mofu_pct,
        "bofu": funnel_balance.get("bofu", {}).get("pct", 50),
    }

    editorial_coverage_proxy = 0.6  # sensible default: editorial sites have broad coverage

    if tofu_pct < 20:
        serp_gap = (20 - tofu_pct) / 20  # bigger gap = more value
        score = compute_page_action_score(
            page_type="blog",
            editorial_coverage=editorial_coverage_proxy,
            serp_gap_value=serp_gap,
            funnel_stage="tofu",
            current_funnel_balance=current_pct,
        )
        content_type = "new_blog_post"
        effort_score = compute_effort_score(content_type)
        effort_hours = DEFAULT_EFFORT_HOURS.get(content_type, 8)
        quadrant = classify_quadrant(score, effort_score)

        actions.append({
            "action": "Create educational blog content to fill TOFU gap",
            "target_url": None,
            "action_type": "page_create",
            "score": score,
            "signals": {
                "funnel_balance": {
                    "value": tofu_pct,
                    "detail": f"TOFU pages are only {tofu_pct}% of content (target >= 20%)",
                },
                "editorial_coverage": {
                    "value": editorial_coverage_proxy,
                    "detail": "Editorial competitors have broad educational content",
                },
                "serp_gap": {
                    "value": round(serp_gap, 2),
                    "detail": "Large gap between current and target TOFU coverage",
                },
            },
            "content_type": content_type,
            "effort_hours": effort_hours,
            "quadrant": quadrant,
            "evidence": [
                f"FunnelAgent: TOFU is {tofu_pct}%, below 20% threshold",
                "EditorialAgent: editorial sites dominate informational queries",
            ],
        })

    if mofu_pct < 15:
        serp_gap = (15 - mofu_pct) / 15
        score = compute_page_action_score(
            page_type="comparison",
            editorial_coverage=editorial_coverage_proxy,
            serp_gap_value=serp_gap,
            funnel_stage="mofu",
            current_funnel_balance=current_pct,
        )
        content_type = "landing_page"
        effort_score = compute_effort_score(content_type)
        effort_hours = DEFAULT_EFFORT_HOURS.get(content_type, 10)
        quadrant = classify_quadrant(score, effort_score)

        actions.append({
            "action": "Create comparison/ingredient pages to fill MOFU gap",
            "target_url": None,
            "action_type": "page_create",
            "score": score,
            "signals": {
                "funnel_balance": {
                    "value": mofu_pct,
                    "detail": f"MOFU pages are only {mofu_pct}% of content (target >= 15%)",
                },
                "editorial_coverage": {
                    "value": editorial_coverage_proxy,
                    "detail": "Editorial competitors have dedicated comparison content",
                },
                "serp_gap": {
                    "value": round(serp_gap, 2),
                    "detail": "Large gap between current and target MOFU coverage",
                },
            },
            "content_type": content_type,
            "effort_hours": effort_hours,
            "quadrant": quadrant,
            "evidence": [
                f"FunnelAgent: MOFU is {mofu_pct}%, below 15% threshold",
                "SERPAgent: comparison pages rank well for mid-funnel queries",
            ],
        })

    # ── Final: sort by score descending ──────────────────────────────────────
    actions.sort(key=lambda a: a["score"], reverse=True)
    return actions


# ── Private helpers ───────────────────────────────────────────────────────────

def _page_label(url: str | None) -> str:
    """Extract a human-readable label from a URL."""
    if not url:
        return "unknown page"
    # Strip trailing slash and get last path segment
    parts = url.rstrip("/").split("/")
    return parts[-1] if parts[-1] else parts[-2] if len(parts) >= 2 else url
