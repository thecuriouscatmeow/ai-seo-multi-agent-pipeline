"""
Playbook Generator — Phase 14
===============================
Converts strategy into an executable sprint playbook with task assignments,
effort estimates, dependency graphs, and resource summaries.

Input:
  - .seo-memory/strategy.json
Output:
  - .seo-memory/execution_playbook.json
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from agents.base_agent import BaseAgent
from utils.scoring import DEFAULT_EFFORT_HOURS


# ── Sprint Assignment Rules ─────────────────────────────────────────────────
SPRINT_RULES = {
    1: {"goal": "Technical foundation & trust signals", "types": {"schema_change", "page_section_add"}},
    2: {"goal": "Page optimization & content improvement", "types": {"page_rewrite", "page_section_add"}},
    3: {"goal": "Content expansion & new pages", "types": {"new_blog_post", "landing_page"}},
}

# ── Owner Classification ────────────────────────────────────────────────────
OWNER_MAP = {
    "new_blog_post": "content",
    "page_section_add": "content",
    "page_rewrite": "content",
    "schema_change": "dev",
    "landing_page": "design",
}


class PlaybookGenerator(BaseAgent):
    agent_name = "PlaybookGenerator"
    output_filename = "execution_playbook.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    def load_json(self, filename: str) -> dict:
        path = self._memory_dir / filename
        if not path.exists():
            self.logger.warning(f"{filename} not found.")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Sprint Assignment ────────────────────────────────────────────────────

    def _assign_sprint(self, action: dict) -> int:
        """Assign action to a sprint number (1-3) based on content type and quadrant."""
        content_type = action.get("content_type", "page_section_add")
        quadrant = action.get("quadrant", "fill_in")

        # Quick wins and schema changes go to sprint 1
        if quadrant == "quick_win" or content_type == "schema_change":
            return 1

        # Page rewrites and section adds go to sprint 2
        if content_type in ("page_rewrite", "page_section_add"):
            return 2

        # New content goes to sprint 3
        if content_type in ("new_blog_post", "landing_page"):
            return 3

        return 2  # default

    def _classify_owner(self, content_type: str, action_text: str) -> str:
        """Classify task owner type."""
        text = action_text.lower()
        if "expert" in text or "author" in text or "medical" in text or "credential" in text:
            return "expert"
        return OWNER_MAP.get(content_type, "content")

    def _estimate_hours(self, content_type: str) -> int:
        """Estimate effort hours for a content type."""
        return DEFAULT_EFFORT_HOURS.get(content_type, 4)

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Playbook Generator...")

        strategy = self.load_json("strategy.json")
        if not strategy:
            self.logger.error("No strategy data found. Run Phase 12 first.")
            return {"error": "No strategy data"}

        recommended = strategy.get("recommended_option", "quick_wins_first")
        all_actions = strategy.get("impact_effort_matrix", [])

        # Find recommended option's action IDs
        options = strategy.get("strategic_options", [])
        selected_option = next(
            (o for o in options if o["option_id"] == recommended),
            options[0] if options else {"actions": []},
        )
        selected_ids = set(selected_option.get("actions", []))

        # Filter and sort actions: quadrant priority (quick_win first), then effort (lowest first)
        quadrant_order = {"quick_win": 0, "fill_in": 1, "strategic_bet": 2, "deprioritize": 3}
        relevant_actions = [a for a in all_actions if a["action_id"] in selected_ids] if selected_ids else all_actions
        relevant_actions.sort(key=lambda a: (quadrant_order.get(a.get("quadrant", ""), 3), a.get("effort_score", 5)))

        strategy_config = self.config.get("strategy", {})
        sprint_duration = strategy_config.get("sprint_duration_days", 30)
        max_sprints = strategy_config.get("max_sprints", 3)

        # Build sprints
        sprints: dict[int, list[dict]] = {i: [] for i in range(1, max_sprints + 1)}

        for action in relevant_actions:
            sprint_num = self._assign_sprint(action)
            sprint_num = min(sprint_num, max_sprints)
            content_type = action.get("content_type", "page_section_add")
            owner = self._classify_owner(content_type, action.get("action", ""))
            hours = self._estimate_hours(content_type)

            task = {
                "task_id": f"task_{action['action_id']}",
                "action": action.get("action", ""),
                "source_action_id": action["action_id"],
                "quadrant": action.get("quadrant", ""),
                "owner_type": owner,
                "effort_hours": hours,
                "dependencies": [],
                "deliverable": f"Updated {content_type.replace('_', ' ')}",
                "success_criteria": f"Action completed per strategy recommendation",
            }
            sprints[sprint_num].append(task)

        # Build output sprints
        sprint_output = []
        resource_summary = {"content_hours": 0, "dev_hours": 0, "design_hours": 0, "expert_hours": 0}

        for sprint_num in range(1, max_sprints + 1):
            tasks = sprints[sprint_num]
            total_hours = sum(t["effort_hours"] for t in tasks)

            for t in tasks:
                key = f"{t['owner_type']}_hours"
                if key in resource_summary:
                    resource_summary[key] += t["effort_hours"]

            sprint_output.append({
                "sprint_number": sprint_num,
                "goal": SPRINT_RULES.get(sprint_num, {}).get("goal", f"Sprint {sprint_num}"),
                "duration_days": sprint_duration,
                "tasks": tasks,
                "total_hours": total_hours,
            })

        # LLM stub for task descriptions
        self._llm_analyze(
            prompt="Enrich task descriptions with detailed deliverables",
            evidence={"sprints": len(sprint_output), "total_tasks": sum(len(s["tasks"]) for s in sprint_output)},
        )

        result = {
            "agent": self.agent_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "recommended_strategy": recommended,
            "sprints": sprint_output,
            "resource_summary": resource_summary,
            "evidence_sources": ["strategy.json"],
        }

        self.save_output(result)
        return result
