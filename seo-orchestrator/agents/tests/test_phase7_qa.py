"""
Test Phase 7 — QA Agent
=======================
Verifies that the QAAgent correctly identifies missing or vague evidence citations
in the synthesis.json file.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase7_qa.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.qa_agent import QAAgent

# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_SYNTHESIS_PASS = {
  "summary": {"total_actions_identified": 2},
  "page_specific_actions": [
    {
      "target_url": "https://example.com/1",
      "action": "Fix meta title",
      "evidence": ["SERP subagent identified a missing title tag"]
    }
  ],
  "site_wide_actions": [
    {
      "action": "New keyword",
      "evidence": ["OpportunityDetector found gap"]
    }
  ]
}

FIXTURE_SYNTHESIS_FAIL = {
  "summary": {"total_actions_identified": 2},
  "page_specific_actions": [
    {
      "target_url": "https://example.com/1",
      "action": "Fix meta title",
      "evidence": [] # MISSING
    }
  ],
  "site_wide_actions": [
    {
      "action": "New keyword",
      "evidence": ["I think we should do this"] # VAGUE
    }
  ]
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    return mem

def make_config(memory_dir: Path) -> dict:
    return {"output": {"memory_dir": str(memory_dir)}}

# ── Tests ────────────────────────────────────────────────────────────────────

class TestQAAgent:
    def test_qa_passes_with_valid_evidence(self, memory_dir: Path) -> None:
        (memory_dir / "synthesis.json").write_text(json.dumps(FIXTURE_SYNTHESIS_PASS))
        agent = QAAgent(make_config(memory_dir))
        result = agent.run()

        assert result["status"] == "PASSED"
        assert result["summary"]["issues_found"] == 0
        assert not result["requires_rerun"]

    def test_qa_fails_with_missing_evidence(self, memory_dir: Path) -> None:
        (memory_dir / "synthesis.json").write_text(json.dumps(FIXTURE_SYNTHESIS_FAIL))
        agent = QAAgent(make_config(memory_dir))
        result = agent.run()

        assert result["status"] == "FAILED"
        assert result["summary"]["issues_found"] == 2
        assert result["requires_rerun"]
        
        # Check specific issue types
        issue_types = [i["type"] for i in result["issues"]]
        assert "Missing Evidence" in issue_types
        assert "Vague Evidence (Site-Wide)" in issue_types
