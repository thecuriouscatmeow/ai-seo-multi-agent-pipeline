"""
Test Phase 6 — Report Compiler
==============================
Verifies that the ReportCompiler correctly transforms synthesis.json into
Markdown reports in the reports/ directory.

Run from project root:
    source venv/bin/activate
    python -m pytest agents/tests/test_phase6_reporting.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from reporting.compiler import ReportCompiler

# ── Fixture Data ─────────────────────────────────────────────────────────────

FIXTURE_SYNTHESIS = {
  "page_specific_actions": [
    {
      "target_url": "https://example.com/product-1",
      "action": "Add E-E-A-T signal: Author bio",
      "reason": "Missing trust signal",
      "evidence": ["EEATAgent found no bio"],
      "priority": "high"
    }
  ],
  "site_wide_actions": [
    {
      "target_type": "new_page_or_section",
      "action": "Create content addressing 'berberine'",
      "reason": "Competitor gap",
      "evidence": ["OpportunityDetector found berberine on 3 competitors"],
      "priority": "medium"
    }
  ],
  "page_summaries": [
    {
      "url": "https://example.com/product-1",
      "page_type": "product"
    }
  ]
}

# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def workspace(tmp_path: Path) -> dict:
    """Create a temporary workspace with .seo-memory and reports dirs."""
    mem = tmp_path / ".seo-memory"
    mem.mkdir()
    (mem / "synthesis.json").write_text(json.dumps(FIXTURE_SYNTHESIS), encoding="utf-8")

    reports = tmp_path / "reports"
    reports.mkdir()

    return {
        "root": tmp_path,
        "memory": mem,
        "reports": reports,
        "config": {
            "output": {
                "memory_dir": str(mem),
                "reports_dir": str(reports)
            }
        }
    }

# ── Tests ────────────────────────────────────────────────────────────────────

class TestReportCompiler:
    def test_compiles_reports(self, workspace: dict) -> None:
        compiler = ReportCompiler(workspace["config"])
        result = compiler.run()

        # Check manifest
        assert "generated_reports" in result
        manifest = result["generated_reports"]
        
        # Check product report
        assert len(manifest["product_reports"]) == 1
        prod_path = Path(manifest["product_reports"][0])
        assert prod_path.exists()
        content = prod_path.read_text()
        assert "# SEO Analysis Report: https://example.com/product-1" in content
        assert "🔴 HIGH" in content
        assert "Author bio" in content

        # Check strategy report
        strat_path = Path(manifest["strategy_report"])
        assert strat_path.exists()
        strat_content = strat_path.read_text()
        assert "# Site-Wide SEO Strategy & Content Opportunities" in strat_content
        assert "berberine" in strat_content
        assert "🟡 MEDIUM" in strat_content
