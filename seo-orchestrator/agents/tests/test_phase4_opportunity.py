"""
Test Phase 4 — Opportunity Detection
====================================
Verifies that OpportunityDetector correctly identifies gaps between
site and competitor data.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase4_opportunity.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path so agent imports work
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.opportunity_detector import OpportunityDetector


# ── Fixture data ─────────────────────────────────────────────────────────────

FIXTURE_OWN_PAGES = [
    {
        "url": "https://www.ecowellonline.com/products/anti-diabetic-powder",
        "page_type": "product",
        "source": "site",
        "title": "Anti-Diabetic Powder | Ecowell",
        "headings": {"h1": ["Organic Plant Protein Powder"]},
    }
]

FIXTURE_COMPETITOR_PAGES = [
    {
        "url": "https://kapiva.in/dia-free-juice",
        "source": "competitor",
        "title": "Dia Free Juice vs Capsules | Comparison",
        "headings": {"h1": ["Best Plant Protein Powder"]},
    }
]

FIXTURE_ENTITY_GAPS = {
    "agent": "EntityAgent",
    "competitor_entity_pool": {
        "ashwagandha": 10,
        "turmeric": 8,
        "collagen": 2  # Low priority
    },
    "pages": [
        {
            "url": "https://www.ecowellonline.com/products/anti-diabetic-powder",
            "entities_found": ["collagen"]
        }
    ]
}

FIXTURE_SERP_ANALYSIS = {
    "agent": "SERPAgent",
    "pages": [
        {
            "url": "https://www.ecowellonline.com/products/anti-diabetic-powder",
            "page_type": "product",
            "missing_keywords": ["blood sugar management", "ayurvedic insulin support"]
        }
    ]
}


@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    """Create a temporary .seo-memory dir with fixture files."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    
    # Write all required input files
    (mem / "structured_pages.json").write_text(json.dumps(FIXTURE_OWN_PAGES), encoding="utf-8")
    (mem / "competitor_cache.json").write_text(json.dumps({"pages": FIXTURE_COMPETITOR_PAGES}), encoding="utf-8")
    (mem / "entity_gaps.json").write_text(json.dumps(FIXTURE_ENTITY_GAPS), encoding="utf-8")
    (mem / "serp_analysis.json").write_text(json.dumps(FIXTURE_SERP_ANALYSIS), encoding="utf-8")
    
    return mem


def make_config(memory_dir: Path) -> dict:
    return {"output": {"memory_dir": str(memory_dir)}}


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestOpportunityDetector:
    def test_runs_and_produces_output(self, memory_dir: Path) -> None:
        agent = OpportunityDetector(make_config(memory_dir))
        result = agent.run()
        out_path = memory_dir / "content_opportunities.json"

        assert out_path.exists(), "content_opportunities.json not created"
        assert result["agent"] == "OpportunityDetector"
        assert "ingredient_opportunities" in result
        assert "structural_opportunities" in result
        assert "keyword_optimization_gaps" in result

    def test_identifies_ingredient_gaps(self, memory_dir: Path) -> None:
        agent = OpportunityDetector(make_config(memory_dir))
        result = agent.run()
        
        # Ashwagandha and Turmeric should be identified as gaps (high priority)
        # Collagen should NOT be a gap because it's in FIXTURE_OWN_PAGES entities_found
        entities = [g["entity"] for g in result["ingredient_opportunities"]]
        assert "ashwagandha" in entities
        assert "turmeric" in entities
        assert "collagen" not in entities
        
        # Check priority
        ashwa_gap = next(g for g in result["ingredient_opportunities"] if g["entity"] == "ashwagandha")
        assert ashwa_gap["priority"] == "high"

    def test_identifies_structural_gaps(self, memory_dir: Path) -> None:
        agent = OpportunityDetector(make_config(memory_dir))
        result = agent.run()
        
        # Competitor has "Comparison" in title, own page does not
        structural = result["structural_opportunities"]
        assert len(structural) > 0
        assert structural[0]["type"] == "comparison_pages"

    def test_identifies_keyword_gaps(self, memory_dir: Path) -> None:
        agent = OpportunityDetector(make_config(memory_dir))
        result = agent.run()
        
        keyword_gaps = result["keyword_optimization_gaps"]
        assert len(keyword_gaps) == 1
        assert "blood sugar management" in keyword_gaps[0]["missing"]
