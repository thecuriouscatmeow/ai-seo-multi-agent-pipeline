"""
Test Phase 5 — Synthesis Agent
==============================
Verifies that the SynthesisAgent correctly merges data from all previous phases
and outputs actionable recommendations with evidence citations.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase5_synthesis.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path so agent imports work
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.synthesis_agent import SynthesisAgent

# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_EEAT = {
    "pages": [
        {
            "url": "https://example.com/product",
            "page_type": "product",
            "gaps": ["Missing Author Credibility"]
        }
    ]
}

FIXTURE_SERP = {
    "pages": [
        {
            "url": "https://example.com/product",
            "page_type": "product",
            "missing_keywords": ["protein powder", "vegan"],
            "missing_sections": ["Amino Acid Profile"]
        }
    ]
}

FIXTURE_ENTITY = {
    "pages": [
        {
            "url": "https://example.com/product",
            "page_type": "product",
            "entity_gaps": ["collagen", "magnesium"]
        }
    ]
}

FIXTURE_PSYCHOLOGY = {
    "pages": [
        {
            "url": "https://example.com/product",
            "page_type": "product",
            "cta": {"detected": False}
        }
    ]
}

FIXTURE_OPPORTUNITIES = {
    "ingredient_opportunities": [
        {"entity": "ashwagandha", "priority": "high", "reason": "Competitor gap"}
    ],
    "structural_opportunities": [
        {"type": "comparison_pages", "opportunity": "Product Comparison Guides (X vs Y)", "evidence": "Competitors use 'vs'"}
    ]
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    """Create a temporary .seo-memory dir with fixture files."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()

    (mem / "eat_analysis.json").write_text(json.dumps(FIXTURE_EEAT), encoding="utf-8")
    (mem / "serp_analysis.json").write_text(json.dumps(FIXTURE_SERP), encoding="utf-8")
    (mem / "entity_gaps.json").write_text(json.dumps(FIXTURE_ENTITY), encoding="utf-8")
    (mem / "psychology_analysis.json").write_text(json.dumps(FIXTURE_PSYCHOLOGY), encoding="utf-8")
    (mem / "funnel_analysis.json").write_text(json.dumps({"pages": []}), encoding="utf-8")
    (mem / "content_opportunities.json").write_text(json.dumps(FIXTURE_OPPORTUNITIES), encoding="utf-8")

    return mem

def make_config(memory_dir: Path) -> dict:
    return {"output": {"memory_dir": str(memory_dir)}}

# ── Tests ────────────────────────────────────────────────────────────────────

class TestSynthesisAgent:
    def test_runs_and_produces_output(self, memory_dir: Path) -> None:
        agent = SynthesisAgent(make_config(memory_dir))
        result = agent.run()
        out_path = memory_dir / "synthesis.json"

        assert out_path.exists(), "synthesis.json not created"
        assert result["agent"] == "SynthesisAgent"
        assert "page_specific_actions" in result
        assert "site_wide_actions" in result
        assert "page_summaries" in result

    def test_synthesizes_page_actions(self, memory_dir: Path) -> None:
        agent = SynthesisAgent(make_config(memory_dir))
        result = agent.run()

        actions = result["page_specific_actions"]
        assert len(actions) == 5 # 1 EEAT + 1 SERP Keyword + 1 SERP Section + 1 Entity + 1 Psychology
        
        # Verify evidence citations exist for all actions
        for action in actions:
            assert "evidence" in action
            assert len(action["evidence"]) > 0
            assert "target_url" in action

    def test_synthesizes_site_wide_actions(self, memory_dir: Path) -> None:
        agent = SynthesisAgent(make_config(memory_dir))
        result = agent.run()

        actions = result["site_wide_actions"]
        assert len(actions) == 2 # 1 Ingredient + 1 Structural

        for action in actions:
            assert "evidence" in action
            assert len(action["evidence"]) > 0
            assert action["target_type"] in ["new_page_or_section", "new_page_cluster"]
