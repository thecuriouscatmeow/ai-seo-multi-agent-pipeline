"""
Market Intelligence Agent — Phase 11
=====================================
Aggregates all analysis outputs into a strategic market view:
site scorecard, traffic value analysis, competitive positioning,
growth stage detection, and per-product deep dives.

Input:
  - .seo-memory/query_map.json
  - .seo-memory/synthesis.json
  - .seo-memory/eat_analysis.json
  - .seo-memory/serp_analysis.json  (produced by SERP Haiku subagent via /seo-audit)
  - .seo-memory/funnel_analysis.json
  - .seo-memory/structured_pages.json
  - .seo-context/{slug}/{slug}_keywords.json
  - .seo-context/{slug}/{slug}_competitor_profiles.json
Output:
  - .seo-memory/market_intelligence.json
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from agents.base_agent import BaseAgent
from utils.scoring import (
    compute_traffic_value,
    get_intent_weight,
    estimate_ctr_by_position,
    compute_entity_dominance,
    detect_growth_stage,
)


class MarketIntelligenceAgent(BaseAgent):
    agent_name = "MarketIntelligenceAgent"
    output_filename = "market_intelligence.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    def load_json(self, filename: str) -> dict:
        path = self._memory_dir / filename
        if not path.exists():
            self.logger.warning(f"{filename} not found.")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Scorecard ────────────────────────────────────────────────────────────

    def _build_scorecard(
        self,
        eat_data: dict,
        serp_data: dict,
        funnel_data: dict,
        pages: list[dict],
    ) -> dict:
        """Build aggregate site scorecard from analysis outputs."""
        avg_eat = eat_data.get("average_eat_score", 0)

        # SERP coverage average
        serp_pages = serp_data.get("pages", [])
        serp_scores = [p.get("heading_coverage", {}).get("coverage_score", 0) for p in serp_pages]
        avg_serp = round(sum(serp_scores) / len(serp_scores), 1) if serp_scores else 0

        # Funnel balance
        funnel_balance = funnel_data.get("funnel_balance", {})

        # Page count
        page_count = len(pages)

        # Expert/citation counts from E-E-A-T
        eat_pages = eat_data.get("pages", [])
        total_experts = sum(
            p.get("signals", {}).get("authorship", {}).get("count", 0)
            for p in eat_pages
        )
        total_citations = sum(
            p.get("signals", {}).get("authority_references", {}).get("count", 0)
            for p in eat_pages
        )

        return {
            "avg_eat_score": avg_eat,
            "avg_serp_coverage_score": avg_serp,
            "funnel_balance": funnel_balance,
            "page_count": page_count,
            "expert_count": total_experts,
            "citation_count": total_citations,
        }

    # ── Traffic Value ────────────────────────────────────────────────────────

    def _compute_traffic_value_per_cluster(
        self,
        clusters: list[dict],
        known_volumes: dict[str, int],
    ) -> list[dict]:
        """Compute traffic value estimates per query cluster."""
        results = []
        strategy_config = self.config.get("strategy", {})
        intent_weights = strategy_config.get("intent_weights", {})

        for cluster in clusters:
            primary_intent = cluster.get("primary_intent", "informational")
            iw = get_intent_weight(primary_intent, intent_weights or None)
            query_count = cluster.get("query_count", 0)

            # Sum estimated traffic value from known volumes
            total_value = 0.0
            for q in cluster.get("queries", []):
                vol = known_volumes.get(q.lower(), 50)  # default 50 for unknown
                ctr = estimate_ctr_by_position(None)  # assume not ranking
                cpc = 1.0  # default CPC estimate
                total_value += compute_traffic_value(vol, ctr, cpc, iw)

            results.append({
                "cluster_id": cluster.get("cluster_id", ""),
                "cluster_name": cluster.get("cluster_name", ""),
                "primary_intent": primary_intent,
                "intent_weight": iw,
                "query_count": query_count,
                "estimated_monthly_value": round(total_value, 2),
            })

        return sorted(results, key=lambda x: x["estimated_monthly_value"], reverse=True)

    # ── Competitive Positioning ──────────────────────────────────────────────

    def _compute_competitive_positioning(
        self, products: list[dict], entity_data: dict
    ) -> list[dict]:
        """Compute entity dominance and competitive metrics per product.

        entity_dominance is derived from entity_gaps.json:
          - our_entities: sum of entity_count across pages for this product slug
          - comp_entities: size of the competitor_entity_pool for those pages
        competitor_keyword_count is derived from competitor_profiles.json:
          - unique keywords across all competitors' top_ranking_keywords lists
        """
        positioning = []
        entity_pages = entity_data.get("pages", [])

        for product in products:
            slug = product.get("slug", "")
            if not slug:
                continue

            comp_profiles = self.load_product_context_json(slug, f"{slug}_competitor_profiles.json")

            # Derive entity counts from entity_gaps.json for pages belonging to this product
            our_entities = 0
            comp_entity_pool: set[str] = set()
            for page in entity_pages:
                if page.get("product_slug") == slug:
                    our_entities += page.get("entity_count", 0)
                    comp_entity_pool.update(page.get("competitor_entity_pool", {}).keys())
            comp_entities = len(comp_entity_pool)
            dominance = compute_entity_dominance(our_entities, comp_entities)

            # Unique keywords across all competitor top_ranking_keywords lists
            comp_kw_set: set[str] = set()
            for comp in comp_profiles.get("competitors", []):
                for kw_entry in comp.get("top_ranking_keywords", []):
                    kw = kw_entry.get("kw", "")
                    if kw:
                        comp_kw_set.add(kw.lower())

            positioning.append({
                "product_slug": slug,
                "entity_dominance": dominance,
                "our_entity_count": our_entities,
                "competitor_entity_count": comp_entities,
                "competitor_count": len(comp_profiles.get("competitors", [])),
                "competitor_keyword_count": len(comp_kw_set),
            })

        return positioning

    # ── Growth Stage ─────────────────────────────────────────────────────────

    def _detect_growth_stage(self, query_map: dict, page_count: int) -> str:
        """Detect site growth stage from available signals."""
        gs_config = self.config.get("growth_stage", {})
        domain_age = gs_config.get("domain_age_months", 12)

        # Ranked keywords: count queries where we have presence
        ranked_kw = query_map.get("total_queries", 0)

        # Organic traffic proxy: rough estimate from query count * average CTR
        organic_proxy = ranked_kw * 0.05 * 100

        return detect_growth_stage(domain_age, ranked_kw, organic_proxy, page_count)

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Market Intelligence Agent...")

        # Load all inputs
        query_map = self.load_json("query_map.json")
        synthesis = self.load_json("synthesis.json")
        eat_data = self.load_json("eat_analysis.json")
        serp_data = self.load_json("serp_analysis.json")
        funnel_data = self.load_json("funnel_analysis.json")
        entity_data = self.load_json("entity_gaps.json")
        pages = self.load_structured_pages() if (self._memory_dir / "structured_pages.json").exists() else []

        products = self.config.get("site", {}).get("products", [])

        # Build known volumes — {slug}_keywords.json uses tier1/tier2 arrays (vol_india)
        # and long_tail_clusters.*.examples ({kw, vol})
        known_volumes: dict[str, int] = {}
        for product in products:
            slug = product.get("slug", "")
            if not slug:
                continue
            kw_data = self.load_product_context_json(slug, f"{slug}_keywords.json")
            for tier_key in ("tier1", "tier2"):
                for kw in kw_data.get(tier_key, []):
                    if isinstance(kw, dict):
                        term = kw.get("keyword", "")
                        vol = kw.get("vol_india", kw.get("vol_global", 0))
                        if term:
                            known_volumes[term.strip().lower()] = vol
            for cluster in kw_data.get("long_tail_clusters", {}).values():
                for item in cluster.get("examples", []):
                    if isinstance(item, dict):
                        term = item.get("kw", "")
                        vol = item.get("vol", 0)
                        if term:
                            known_volumes[term.strip().lower()] = vol

        # 1. Scorecard
        scorecard = self._build_scorecard(eat_data, serp_data, funnel_data, pages)

        # 2. Traffic value per cluster
        clusters = query_map.get("clusters", [])
        traffic_value = self._compute_traffic_value_per_cluster(clusters, known_volumes)

        # 3. Competitive positioning
        competitive = self._compute_competitive_positioning(products, entity_data)

        # 4. Growth stage
        growth_stage = self._detect_growth_stage(query_map, len(pages))

        # 5. Product deep dives
        product_dives = []
        for product in products:
            slug = product.get("slug", "")
            # Find relevant synthesis actions
            actions = [a for a in synthesis.get("page_specific_actions", [])
                       if slug in a.get("target_url", "")]
            product_dives.append({
                "product_slug": slug,
                "action_count": len(actions),
                "top_actions": [a.get("action", "") for a in actions[:5]],
            })

        # LLM stub for narrative
        enriched = self._llm_analyze(
            prompt="Generate market intelligence narrative",
            evidence={
                "scorecard": scorecard,
                "growth_stage": growth_stage,
                "traffic_value": traffic_value[:5],
            }
        )

        result = {
            "agent": self.agent_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "growth_stage": growth_stage,
            "site_scorecard": scorecard,
            "traffic_value_analysis": traffic_value,
            "competitive_positioning": competitive,
            "product_deep_dives": product_dives,
            "evidence_sources": [
                "query_map.json",
                "eat_analysis.json",
                "serp_analysis.json",
                "funnel_analysis.json",
                "entity_gaps.json",
                "structured_pages.json",
                "synthesis.json",
            ],
        }

        self.save_output(result)
        return result
