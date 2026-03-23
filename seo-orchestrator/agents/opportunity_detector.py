"""
Opportunity Detector Agent — Phase 4
====================================
Analyzes gaps between own content and competitors.
Identifies missing query clusters, ingredient pages, and comparison pages.

Input:
  - .seo-memory/knowledge_graph.json    (Phase D output — preferred path)
  - .seo-memory/analysis_prep.json
  - .seo-memory/query_map.json
  - .seo-memory/competitor_cache.json
  - .seo-memory/site_topology.json
  Fallback (if knowledge_graph.json is absent):
  - .seo-memory/structured_pages.json
  - .seo-memory/competitor_cache.json
  - .seo-memory/entity_gaps.json
  - .seo-memory/serp_analysis.json
Output:
  - .seo-memory/content_opportunities.json

Note: When invoked via /seo-audit, the real analysis is performed by a
Claude Code subagent (Sonnet). This Python wrapper provides backwards
compatibility for `python orchestrator.py --phase 4`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from agents.base_agent import BaseAgent


class OpportunityDetector(BaseAgent):
    agent_name = "OpportunityDetector"
    output_filename = "content_opportunities.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)
        self._competitor_cache_path = self._memory_dir / "competitor_cache.json"
        self._entity_gaps_path = self._memory_dir / "entity_gaps.json"
        self._serp_analysis_path = self._memory_dir / "serp_analysis.json"
        self._knowledge_graph_path = self._memory_dir / "knowledge_graph.json"

    # ── Data helpers ─────────────────────────────────────────────────────────

    def _load_json(self, path: Path) -> dict:
        """Load a JSON file, returning {} if missing."""
        if not path.exists():
            self.logger.warning(f"File not found: {path}")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def load_competitor_pages(self) -> list[dict]:
        """Load Phase 1/2 competitor output: competitor_cache.json."""
        if not self._competitor_cache_path.exists():
            self.logger.warning(
                f"competitor_cache.json not found at {self._competitor_cache_path}"
            )
            return []
        with open(self._competitor_cache_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("pages", [])

    def load_analysis_data(self, path: Path) -> dict:
        """Load JSON analysis data from Phase 3."""
        if not path.exists():
            self.logger.warning(f"Analysis file not found: {path}")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Cross-signal path (F2) ────────────────────────────────────────────────

    def run(self) -> dict:
        """
        Run opportunity detection.

        Preferred path: uses cross_signal_scorer.build_scored_actions() backed
        by the knowledge graph (Phase D).  Falls back to legacy heuristic logic
        if knowledge_graph.json does not exist (e.g. first run without the
        collection pipeline).
        """
        if self._knowledge_graph_path.exists():
            return self._run_cross_signal()
        else:
            self.logger.warning(
                "knowledge_graph.json not found — falling back to legacy opportunity detection."
            )
            return self._run_legacy()

    def _run_cross_signal(self) -> dict:
        """New path: build scored actions via cross_signal_scorer."""
        from utils.knowledge_graph import SEOKnowledgeGraph
        from utils.cross_signal_scorer import build_scored_actions

        self.logger.info("Running cross-signal opportunity detection...")

        kg = SEOKnowledgeGraph.load(self._knowledge_graph_path)

        analysis_prep = self._load_json(self._memory_dir / "analysis_prep.json")
        query_map = self._load_json(self._memory_dir / "query_map.json")
        competitor_cache = self._load_json(self._competitor_cache_path)
        site_topology = self._load_json(self._memory_dir / "site_topology.json")

        scored_actions = build_scored_actions(
            kg, analysis_prep, query_map, competitor_cache, site_topology
        )

        # build_scored_actions already sorts descending, but be explicit
        scored_actions.sort(key=lambda a: a["score"], reverse=True)

        result = {
            "agent": self.agent_name,
            "summary": {
                "total_actions": len(scored_actions),
                "quick_wins": len(
                    [a for a in scored_actions if a["quadrant"] == "quick_win"]
                ),
                "strategic_bets": len(
                    [a for a in scored_actions if a["quadrant"] == "strategic_bet"]
                ),
            },
            "scored_actions": scored_actions,
            # Legacy fields kept empty for backward compatibility
            "ingredient_opportunities": [],
            "structural_opportunities": [],
            "keyword_optimization_gaps": [],
        }

        self.save_output(result)
        return result

    # ── Legacy path (kept for backward compat) ────────────────────────────────

    def _run_legacy(self) -> dict:
        """
        Original heuristic logic — used when knowledge_graph.json is absent.
        Reads entity_gaps.json + serp_analysis.json directly.
        """
        own_pages = self.load_structured_pages()
        competitor_pages = self.load_competitor_pages()
        entity_gaps = self.load_analysis_data(self._entity_gaps_path)
        serp_analysis = self.load_analysis_data(self._serp_analysis_path)

        self.logger.info(
            f"Running legacy Opportunity Detection "
            f"(Own: {len(own_pages)}, Comp: {len(competitor_pages)})..."
        )

        # 1. Identify Entity-Based Gaps (Ingredients/Topics)
        ingredient_opportunities = []
        comp_pool = entity_gaps.get("competitor_entity_pool", {})

        own_entities: set[str] = set()
        for page in entity_gaps.get("pages", []):
            own_entities.update(page.get("entities_found", []))

        for entity, frequency in comp_pool.items():
            if entity not in own_entities:
                ingredient_opportunities.append(
                    {
                        "entity": entity,
                        "priority": "high" if frequency > 5 else "medium",
                        "reason": (
                            f"Competitors mention '{entity}' frequently "
                            f"({frequency} times), but it's missing from your site."
                        ),
                    }
                )

        # 2. Structural Gaps (Page Types / Clusters)
        structural_gaps: list[dict] = []
        comp_titles_list = [p.get("title", "").lower() for p in competitor_pages]
        comp_headings_list: list[str] = []
        for p in competitor_pages:
            headings = p.get("headings", {})
            if isinstance(headings, dict):
                for h_list in headings.values():
                    if isinstance(h_list, list):
                        comp_headings_list.extend([str(h).lower() for h in h_list])

        all_comp_text = " ".join(comp_titles_list + comp_headings_list)

        # 2a. Comparison Clusters
        if any(x in all_comp_text for x in ["vs", "comparison", "better than", "alternative"]):
            own_titles = " ".join([p.get("title", "").lower() for p in own_pages])
            if "vs" not in own_titles and "comparison" not in own_titles:
                structural_gaps.append(
                    {
                        "type": "comparison_pages",
                        "opportunity": "Product Comparison Guides (X vs Y)",
                        "evidence": (
                            "Competitors are using comparison keywords in titles/headings; "
                            "you have none."
                        ),
                        "suggested_topics": [
                            t
                            for t in comp_titles_list
                            if "vs" in t or "comparison" in t
                        ][:3],
                    }
                )

        # 2b. Ingredient/Educational Clusters
        if any(
            x in all_comp_text
            for x in ["benefits of", "what is", "how to use", "side effects"]
        ):
            own_text = " ".join([p.get("title", "").lower() for p in own_pages])
            if not any(x in own_text for x in ["benefits", "what is", "guide"]):
                structural_gaps.append(
                    {
                        "type": "educational_cluster",
                        "opportunity": "Ingredient Deep-Dive / Educational Guides",
                        "evidence": (
                            "Competitors have 'Benefits of' or 'What is' content; "
                            "your coverage is thin."
                        ),
                        "suggested_topics": [
                            t
                            for t in comp_titles_list
                            if "benefits" in t or "what is" in t
                        ][:3],
                    }
                )

        # 3. Missing Keyword Clusters (from SERP Agent)
        keyword_gaps: list[dict] = []
        for page in serp_analysis.get("pages", []):
            missing = page.get("missing_keywords", [])
            if missing:
                keyword_gaps.append(
                    {
                        "url": page.get("url"),
                        "missing": missing,
                        "suggestion": (
                            f"Enhance {page.get('page_type')} content with: "
                            f"{', '.join(missing)}"
                        ),
                    }
                )

        result = {
            "agent": self.agent_name,
            "summary": {
                "total_high_priority_gaps": len(
                    [g for g in ingredient_opportunities if g["priority"] == "high"]
                ),
                "structural_gaps_found": len(structural_gaps),
            },
            "ingredient_opportunities": ingredient_opportunities,
            "structural_opportunities": structural_gaps,
            "keyword_optimization_gaps": keyword_gaps,
        }

        self.save_output(result)
        return result
