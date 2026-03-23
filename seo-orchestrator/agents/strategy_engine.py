"""
Strategy Engine — Phase 12
===========================
Scores synthesis actions for impact/effort, classifies quadrants,
and generates stage-aware strategic options.

Input:
  - .seo-memory/market_intelligence.json
  - .seo-memory/synthesis.json
  - .seo-memory/query_map.json
  - .seo-context/brand_strategy.md
Output:
  - .seo-memory/strategy.json
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from agents.base_agent import BaseAgent
from utils.scoring import (
    compute_impact_score,
    compute_effort_score,
    classify_quadrant,
    compute_traffic_value,
    get_intent_weight,
)


class StrategyEngine(BaseAgent):
    agent_name = "StrategyEngine"
    output_filename = "strategy.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    def load_json(self, filename: str) -> dict:
        path = self._memory_dir / filename
        if not path.exists():
            self.logger.warning(f"{filename} not found.")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Action Scoring ───────────────────────────────────────────────────────

    def _infer_content_type(self, action_text: str) -> str:
        """Infer content type from action text for effort scoring."""
        text = action_text.lower()
        if "new blog" in text or "create content" in text or "write article" in text:
            return "new_blog_post"
        if "landing page" in text or "create page" in text:
            return "landing_page"
        if "section" in text or "add" in text:
            return "page_section_add"
        if "rewrite" in text or "restructure" in text:
            return "page_rewrite"
        if "schema" in text or "structured data" in text or "markup" in text:
            return "schema_change"
        return "page_section_add"

    def _score_actions(
        self,
        actions: list[dict],
        market_intel: dict,
        query_map: dict,
        scored_actions_index: dict[str, dict] | None = None,
    ) -> list[dict]:
        """Score each action for impact and effort, classify quadrant.

        Args:
            actions: Page-specific and site-wide actions from synthesis.json.
            market_intel: market_intelligence.json dict.
            query_map: query_map.json dict.
            scored_actions_index: Optional mapping of action text → pre-scored
                action dict from synthesis.scored_actions.  When provided, the
                pre-computed cross-signal score (0-10, normalised to 0-1) is
                used as the ``gap`` component instead of the priority-derived
                heuristic (F4).
        """
        strategy_config = self.config.get("strategy", {})
        impact_weights = strategy_config.get("impact_weights")
        effort_scale = strategy_config.get("effort_scale")

        # Build cluster value lookup
        traffic_values = market_intel.get("traffic_value_analysis", [])
        cluster_value_map = {tv["cluster_id"]: tv["estimated_monthly_value"]
                            for tv in traffic_values}

        idx = scored_actions_index or {}

        scored = []
        for i, action in enumerate(actions):
            action_text = action.get("action", "")
            priority = action.get("priority", "medium")

            # Demand signal from priority
            demand = {"high": 0.8, "medium": 0.5, "low": 0.2}.get(priority, 0.5)

            # Intent weight from action context
            intent = 0.5  # default mid-range
            if "trust" in action_text.lower() or "e-e-a-t" in action_text.lower():
                intent = 0.7
            elif "content" in action_text.lower() or "keyword" in action_text.lower():
                intent = 0.6

            # Gap signal — use pre-computed cross-signal score when available (F4)
            pre_scored = idx.get(action_text)
            if pre_scored is not None:
                # cross-signal score is 0-10; normalise to 0-1 for gap component
                gap = min(pre_scored.get("score", 0) / 10.0, 1.0)
            else:
                gap = 0.7 if priority == "high" else 0.4

            # Competition (lower = easier to compete)
            competition = 0.5

            impact = compute_impact_score(
                demand, intent, gap, competition,
                weights=impact_weights,
            )

            content_type = self._infer_content_type(action_text)
            effort = compute_effort_score(
                content_type,
                dev_required="schema" in action_text.lower(),
                scale=effort_scale,
            )

            quadrant = classify_quadrant(impact, effort)

            entry: dict = {
                "action_id": f"action_{i}",
                "action": action_text,
                "target_url": action.get("target_url", action.get("target_type", "")),
                "priority": priority,
                "impact_score": impact,
                "effort_score": effort,
                "content_type": content_type,
                "quadrant": quadrant,
                "evidence": action.get("evidence", []),
            }
            # Surface the cross-signal score if one was used
            if pre_scored is not None:
                entry["cross_signal_score"] = pre_scored.get("score")
                entry["cross_signal_quadrant"] = pre_scored.get("quadrant")

            scored.append(entry)

        return scored

    # ── Strategic Options ────────────────────────────────────────────────────

    def _generate_options(
        self,
        scored_actions: list[dict],
        growth_stage: str,
    ) -> list[dict]:
        """Generate 2-3 strategic options based on growth stage."""
        # Group by quadrant
        by_quadrant: dict[str, list[dict]] = {}
        for action in scored_actions:
            q = action["quadrant"]
            by_quadrant.setdefault(q, []).append(action)

        options = []

        # Option 1: Quick Wins First (always available)
        qw_actions = by_quadrant.get("quick_win", [])
        fi_actions = by_quadrant.get("fill_in", [])
        options.append({
            "option_id": "quick_wins_first",
            "name": "Quick Wins First",
            "description": "Focus on high-impact, low-effort actions to build momentum",
            "actions": [a["action_id"] for a in qw_actions + fi_actions[:5]],
            "action_count": len(qw_actions) + min(len(fi_actions), 5),
            "estimated_traffic_value": sum(a["impact_score"] * 10 for a in qw_actions),
            "timeline": "30-60 days",
            "growth_stage_fit": growth_stage in ("launch", "early_growth"),
        })

        # Option 2: Strategic Growth (for growth/mature stages)
        sb_actions = by_quadrant.get("strategic_bet", [])
        options.append({
            "option_id": "strategic_growth",
            "name": "Strategic Growth",
            "description": "Invest in high-impact strategic bets for long-term positioning",
            "actions": [a["action_id"] for a in sb_actions + qw_actions[:3]],
            "action_count": len(sb_actions) + min(len(qw_actions), 3),
            "estimated_traffic_value": sum(a["impact_score"] * 15 for a in sb_actions),
            "timeline": "60-120 days",
            "growth_stage_fit": growth_stage in ("growth", "mature"),
        })

        # Option 3: Comprehensive (all stages)
        all_prioritised = sorted(scored_actions, key=lambda a: a["impact_score"], reverse=True)
        options.append({
            "option_id": "comprehensive",
            "name": "Comprehensive Overhaul",
            "description": "Execute all actions in priority order across all quadrants",
            "actions": [a["action_id"] for a in all_prioritised],
            "action_count": len(all_prioritised),
            "estimated_traffic_value": sum(a["impact_score"] * 10 for a in all_prioritised),
            "timeline": "90-180 days",
            "growth_stage_fit": True,
        })

        return options

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Strategy Engine...")

        market_intel = self.load_json("market_intelligence.json")
        synthesis = self.load_json("synthesis.json")
        query_map = self.load_json("query_map.json")

        # Merge page-specific and site-wide actions
        all_actions = (
            synthesis.get("page_specific_actions", [])
            + synthesis.get("site_wide_actions", [])
        )

        growth_stage = market_intel.get("growth_stage", "early_growth")

        # Build cross-signal index from synthesis.scored_actions (F4).
        # Maps action text → scored action dict so _score_actions() can use the
        # pre-computed cross-signal score as the gap component.
        raw_scored_actions: list[dict] = synthesis.get("scored_actions", [])
        scored_actions_index: dict[str, dict] = {}
        if raw_scored_actions:
            self.logger.info(
                f"Using {len(raw_scored_actions)} pre-scored cross-signal actions "
                "to enhance gap component in impact scoring."
            )
            for sa in raw_scored_actions:
                action_text = sa.get("action", "")
                if action_text:
                    scored_actions_index[action_text] = sa

        # Score all actions
        scored = self._score_actions(
            all_actions, market_intel, query_map,
            scored_actions_index=scored_actions_index or None,
        )

        # Generate strategic options
        options = self._generate_options(scored, growth_stage)

        # Determine recommended option based on growth stage
        strategy_option = self.config.get("_strategy_option")
        if strategy_option:
            recommended = strategy_option
        elif growth_stage in ("launch", "early_growth"):
            recommended = "quick_wins_first"
        elif growth_stage == "growth":
            recommended = "strategic_growth"
        else:
            recommended = "comprehensive"

        # LLM stub for narrative
        enriched = self._llm_analyze(
            prompt="Generate strategy narrative and option descriptions",
            evidence={
                "growth_stage": growth_stage,
                "options": [o["name"] for o in options],
                "recommended": recommended,
            }
        )

        result = {
            "agent": self.agent_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "growth_stage": growth_stage,
            "impact_effort_matrix": scored,
            "strategic_options": options,
            "recommended_option": recommended,
            "evidence_sources": [
                "market_intelligence.json",
                "synthesis.json",
                "query_map.json",
            ],
        }

        self.save_output(result)
        return result
