"""
Integration Test — Phase 3: Python Agents
==========================================
Step 14: Verifies that all Python specialist agents can run independently on
a minimal structured_pages.json fixture and produce valid output JSON files.

Note: E-E-A-T, SERP, and Entity analysis are handled by subagents in /seo-audit.
Entity pre-computation is handled by utils/data_prep.py.
No real LLM calls are made — the BaseAgent._llm_analyze() stub returns evidence directly.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase3_integration.py -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure project root is on sys.path so agent imports work
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.psychology_agent import PsychologyAgent
from agents.funnel_agent import FunnelAgent


# ── Fixture data ─────────────────────────────────────────────────────────────

FIXTURE_PAGES = [
    {
        "url": "https://www.ecowellonline.com/products/anti-diabetic-powder-diabevita-sugar-control",
        "page_type": "product",
        "is_competitor": False,
        "title": "Anti-Diabetic Powder Diabevita Sugar Control | Ecowell",
        "meta_description": "Clinically studied plant protein with 20g protein per serving. Third-party tested, GMP certified.",
        "headings": [
            {"level": "h1", "text": "Organic Plant Protein Powder"},
            {"level": "h2", "text": "Benefits of Plant Protein"},
            {"level": "h2", "text": "Key Ingredients"},
            {"level": "h2", "text": "Add to Cart"},
        ],
        "sections": [
            {
                "heading": "Benefits of Plant Protein",
                "content": (
                    "Our plant protein supports muscle recovery and boosts energy. "
                    "Clinically proven formula with bioavailable amino acids. "
                    "Contains leucine, isoleucine, and valine (BCAAs). "
                    "Third-party tested. GMP certified. Non-GMO. Vegan."
                ),
            },
            {
                "heading": "Key Ingredients",
                "content": (
                    "Pea protein, brown rice protein, hemp protein. "
                    "Each serving: 20g protein, 5mg leucine, bioavailability optimised."
                ),
            },
        ],
        "content": (
            "Add to cart. Free shipping on orders over ₹500. "
            "30-day money-back guarantee. Secure checkout."
        ),
        "internal_links": [],
        "schema_types": ["Product"],
    },
    {
        "url": "https://kapiva.in/blood-sugar-chronic-care/dia-free-capsules-helps-manage-sugar-levels/",
        "page_type": "product",
        "is_competitor": True,
        "title": "Dia Free Capsules | Kapiva",
        "meta_description": "Plant protein with omega-3, probiotics, and digestive enzymes.",
        "headings": [
            {"level": "h1", "text": "Best Plant Protein Powder"},
            {"level": "h2", "text": "Why Choose Us"},
            {"level": "h2", "text": "Amino Acid Profile"},
            {"level": "h2", "text": "Customer Reviews"},
            {"level": "h2", "text": "Compare Protein Powders"},
        ],
        "sections": [
            {
                "heading": "Amino Acid Profile",
                "content": (
                    "Full amino acid profile including all essential amino acids. "
                    "Omega-3, probiotics, digestive enzyme blend. "
                    "Collagen peptides for joint health."
                ),
            }
        ],
        "content": "Medically reviewed by Dr. Jane Smith, RDN. Published in Nutrition Journal 2024.",
        "internal_links": [],
        "schema_types": ["Product"],
    },
    {
        "url": "https://www.ecowellonline.com/blogs/learn/what-is-plant-protein",
        "page_type": "blog",
        "is_competitor": False,
        "title": "What is Plant Protein? | Ecowell Learn",
        "meta_description": "Learn everything about plant protein — benefits, sources, and how to choose.",
        "headings": [
            {"level": "h1", "text": "What is Plant Protein?"},
            {"level": "h2", "text": "Benefits of Plant Protein"},
            {"level": "h2", "text": "How to Choose a Plant Protein"},
        ],
        "sections": [
            {
                "heading": "Benefits of Plant Protein",
                "content": (
                    "Plant protein helps you build muscle and stay healthy naturally. "
                    "Studies show that plant protein can improve metabolic health."
                ),
            }
        ],
        "content": "Read our guide to understand plant proteins. In this article we explore all about plant-based nutrition.",
        "internal_links": [],
        "schema_types": ["Article"],
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    """Create a temporary .seo-memory dir with fixture pages."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    
    own_pages = [p for p in FIXTURE_PAGES if not p.get("is_competitor", False)]
    comp_pages = [p for p in FIXTURE_PAGES if p.get("is_competitor", False)]
    
    structured = mem / "structured_pages.json"
    structured.write_text(json.dumps(own_pages, indent=2), encoding="utf-8")
    
    competitors = mem / "competitor_cache.json"
    competitors.write_text(json.dumps({"pages": comp_pages}, indent=2), encoding="utf-8")
    
    return mem


def make_config(memory_dir: Path) -> dict:
    return {"output": {"memory_dir": str(memory_dir)}}


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestPsychologyAgent:
    def test_runs_and_produces_output(self, memory_dir: Path) -> None:
        agent = PsychologyAgent(make_config(memory_dir))
        result = agent.run()
        out_path = memory_dir / "psychology_analysis.json"

        assert out_path.exists(), "psychology_analysis.json not created"
        assert "pages" in result
        for page in result["pages"]:
            assert "psychology_score" in page
            assert "benefit_clarity" in page
            assert "cta" in page
            assert "readability" in page
            assert 0 <= page["psychology_score"] <= 10

    def test_cta_detected_on_product_page(self, memory_dir: Path) -> None:
        agent = PsychologyAgent(make_config(memory_dir))
        result = agent.run()
        product = next(p for p in result["pages"] if "products" in p["url"])
        assert product["cta"]["detected"] is True, "CTA should be detected on product page"


class TestFunnelAgent:
    def test_runs_and_produces_output(self, memory_dir: Path) -> None:
        agent = FunnelAgent(make_config(memory_dir))
        result = agent.run()
        out_path = memory_dir / "funnel_analysis.json"

        assert out_path.exists(), "funnel_analysis.json not created"
        assert "funnel_balance" in result
        assert "pages" in result
        for page in result["pages"]:
            assert page["funnel_stage"] in ("tofu", "mofu", "bofu")
            assert 0 <= page["funnel_score"] <= 10

    def test_blog_classified_as_tofu(self, memory_dir: Path) -> None:
        agent = FunnelAgent(make_config(memory_dir))
        result = agent.run()
        blog = next(p for p in result["pages"] if "blogs" in p["url"])
        assert blog["funnel_stage"] == "tofu", "Blog page should be classified as ToFu"

    def test_product_classified_as_bofu(self, memory_dir: Path) -> None:
        agent = FunnelAgent(make_config(memory_dir))
        result = agent.run()
        product = next(p for p in result["pages"] if "products" in p["url"])
        assert product["funnel_stage"] == "bofu", "Product page should be classified as BoFu"


class TestAllAgentsIntegration:
    """Step 14: All Python agents run independently on same fixture data.
    Note: EEATAgent, SERPAgent, and EntityAgent removed — handled by subagents in /seo-audit.
    Entity pre-computation is handled by utils/data_prep.py.
    """

    def test_all_agents_complete(self, memory_dir: Path) -> None:
        config = make_config(memory_dir)
        agents = [
            PsychologyAgent(config),
            FunnelAgent(config),
        ]
        expected_files = [
            "psychology_analysis.json",
            "funnel_analysis.json",
        ]

        # All agents run without raising exceptions
        for agent in agents:
            result = agent.run()
            assert isinstance(result, dict), f"{agent.agent_name} must return a dict"

        # All output files exist and are valid JSON
        for fname in expected_files:
            fpath = memory_dir / fname
            assert fpath.exists(), f"Missing output: {fname}"
            with open(fpath, encoding="utf-8") as f:
                data = json.load(f)
            assert isinstance(data, dict), f"{fname} must be a JSON object"
