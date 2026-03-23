"""
Test Phase 9 — Programmatic SEO Generator
=========================================
Verifies that the ProgrammaticGenerator correctly processes topic seeds and 
generates draft reports.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase9_generator.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from generator.programmatic_generator import ProgrammaticGenerator

# ── Fixture Data ─────────────────────────────────────────────────────────────

PRODUCT_URL = "https://www.ecowellonline.com/products/anti-diabetic-powder-diabevita-sugar-control"

FIXTURE_OPPS = {
    "keyword_optimization_gaps": [
        {"url": PRODUCT_URL, "missing": ["gymnema sylvestre", "blood sugar control"], "suggestion": "Add keywords"}
    ],
    "ingredient_opportunities": [
        {"entity": "inulin", "reason": "Competitor gap"}
    ]
}

FIXTURE_KW_JSON = {
    "tier1": [{"keyword": "blood sugar control powder"}, {"keyword": "sugar control supplement"}],
    "tier2": [{"keyword": "gymnema supplement"}],
    "long_tail_clusters": {}
}

FIXTURE_CONTENT_MAP = {
    "blog_posts": {
        "posts": [
            {"priority": 1, "title": "How to Lower Morning Blood Sugar Naturally"},
            {"priority": 2, "title": "Best Herbal Supplements for Diabetes 2025"}
        ]
    }
}

FIXTURE_FAQ_JSON = {
    "cluster_1_pain_point": {
        "prompts": [
            {"id": "P1", "target_keywords": ["prediabetes management", "fasting glucose"], "answer": "..."}
        ]
    }
}

MOCK_DRAFT = {
    "title": "Blood Sugar Control Powder Deep-Dive",
    "meta_description": "Science-backed guide to herbal blood sugar support.",
    "outline": ["Intro", "Benefits", "Dosage"],
    "faq": [{"q": "Is it safe?", "a": "Consult your doctor."}],
    "chosen_template": "Ingredient Deep-Dive"
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def workspace(tmp_path: Path) -> dict:
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    (mem / "content_opportunities.json").write_text(json.dumps(FIXTURE_OPPS))

    ctx = tmp_path / ".seo-context"
    ctx.mkdir()
    # Generic fallback files
    (ctx / "keyword_bank.md").write_text("- Berberine\n- Insulin sensitivity\n")
    (ctx / "content_templates.md").write_text("Template 1: Deep-Dive")
    (ctx / "brand_strategy.md").write_text("Evidence-first tone.")

    # Product-specific context under diabevita/
    diabevita_dir = ctx / "diabevita"
    diabevita_dir.mkdir()
    (diabevita_dir / "diabevita_keywords.json").write_text(json.dumps(FIXTURE_KW_JSON))
    (diabevita_dir / "diabevita_content_map.json").write_text(json.dumps(FIXTURE_CONTENT_MAP))
    (diabevita_dir / "diabevita_faq_prompts.json").write_text(json.dumps(FIXTURE_FAQ_JSON))

    config = {
        "site": {
            "products": [{"slug": "diabevita", "url": PRODUCT_URL}]
        },
        "output": {
            "memory_dir": str(mem),
            "context_dir": str(ctx)
        }
    }

    return {"memory": mem, "context": ctx, "config": config}

# ── Tests ────────────────────────────────────────────────────────────────────

class TestProgrammaticGenerator:
    @patch("generator.programmatic_generator.LLMClient.generate_json")
    def test_generator_uses_product_json(self, mock_llm: MagicMock, workspace: dict) -> None:
        """Generator should load seeds from product JSON, not keyword_bank.md."""
        mock_llm.return_value = MOCK_DRAFT

        generator = ProgrammaticGenerator(workspace["config"])
        result = generator.run()

        assert result["agent"] == "ProgrammaticGenerator"
        assert "diabevita" in result["products_in_scope"]
        # Seeds come from product JSON: tier1 kw + blog titles + faq + ingredient opps
        assert result["summary"]["total_topics_identified"] >= 3
        assert len(result["drafts"]) == 3
        # First topic should be a product-specific keyword or blog title, not generic bank
        first_topic = result["drafts"][0]["topic"]
        assert first_topic not in ["Berberine", "Insulin sensitivity"]

    @patch("generator.programmatic_generator.LLMClient.generate_json")
    def test_generator_fallback_to_markdown(self, mock_llm: MagicMock, workspace: dict) -> None:
        """When no product URLs in opportunities, generator falls back to keyword_bank.md."""
        mock_llm.return_value = MOCK_DRAFT

        # Opportunities with no recognisable product URL
        workspace["memory"].joinpath("content_opportunities.json").write_text(
            json.dumps({"ingredient_opportunities": [{"entity": "Berberine", "reason": "gap"}]})
        )
        generator = ProgrammaticGenerator(workspace["config"])
        result = generator.run()

        assert result["agent"] == "ProgrammaticGenerator"
        assert result["products_in_scope"] == []
        # Seeds should come from markdown bank + ingredient opp
        assert result["summary"]["total_topics_identified"] >= 1
