"""
Report Compiler — Phase 6
=========================
Transforms synthesis findings into formatted Markdown reports.
Outputs to:
  - reports/product_reports/ (individual page reports)
  - reports/opportunity_reports/ (site-wide strategy)
  - reports/competitor_reports/ (competitive landscape summary)

Input:
  - .seo-memory/synthesis.json
  - .seo-memory/site_structure.json (for titles)
"""

from __future__ import annotations

import json
from pathlib import Path
from agents.base_agent import BaseAgent


class ReportCompiler(BaseAgent):
    agent_name = "ReportCompiler"
    output_filename = "reports_manifest.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)
        self.reports_root = Path(self.config.get("output", {}).get("reports_dir", "reports"))
        if not self.reports_root.is_absolute():
             # Resolve relative to project root (CWD in most cases, or parent of agents/reporting)
             self.reports_root = Path.cwd() / self.reports_root
        
        self.product_dir = self.reports_root / "product_reports"
        self.opp_dir = self.reports_root / "opportunity_reports"
        self.comp_dir = self.reports_root / "competitor_reports"

        for d in [self.product_dir, self.opp_dir, self.comp_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def load_synthesis(self) -> dict:
        path = self._memory_dir / "synthesis.json"
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _sanitize_filename(self, url: str) -> str:
        """Convert URL to a safe filename."""
        clean = url.replace("https://", "").replace("http://", "").replace("/", "_").replace("?", "_").replace("&", "_")
        if clean.endswith("_"):
            clean = clean[:-1]
        return clean or "homepage"

    def compile_product_reports(self, synthesis: dict) -> list[str]:
        """Generate one Markdown file per analyzed page."""
        generated = []
        page_actions = {}
        
        # Group actions by URL
        for action in synthesis.get("page_specific_actions", []):
            url = action["target_url"]
            if url not in page_actions:
                page_actions[url] = []
            page_actions[url].append(action)

        # Generate reports
        for url, actions in page_actions.items():
            filename = self._sanitize_filename(url) + ".md"
            filepath = self.product_dir / filename
            
            # Find page summary info if it exists
            page_summary = next((p for p in synthesis.get("page_summaries", []) if p["url"] == url), {})
            page_type = page_summary.get("page_type", "unknown")

            # --- Template Construction ---
            lines = [
                f"# SEO Analysis Report: {url}",
                f"- **Page Type:** {page_type}",
                f"- **Total Recommendations:** {len(actions)}",
                "\n---\n",
                "## 🛠 Action Items",
                "\n"
            ]

            for i, action in enumerate(actions, 1):
                priority_emoji = "🔴" if action["priority"] == "high" else "🟡" if action["priority"] == "medium" else "🔵"
                lines.append(f"### {i}. {action['action']}")
                lines.append(f"- **Priority:** {priority_emoji} {action['priority'].upper()}")
                lines.append(f"- **Problem/Reason:** {action['reason']}")
                lines.append("- **Evidence:**")
                for e in action.get("evidence", []):
                    lines.append(f"  - {e}")
                lines.append("\n")

            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            generated.append(str(filepath))
            self.logger.info(f"Generated product report: {filename}")

        return generated

    def compile_strategy_report(self, synthesis: dict) -> str:
        """Generate a site-wide strategy and opportunities report."""
        filepath = self.opp_dir / "site_strategy_and_opportunities.md"
        actions = synthesis.get("site_wide_actions", [])
        
        lines = [
            "# Site-Wide SEO Strategy & Content Opportunities",
            f"- **Total Opportunities Found:** {len(actions)}",
            "\n---\n",
            "## 🚀 Content Gaps & New Targets",
            "\n"
        ]

        # Group by target type
        by_type = {}
        for action in actions:
            ttype = action["target_type"]
            if ttype not in by_type:
                by_type[ttype] = []
            by_type[ttype].append(action)

        for ttype, type_actions in by_type.items():
            title = ttype.replace("_", " ").title()
            lines.append(f"### {title}")
            for act in type_actions:
                priority_emoji = "🔴" if act["priority"] == "high" else "🟡" if act["priority"] == "medium" else "🔵"
                lines.append(f"#### {act['action']}")
                lines.append(f"- **Priority:** {priority_emoji} {act['priority'].upper()}")
                lines.append(f"- **Reason:** {act['reason']}")
                lines.append("- **Evidence:**")
                for e in act.get("evidence", []):
                    lines.append(f"  - {e}")
                lines.append("\n")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        
        self.logger.info("Generated strategy report: site_strategy_and_opportunities.md")
        return str(filepath)

    def compile_competitor_landscape(self) -> str:
        """Generate a report summarizing the competitive landscape."""
        filepath = self.comp_dir / "competitive_landscape_summary.md"
        
        # Build a flat list of all competitors (brand + product) for the report
        brand_comps = self.config.get("brand_competitors", [])
        product_comps = [
            {**c, "_product_slug": pg.get("product_slug")}
            for pg in self.config.get("product_competitors", [])
            for c in pg.get("competitors", [])
        ]
        competitors = brand_comps + product_comps

        lines = [
            "# Competitive Landscape Summary",
            f"- **Brand Competitors:** {len(brand_comps)}",
            f"- **Product Competitors:** {len(product_comps)}",
            "\n---\n",
            "## 🏢 Competitor Targets",
            "\n"
        ]

        for comp in brand_comps:
            lines.append(f"- **{comp['name']}** *(brand)*")
            lines.append(f"  - URL: {comp.get('base_url', 'N/A')}")

        for comp in product_comps:
            lines.append(f"- **{comp['name']}** *(product — {comp.get('_product_slug', '?')})*")
            lines.append(f"  - URL: {comp.get('base_url', 'N/A')}")
            # We could add more here if we had competitor-specific scores
            lines.append("\n")

        # Summarize common competitor strengths (from content_opportunities)
        opp_path = self._memory_dir / "content_opportunities.json"
        if opp_path.exists():
            with open(opp_path, "r", encoding="utf-8") as f:
                opp_data = json.load(f)
            
            lines.append("## 🏆 Common Competitor Themes (Content Gaps)")
            lines.append("The following topics are frequently covered by your competitors but are missing from your site:")
            for opp in opp_data.get("ingredient_opportunities", [])[:10]:
                 lines.append(f"- **{opp['entity']}**: {opp['reason']}")
            lines.append("\n")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        
        self.logger.info("Generated competitor report: competitive_landscape_summary.md")
        return str(filepath)

    def run(self) -> dict:
        self.logger.info("Running Report Compiler...")
        synthesis = self.load_synthesis()
        if not synthesis:
            self.logger.error("No synthesis data found. Run Phase 5 first.")
            return {"error": "No synthesis data"}

        product_reports = self.compile_product_reports(synthesis)
        strategy_report = self.compile_strategy_report(synthesis)
        competitor_report = self.compile_competitor_landscape()

        result = {
            "agent": self.agent_name,
            "generated_reports": {
                "product_reports": product_reports,
                "strategy_report": strategy_report,
                "competitor_report": competitor_report
            }
        }
        self.save_output(result)
        return result
