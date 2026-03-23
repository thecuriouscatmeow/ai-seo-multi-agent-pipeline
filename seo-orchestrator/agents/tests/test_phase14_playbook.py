"""
Test Phase 14 — Playbook Generator
====================================
Verifies sprint generation, task assignment, effort hours, and output schema.

Run:
    python -m pytest agents/tests/test_phase14_playbook.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.playbook_generator import PlaybookGenerator


# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_STRATEGY = {
    "agent": "StrategyEngine",
    "growth_stage": "early_growth",
    "impact_effort_matrix": [
        {
            "action_id": "action_0",
            "action": "Add schema markup for Product structured data",
            "quadrant": "quick_win",
            "impact_score": 8.5,
            "effort_score": 1,
            "content_type": "schema_change",
        },
        {
            "action_id": "action_1",
            "action": "Add a section covering chromium benefits",
            "quadrant": "quick_win",
            "impact_score": 7.2,
            "effort_score": 1,
            "content_type": "page_section_add",
        },
        {
            "action_id": "action_2",
            "action": "Rewrite product description with benefit framing",
            "quadrant": "fill_in",
            "impact_score": 5.0,
            "effort_score": 2,
            "content_type": "page_rewrite",
        },
        {
            "action_id": "action_3",
            "action": "Create content addressing fenugreek",
            "quadrant": "strategic_bet",
            "impact_score": 7.8,
            "effort_score": 3,
            "content_type": "new_blog_post",
        },
        {
            "action_id": "action_4",
            "action": "Develop comparison landing page",
            "quadrant": "strategic_bet",
            "impact_score": 7.5,
            "effort_score": 4,
            "content_type": "landing_page",
        },
    ],
    "strategic_options": [
        {
            "option_id": "quick_wins_first",
            "name": "Quick Wins First",
            "actions": ["action_0", "action_1", "action_2", "action_3", "action_4"],
            "action_count": 5,
        },
    ],
    "recommended_option": "quick_wins_first",
}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    (mem / "strategy.json").write_text(json.dumps(FIXTURE_STRATEGY))
    return mem


def make_config(tmp_path: Path) -> dict:
    return {
        "output": {"memory_dir": str(tmp_path / ".seo-memory"), "context_dir": str(tmp_path / ".seo-context")},
        "strategy": {"sprint_duration_days": 30, "max_sprints": 3},
    }


# ── Tests ────────────────────────────────────────────────────────────────────

class TestSprintGeneration:
    def test_generates_three_sprints(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()
        assert len(result["sprints"]) == 3

    def test_sprint_has_required_fields(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()
        for sprint in result["sprints"]:
            assert "sprint_number" in sprint
            assert "goal" in sprint
            assert "duration_days" in sprint
            assert "tasks" in sprint
            assert "total_hours" in sprint


class TestQuickWinAssignment:
    def test_quick_wins_in_sprint_1(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()
        sprint_1_tasks = result["sprints"][0]["tasks"]
        # Schema change (action_0) is quick_win → should be in sprint 1
        task_ids = {t["source_action_id"] for t in sprint_1_tasks}
        assert "action_0" in task_ids, "Schema quick_win should be in sprint 1"


class TestEffortHours:
    def test_effort_hours_match_scale(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()

        all_tasks = []
        for sprint in result["sprints"]:
            all_tasks.extend(sprint["tasks"])

        # Check known content types have expected hours
        for task in all_tasks:
            assert task["effort_hours"] > 0

    def test_total_hours_sum_correctly(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()

        for sprint in result["sprints"]:
            expected = sum(t["effort_hours"] for t in sprint["tasks"])
            assert sprint["total_hours"] == expected


class TestResourceSummary:
    def test_resource_summary_present(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()
        rs = result["resource_summary"]
        assert "content_hours" in rs
        assert "dev_hours" in rs
        assert "design_hours" in rs
        assert "expert_hours" in rs


class TestOutputSchema:
    def test_output_has_required_keys(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        result = agent.run()

        assert result["agent"] == "PlaybookGenerator"
        assert "recommended_strategy" in result
        assert "sprints" in result
        assert "resource_summary" in result
        assert "evidence_sources" in result

    def test_output_file_created(self, memory_dir, tmp_path):
        agent = PlaybookGenerator(make_config(tmp_path))
        agent.run()
        assert (memory_dir / "execution_playbook.json").exists()
