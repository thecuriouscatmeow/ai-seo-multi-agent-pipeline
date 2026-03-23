"""
Query Intelligence Agent — Phase 10
====================================
Builds the query universe map: discovers queries via SERP enrichment,
classifies intent, estimates demand, and clusters queries by topic.

Input:
  - .seo-context/{slug}/{slug}_keywords.json (per product)
  - .seo-context/{slug}/{slug}_keyword_clusters.json (per product)
  - .seo-memory/content_opportunities.json
Output:
  - .seo-memory/query_map.json
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import logging
from collections import defaultdict
from datetime import datetime, timezone
from agents.base_agent import BaseAgent
from utils.serp_service import SERPService


logger = logging.getLogger("QueryIntelligenceAgent")

# ── Intent Classification Signals ────────────────────────────────────────────

QUESTION_WORDS = {"what", "how", "why", "when", "where", "which", "who", "does", "can", "is"}
COMMERCIAL_SIGNALS = {"best", "buy", "price", "cost", "review", "vs", "compare", "top", "cheap", "affordable"}
NAVIGATIONAL_SIGNALS = {"login", "sign in", "official", "website", "app", "download"}


class QueryIntelligenceAgent(BaseAgent):
    agent_name = "QueryIntelligenceAgent"
    output_filename = "query_map.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    # ── Seed Collection ──────────────────────────────────────────────────────

    def _collect_seeds(self) -> list[str]:
        """Gather seed queries from product keywords, clusters, and opportunities."""
        seeds: set[str] = set()
        products = self.config.get("site", {}).get("products", [])

        for product in products:
            slug = product.get("slug", "")
            if not slug:
                continue

            # Primary keywords — {slug}_keywords.json uses tier1/tier2 arrays and
            # tier3_summary.examples (strings) + long_tail_clusters.*.examples ({kw, vol})
            kw_data = self.load_product_context_json(slug, f"{slug}_keywords.json")
            for tier_key in ("tier1", "tier2"):
                for kw in kw_data.get(tier_key, []):
                    term = kw if isinstance(kw, str) else kw.get("keyword", "")
                    if term:
                        seeds.add(term.strip().lower())
            for term in kw_data.get("tier3_summary", {}).get("examples", []):
                if isinstance(term, str) and term:
                    seeds.add(term.strip().lower())
            for cluster in kw_data.get("long_tail_clusters", {}).values():
                for item in cluster.get("examples", []):
                    term = item if isinstance(item, str) else item.get("kw", "")
                    if term:
                        seeds.add(term.strip().lower())

            # Cluster expansion seeds — {slug}_keyword_clusters.json is a deeply nested
            # dict; recursively extract all "keywords" lists from every node.
            cluster_data = self.load_product_context_json(slug, f"{slug}_keyword_clusters.json")
            for kw in self._extract_cluster_keywords(cluster_data):
                seeds.add(kw.strip().lower())

        # Entity gaps as additional seeds
        opp_path = self._memory_dir / "content_opportunities.json"
        if opp_path.exists():
            with open(opp_path, "r", encoding="utf-8") as f:
                opp_data = json.load(f)
            for opp in opp_data.get("ingredient_opportunities", []):
                entity = opp.get("entity", "")
                if entity:
                    seeds.add(entity.strip().lower())

        return sorted(seeds)

    @staticmethod
    def _extract_cluster_keywords(data) -> list[str]:
        """Recursively walk nested cluster JSON and collect all keyword strings."""
        results = []
        if isinstance(data, dict):
            kws = data.get("keywords")
            if isinstance(kws, list):
                for kw in kws:
                    if isinstance(kw, str) and kw:
                        results.append(kw)
            for key, val in data.items():
                if key in ("_meta", "keywords"):
                    continue
                if isinstance(val, (dict, list)):
                    results.extend(QueryIntelligenceAgent._extract_cluster_keywords(val))
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    results.extend(QueryIntelligenceAgent._extract_cluster_keywords(item))
                elif isinstance(item, str) and item:
                    results.append(item)
        return results

    # ── Intent Classification ────────────────────────────────────────────────

    @staticmethod
    def classify_intent(query: str) -> str:
        """Classify query intent: informational, commercial, or navigational."""
        words = set(query.lower().split())

        if words & NAVIGATIONAL_SIGNALS:
            return "navigational"
        if words & COMMERCIAL_SIGNALS:
            return "commercial"
        if query.strip().endswith("?") or (words & QUESTION_WORDS):
            return "informational"
        # Default to informational
        return "informational"

    # ── Demand Estimation ────────────────────────────────────────────────────

    @staticmethod
    def estimate_demand(
        query: str,
        known_volumes: dict[str, int],
        serp_result: dict | None = None,
    ) -> str:
        """
        Estimate demand level for a query.

        Uses exact volume if available, else SERP presence as a proxy.
        Returns: "high", "medium", or "low"
        """
        # Check known volumes first
        vol = known_volumes.get(query.lower())
        if vol is not None:
            if vol >= 1000:
                return "high"
            if vol >= 100:
                return "medium"
            return "low"

        if serp_result is None:
            return "low"

        has_paa = len(serp_result.get("paa", [])) > 0
        has_organic = len(serp_result.get("organic", [])) > 0
        has_related = len(serp_result.get("related_searches", [])) > 0

        # PAA + competitors = medium; related_only = low; dedicated pages = high
        if has_organic and has_paa:
            return "medium"
        if has_organic:
            return "medium"
        if has_related:
            return "low"
        return "low"

    # ── Clustering ───────────────────────────────────────────────────────────

    @staticmethod
    def cluster_queries(queries: list[dict], overlap_threshold: float = 0.4) -> list[dict]:
        """
        Cluster queries by shared word overlap.

        Each query dict must have a "query" key.
        Returns list of cluster dicts with name, queries, intent breakdown, demand.
        """
        clusters: list[dict] = []

        for q_item in queries:
            q = q_item["query"]
            q_words = set(q.lower().split()) - {"the", "a", "an", "is", "of", "for", "in", "and", "or", "to"}

            placed = False
            for cluster in clusters:
                cluster_words = cluster["_words"]
                if not q_words or not cluster_words:
                    continue
                overlap = len(q_words & cluster_words) / min(len(q_words), len(cluster_words))
                if overlap >= overlap_threshold:
                    cluster["queries"].append(q_item)
                    cluster["_words"] |= q_words
                    placed = True
                    break

            if not placed:
                clusters.append({
                    "queries": [q_item],
                    "_words": q_words.copy(),
                })

        # Build output clusters
        result = []
        for i, cluster in enumerate(clusters):
            queries_list = cluster["queries"]
            # Name from most common shared words
            all_words: dict[str, int] = defaultdict(int)
            for q in queries_list:
                for w in q["query"].lower().split():
                    all_words[w] += 1
            top_words = sorted(all_words, key=all_words.get, reverse=True)[:3]
            name = " ".join(top_words) if top_words else f"cluster_{i}"

            intent_counts: dict[str, int] = defaultdict(int)
            demand_counts: dict[str, int] = defaultdict(int)
            for q in queries_list:
                intent_counts[q.get("intent", "informational")] += 1
                demand_counts[q.get("demand", "low")] += 1

            result.append({
                "cluster_id": f"cluster_{i}",
                "cluster_name": name,
                "query_count": len(queries_list),
                "queries": [q["query"] for q in queries_list],
                "intent_breakdown": dict(intent_counts),
                "demand_breakdown": dict(demand_counts),
                "primary_intent": max(intent_counts, key=intent_counts.get) if intent_counts else "informational",
            })

        return result

    # ── Question Graph ───────────────────────────────────────────────────────

    @staticmethod
    def build_question_graph(paa_data: list[dict]) -> list[dict]:
        """
        Build parent→child relationships from PAA data.

        Input: list of {"parent_query": str, "questions": [str, ...]}
        Returns: list of {"parent": str, "children": [str, ...]}
        """
        graph = []
        for entry in paa_data:
            parent = entry.get("parent_query", "")
            children = [q.get("question", q) if isinstance(q, dict) else q
                        for q in entry.get("questions", [])]
            if parent and children:
                graph.append({"parent": parent, "children": children})
        return graph

    # ── PAA Fetcher ──────────────────────────────────────────────────────────

    def _fetch_paa_data(self, queries: list[str], budget: int = 50) -> dict[str, list[dict]]:
        """Call Serper enriched search for top queries, return PAA keyed by query."""
        if not os.getenv("SERPER_API_KEY"):
            return {}
        serp = SERPService()
        selected = queries[:budget]

        async def _fetch_all() -> dict[str, list[dict]]:
            batch_results = await serp.batch_search(selected, query_budget=budget)
            out = {}
            for query, data in zip(selected, batch_results):
                paa = data.get("paa", [])
                if paa:
                    out[query] = paa
            return out

        return asyncio.run(_fetch_all())

    # ── Main Run ─────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Query Intelligence Agent...")

        seeds = self._collect_seeds()
        self.logger.info(f"Collected {len(seeds)} seed queries")

        # Build known volumes lookup from keywords files.
        # {slug}_keywords.json uses vol_india on tier1/tier2 objects and
        # vol on long_tail_clusters.*.examples objects.
        known_volumes: dict[str, int] = {}
        products = self.config.get("site", {}).get("products", [])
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

        # Budget cap for SERP queries
        qi_config = self.config.get("query_intelligence", {})
        query_budget = self.config.get("_query_budget") or qi_config.get("query_budget", 50)

        # Classify + estimate demand for all seeds
        all_queries = []
        for seed in seeds:
            intent = self.classify_intent(seed)
            demand = self.estimate_demand(seed, known_volumes)
            all_queries.append({
                "query": seed,
                "intent": intent,
                "demand": demand,
                "source": "seed",
            })

        # Cluster the queries
        clusters = self.cluster_queries(all_queries)

        # Fetch PAA data for top queries
        top_queries = [q["query"] for q in all_queries[:query_budget]]
        paa_data = self._fetch_paa_data(top_queries, budget=query_budget)

        # Build question graph from PAA data
        graph_input = [
            {"parent_query": q, "questions": paas}
            for q, paas in paa_data.items()
        ]
        question_graph = self.build_question_graph(graph_input)

        # Identify uncovered territories (queries with no known volume and low demand)
        uncovered = [q["query"] for q in all_queries if q["demand"] == "low" and q["query"] not in known_volumes]

        # Use _llm_analyze stub for cluster naming/territory relevance
        enriched = self._llm_analyze(
            prompt="Enrich query clusters with strategic names and territory assessment",
            evidence={
                "clusters": clusters,
                "uncovered": uncovered[:20],
            }
        )

        result = {
            "agent": self.agent_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_seeds": len(seeds),
            "total_queries": len(all_queries),
            "clusters": enriched.get("clusters", clusters),
            "question_graph": question_graph,
            "uncovered_territories": enriched.get("uncovered", uncovered[:20]),
            "evidence_sources": [
                "product_keywords.json",
                "keyword_clusters.json",
                "content_opportunities.json",
            ],
        }

        self.save_output(result)
        return result
