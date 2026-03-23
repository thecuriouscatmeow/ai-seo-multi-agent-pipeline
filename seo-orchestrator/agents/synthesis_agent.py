"""
Synthesis Agent — Phase 5
=========================
Combines findings from all Phase 3 and Phase 4 agents.
Converts raw analysis and identified gaps into actionable recommendations.
Enforces the "evidence-citation rule" (every action must cite an explicit source).

Input:
  - .seo-memory/eat_analysis.json
  - .seo-memory/serp_analysis.json  (produced by SERP Haiku subagent via /seo-audit)
  - .seo-memory/entity_gaps.json
  - .seo-memory/psychology_analysis.json
  - .seo-memory/funnel_analysis.json
  - .seo-memory/content_opportunities.json  (may contain scored_actions from Phase 4)
Output:
  - .seo-memory/synthesis.json

Note: When invoked via /seo-audit, the real synthesis is performed by a
Claude Code Opus subagent with cross-agent reasoning and deduplication.
This Python wrapper provides backwards compatibility for
`python orchestrator.py --phase 5`.
"""

from __future__ import annotations

import json
from pathlib import Path
from agents.base_agent import BaseAgent


class SynthesisAgent(BaseAgent):
    agent_name = "SynthesisAgent"
    output_filename = "synthesis.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    def load_analysis_data(self, filename: str) -> dict:
        """Helper to load agent output safely."""
        path = self._memory_dir / filename
        if not path.exists():
            self.logger.warning(f"{filename} not found.")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Scored-actions helpers ────────────────────────────────────────────────

    def _deduplicate_scored_actions(
        self, scored_actions: list[dict]
    ) -> list[dict]:
        """
        Deduplicate scored actions by (target_url, entity/action_type key).

        Two actions are considered duplicates when they share the same
        target_url AND the same normalised entity/action label.  When
        duplicates are found, the one with the higher score is kept.

        The deduplication key is: (target_url, action_type, action_label)
        where action_label is the first token of the action string (e.g. the
        entity name extracted as the second word of "Add <entity> to …").
        """
        seen: dict[tuple, dict] = {}

        for action in scored_actions:
            target_url = action.get("target_url") or ""
            action_type = action.get("action_type", "")
            # Derive a stable entity label from the action text
            action_text = action.get("action", "")
            # For entity_add: "Add <entity> to <page>" → entity = second word
            parts = action_text.lower().split()
            entity_label = parts[1] if len(parts) >= 2 else action_text.lower()

            key = (target_url, action_type, entity_label)
            existing = seen.get(key)
            if existing is None or action.get("score", 0) > existing.get("score", 0):
                seen[key] = action

        # Preserve original descending-score order
        deduped = list(seen.values())
        deduped.sort(key=lambda a: a.get("score", 0), reverse=True)
        return deduped

    def _group_scored_actions_by_url(
        self, scored_actions: list[dict]
    ) -> dict[str, list[dict]]:
        """Group a list of scored actions by target_url."""
        grouped: dict[str, list[dict]] = {}
        for action in scored_actions:
            url = action.get("target_url") or "__site_wide__"
            grouped.setdefault(url, []).append(action)
        return grouped

    def _cross_agent_confidence_boost(
        self,
        scored_actions: list[dict],
        eat_data: dict,
        serp_data: dict,
    ) -> list[dict]:
        """
        Add a 'confidence' flag to scored actions that are corroborated by
        both E-E-A-T and SERP agents for the same URL.

        This is additive metadata only — scores are not modified.
        """
        # Build sets of URLs flagged by each agent
        eat_urls: set[str] = {
            page.get("url", "")
            for page in eat_data.get("pages", [])
            if page.get("gaps")
        }
        serp_urls: set[str] = {
            page.get("url", "")
            for page in serp_data.get("pages", [])
            if page.get("missing_keywords") or page.get("missing_sections")
        }
        both_flagged = eat_urls & serp_urls

        result: list[dict] = []
        for action in scored_actions:
            url = action.get("target_url") or ""
            if url in both_flagged:
                action = dict(action)  # shallow copy to avoid mutating caller's dict
                action["cross_agent_validated"] = True
                evidence = list(action.get("evidence", []))
                evidence.append(
                    "Cross-agent validation: both EEATAgent and SERPAgent flagged this URL"
                )
                action["evidence"] = evidence
            else:
                action = dict(action)
                action.setdefault("cross_agent_validated", False)
            result.append(action)

        return result

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Synthesis Agent to merge all findings...")

        # Load all available data
        eat_data = self.load_analysis_data("eat_analysis.json")
        serp_data = self.load_analysis_data("serp_analysis.json")
        entity_data = self.load_analysis_data("entity_gaps.json")
        psychology_data = self.load_analysis_data("psychology_analysis.json")
        funnel_data = self.load_analysis_data("funnel_analysis.json")
        opportunities_data = self.load_analysis_data("content_opportunities.json")

        actions: list[dict] = []

        # ── 1. Page-Specific Synthesis ──
        pages_dict: dict[str, dict] = {}

        def _get_page(url: str, ptype: str) -> dict:
            if url not in pages_dict:
                pages_dict[url] = {
                    "url": url,
                    "page_type": ptype,
                    "issues": [],
                    "recommendations": [],
                }
            return pages_dict[url]

        # E-E-A-T
        for page in eat_data.get("pages", []):
            url = page.get("url")
            p = _get_page(url, page.get("page_type", "unknown"))
            for gap in page.get("gaps", []):
                p["issues"].append(
                    {"type": "EEAT Gap", "detail": gap, "source": "eat_analysis.json"}
                )
                actions.append(
                    {
                        "target_url": url,
                        "action": f"Add E-E-A-T signal: {gap}",
                        "reason": "Missing trust/expertise indicator.",
                        "evidence": [f"EEATAgent found missing signal '{gap}'"],
                        "priority": (
                            "high" if "Author" in gap or "Medical" in gap else "medium"
                        ),
                    }
                )

        # SERP
        for page in serp_data.get("pages", []):
            url = page.get("url")
            p = _get_page(url, page.get("page_type", "unknown"))
            missing_kws = page.get("missing_keywords", [])
            missing_sections = page.get("missing_sections", [])

            if missing_kws:
                p["issues"].append(
                    {
                        "type": "SERP Keyword Gap",
                        "detail": f"Missing keywords: {', '.join(missing_kws[:5])}...",
                        "source": "serp_analysis.json",
                    }
                )
                actions.append(
                    {
                        "target_url": url,
                        "action": "Integrate missing SERP keywords into content.",
                        "reason": "Competitors are ranking with these terms.",
                        "evidence": [
                            f"SERPAgent identified {len(missing_kws)} missing keywords "
                            f"used by competitors (e.g. {missing_kws[0]})"
                        ],
                        "priority": "high",
                    }
                )

            if missing_sections:
                for section in missing_sections[:3]:
                    actions.append(
                        {
                            "target_url": url,
                            "action": f"Consider adding section similar to: '{section}'",
                            "reason": "Competitor heading structure gap.",
                            "evidence": [
                                f"SERPAgent identified competitor heading '{section}' "
                                "with no equivalent on our page"
                            ],
                            "priority": "medium",
                        }
                    )

        # Entity
        for page in entity_data.get("pages", []):
            url = page.get("url")
            p = _get_page(url, page.get("page_type", "unknown"))
            gaps = page.get("entity_gaps", [])
            if gaps:
                p["issues"].append(
                    {
                        "type": "Entity Gap",
                        "detail": f"Missing entities: {', '.join(gaps[:3])}",
                        "source": "entity_gaps.json",
                    }
                )
                actions.append(
                    {
                        "target_url": url,
                        "action": f"Expand content to cover entities: {', '.join(gaps[:5])}",
                        "reason": "Semantic relevance gap vs competitors.",
                        "evidence": [
                            "EntityAgent found missing health/supplement entities used by competitors"
                        ],
                        "priority": "medium",
                    }
                )

        # Psychology
        for page in psychology_data.get("pages", []):
            url = page.get("url")
            p = _get_page(url, page.get("page_type", "unknown"))
            if not page.get("cta", {}).get("detected", True):
                actions.append(
                    {
                        "target_url": url,
                        "action": "Add a clear Call to Action (CTA) above the fold.",
                        "reason": "Conversion optimization.",
                        "evidence": [
                            "PsychologyAgent detected missing CTA in the primary view area"
                        ],
                        "priority": "high",
                    }
                )

        # ── 2. Site-Wide / New Content Opportunities ──
        site_wide_actions: list[dict] = []

        # Ingredient / Topic Opportunities (legacy format)
        for opp in opportunities_data.get("ingredient_opportunities", []):
            site_wide_actions.append(
                {
                    "target_type": "new_page_or_section",
                    "action": f"Create content addressing '{opp['entity']}'",
                    "reason": opp.get("reason", "Competitor gap"),
                    "evidence": [
                        f"OpportunityDetector identified '{opp['entity']}' "
                        "as a high-frequency competitor term"
                    ],
                    "priority": opp.get("priority", "medium"),
                }
            )

        # Structural Opportunities (legacy format)
        for opp in opportunities_data.get("structural_opportunities", []):
            site_wide_actions.append(
                {
                    "target_type": "new_page_cluster",
                    "action": f"Develop {opp['opportunity']}",
                    "reason": "Structural gap in content strategy.",
                    "evidence": [
                        f"OpportunityDetector finding: {opp.get('evidence')}"
                    ],
                    "priority": "high",
                }
            )

        # ── 3. Scored actions path (F3) ───────────────────────────────────────
        raw_scored: list[dict] = opportunities_data.get("scored_actions", [])
        deduped_scored: list[dict] = []

        if raw_scored:
            self.logger.info(
                f"Processing {len(raw_scored)} pre-scored actions from content_opportunities.json"
            )
            # Deduplicate by URL + entity
            deduped_scored = self._deduplicate_scored_actions(raw_scored)
            self.logger.info(
                f"{len(deduped_scored)} actions remain after deduplication"
            )

            # Cross-agent confidence boost: flag actions whose URL is flagged
            # by both E-E-A-T and SERP agents
            deduped_scored = self._cross_agent_confidence_boost(
                deduped_scored, eat_data, serp_data
            )

            # Merge site-wide (page_create) scored actions into site_wide_actions
            for sa in deduped_scored:
                if sa.get("action_type") == "page_create" and not sa.get("target_url"):
                    site_wide_actions.append(
                        {
                            "target_type": "new_page",
                            "action": sa["action"],
                            "reason": "Cross-signal scored page creation opportunity.",
                            "evidence": sa.get("evidence", []),
                            "priority": (
                                "high"
                                if sa.get("quadrant") in ("quick_win", "strategic_bet")
                                else "medium"
                            ),
                            "cross_signal_score": sa.get("score"),
                        }
                    )
        else:
            self.logger.info(
                "No scored_actions in content_opportunities.json — using legacy synthesis only."
            )

        # ── 4. Assemble result ────────────────────────────────────────────────
        result = {
            "agent": self.agent_name,
            "summary": {
                "total_actions_identified": len(actions) + len(site_wide_actions),
                "pages_requiring_updates": len(pages_dict),
                "scored_action_count": len(deduped_scored),
            },
            "page_specific_actions": actions,
            "site_wide_actions": site_wide_actions,
            "scored_actions": deduped_scored,  # NEW: pre-scored, deduplicated
            "page_summaries": list(pages_dict.values()),
        }

        self.save_output(result)
        return result
