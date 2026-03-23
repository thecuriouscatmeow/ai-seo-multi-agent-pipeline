"""
Executive Report Compiler — Phase 13
=====================================
Generates executive-level strategic reports from intelligence outputs.

Output:
  - reports/executive/state_report.md
  - reports/executive/opportunity_report.md
  - reports/executive/strategy_report.md
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from agents.base_agent import BaseAgent


class ExecutiveReportCompiler(BaseAgent):
    agent_name = "ExecutiveReportCompiler"
    output_filename = "executive_reports_manifest.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)
        reports_dir = self.config.get("output", {}).get("executive_reports_dir", "reports/executive")
        self._exec_dir = Path(reports_dir)
        if not self._exec_dir.is_absolute():
            self._exec_dir = Path(__file__).parent.parent / self._exec_dir
        self._exec_dir.mkdir(parents=True, exist_ok=True)

    def load_json(self, filename: str) -> dict:
        path = self._memory_dir / filename
        if not path.exists():
            self.logger.warning(f"{filename} not found.")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── State Report ─────────────────────────────────────────────────────────

    def _compile_state_report(
        self,
        market_intel: dict,
        pages: list[dict],
    ) -> str:
        """Generate state_report.md — executive summary of current SEO state."""
        scorecard = market_intel.get("site_scorecard", {})
        growth_stage = market_intel.get("growth_stage", "unknown")
        competitive = market_intel.get("competitive_positioning", [])
        product_dives = market_intel.get("product_deep_dives", [])

        lines = [
            "# SEO State of the Union",
            f"*Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}*",
            "",
            "## Executive Summary",
            "",
            f"The site is in the **{growth_stage}** growth stage. "
            f"Average E-E-A-T score is **{scorecard.get('avg_eat_score', 'N/A')}**/10 "
            f"with **{scorecard.get('page_count', 0)}** indexed pages.",
            "",
            "## Site Scorecard",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| E-E-A-T Score | {scorecard.get('avg_eat_score', 'N/A')}/10 |",
            f"| SERP Coverage | {scorecard.get('avg_serp_coverage_score', 'N/A')}/10 |",
            f"| Page Count | {scorecard.get('page_count', 0)} |",
            f"| Expert Mentions | {scorecard.get('expert_count', 0)} |",
            f"| Citation Count | {scorecard.get('citation_count', 0)} |",
            f"| Growth Stage | {growth_stage} |",
            "",
            "## Funnel Balance",
            "",
        ]

        funnel = scorecard.get("funnel_balance", {})
        for stage in ("tofu", "mofu", "bofu"):
            data = funnel.get(stage, {})
            pct = data.get("pct", 0)
            count = data.get("count", 0)
            lines.append(f"- **{stage.upper()}**: {count} pages ({pct}%)")

        lines += [
            "",
            "## Competitive Positioning",
            "",
            "| Product | Entity Dominance | Competitors |",
            "|---------|-----------------|-------------|",
        ]
        for cp in competitive:
            lines.append(
                f"| {cp.get('product_slug', '')} | "
                f"{cp.get('entity_dominance', 0):.1%} | "
                f"{cp.get('competitor_count', 0)} |"
            )

        if product_dives:
            lines += ["", "## Product Deep Dives", ""]
            for pd in product_dives:
                lines.append(f"### {pd.get('product_slug', 'Unknown')}")
                lines.append(f"- Actions identified: {pd.get('action_count', 0)}")
                for a in pd.get("top_actions", []):
                    lines.append(f"  - {a}")
                lines.append("")

        content = "\n".join(lines)
        path = self._exec_dir / "state_report.md"
        path.write_text(content, encoding="utf-8")
        self.logger.info(f"Generated state_report.md → {path}")
        return str(path)

    # ── Opportunity Report ───────────────────────────────────────────────────

    def _compile_opportunity_report(
        self,
        query_map: dict,
        market_intel: dict,
    ) -> str:
        """Generate opportunity_report.md — query universe and cluster gaps."""
        clusters = query_map.get("clusters", [])
        uncovered = query_map.get("uncovered_territories", [])
        traffic_values = market_intel.get("traffic_value_analysis", [])

        lines = [
            "# SEO Opportunity Report",
            f"*Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}*",
            "",
            "## Query Universe Overview",
            "",
            f"- **Total Seeds:** {query_map.get('total_seeds', 0)}",
            f"- **Total Queries:** {query_map.get('total_queries', 0)}",
            f"- **Clusters:** {len(clusters)}",
            f"- **Uncovered Territories:** {len(uncovered)}",
            "",
            "## Cluster Opportunities (by estimated value)",
            "",
            "| Cluster | Queries | Intent | Est. Monthly Value |",
            "|---------|---------|--------|--------------------|",
        ]

        for tv in traffic_values[:15]:
            lines.append(
                f"| {tv.get('cluster_name', '')} | "
                f"{tv.get('query_count', 0)} | "
                f"{tv.get('primary_intent', '')} | "
                f"${tv.get('estimated_monthly_value', 0):.2f} |"
            )

        if uncovered:
            lines += [
                "",
                "## Uncovered Territories",
                "",
                "Queries with low demand signals that may represent untapped opportunities:",
                "",
            ]
            if isinstance(uncovered, dict):
                flat = []
                for v in uncovered.values():
                    if isinstance(v, list):
                        flat.extend(v)
                uncovered_list = flat
            else:
                uncovered_list = uncovered
            for territory in uncovered_list[:20]:
                if isinstance(territory, dict):
                    lines.append(f"- {territory.get('query', territory.get('territory', str(territory)))}")
                else:
                    lines.append(f"- {territory}")

        # Question graph
        question_graph = query_map.get("question_graph", [])
        if question_graph:
            lines += ["", "## Question Graph", ""]
            for entry in question_graph[:10]:
                lines.append(f"**{entry.get('parent', '')}**")
                for child in entry.get("children", []):
                    lines.append(f"  - {child}")
                lines.append("")

        content = "\n".join(lines)
        path = self._exec_dir / "opportunity_report.md"
        path.write_text(content, encoding="utf-8")
        self.logger.info(f"Generated opportunity_report.md → {path}")
        return str(path)

    # ── Strategy Report ──────────────────────────────────────────────────────

    def _compile_strategy_report(
        self,
        strategy: dict,
    ) -> str:
        """Generate strategy_report.md — recommended strategy and roadmap."""
        recommended = strategy.get("recommended_option", "")
        options = strategy.get("strategic_options", [])
        matrix = strategy.get("impact_effort_matrix", [])
        growth_stage = strategy.get("growth_stage", "unknown")

        lines = [
            "# SEO Strategy Report",
            f"*Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}*",
            "",
            "## Recommended Strategy",
            "",
            f"**Growth Stage:** {growth_stage}",
            f"**Recommended Option:** `{recommended}`",
            "",
        ]

        # Recommended option details
        rec_option = next((o for o in options if o["option_id"] == recommended), None)
        if rec_option:
            lines += [
                f"### {rec_option.get('name', '')}",
                "",
                rec_option.get("description", ""),
                "",
                f"- **Actions:** {rec_option.get('action_count', 0)}",
                f"- **Timeline:** {rec_option.get('timeline', '')}",
                f"- **Estimated Traffic Value:** ${rec_option.get('estimated_traffic_value', 0):.0f}",
                "",
            ]

        # Impact/Effort Quadrant Summary
        quadrant_counts: dict[str, int] = {}
        for action in matrix:
            q = action.get("quadrant", "unknown")
            quadrant_counts[q] = quadrant_counts.get(q, 0) + 1

        lines += [
            "## Impact/Effort Quadrant Summary",
            "",
            "| Quadrant | Count |",
            "|----------|-------|",
        ]
        for q_name in ("quick_win", "strategic_bet", "fill_in", "deprioritize"):
            lines.append(f"| {q_name.replace('_', ' ').title()} | {quadrant_counts.get(q_name, 0)} |")

        # 90-day roadmap (top actions)
        lines += [
            "",
            "## 90-Day Roadmap",
            "",
            "### Month 1: Quick Wins",
            "",
        ]
        qw = [a for a in matrix if a.get("quadrant") == "quick_win"]
        for a in qw[:5]:
            lines.append(f"- {a.get('action', '')} (impact: {a.get('impact_score', 0):.1f})")

        lines += ["", "### Month 2-3: Strategic Bets", ""]
        sb = [a for a in matrix if a.get("quadrant") == "strategic_bet"]
        for a in sb[:5]:
            lines.append(f"- {a.get('action', '')} (impact: {a.get('impact_score', 0):.1f})")

        # Alternative options
        other_options = [o for o in options if o["option_id"] != recommended]
        if other_options:
            lines += ["", "## Alternative Options", ""]
            for opt in other_options:
                lines.append(f"### {opt.get('name', '')}")
                lines.append(f"- {opt.get('description', '')}")
                lines.append(f"- Actions: {opt.get('action_count', 0)}, Timeline: {opt.get('timeline', '')}")
                lines.append("")

        # Success metrics
        lines += [
            "## Success Metrics",
            "",
            "- E-E-A-T score improvement (target: +2 points within 90 days)",
            "- SERP coverage increase (target: +15% keyword coverage)",
            "- Organic traffic growth (target: +25% within 6 months)",
            "- Entity dominance improvement per product category",
            "",
        ]

        content = "\n".join(lines)
        path = self._exec_dir / "strategy_report.md"
        path.write_text(content, encoding="utf-8")
        self.logger.info(f"Generated strategy_report.md → {path}")
        return str(path)

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        self.logger.info("Running Executive Report Compiler...")

        market_intel = self.load_json("market_intelligence.json")
        query_map = self.load_json("query_map.json")
        strategy = self.load_json("strategy.json")
        pages = []
        if (self._memory_dir / "structured_pages.json").exists():
            pages = self.load_structured_pages()

        # LLM stub for narrative summaries
        self._llm_analyze(
            prompt="Generate executive summary narratives",
            evidence={"growth_stage": market_intel.get("growth_stage", "")},
        )

        state_path = self._compile_state_report(market_intel, pages)
        opp_path = self._compile_opportunity_report(query_map, market_intel)
        strategy_path = self._compile_strategy_report(strategy)

        result = {
            "agent": self.agent_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "reports": {
                "state_report": state_path,
                "opportunity_report": opp_path,
                "strategy_report": strategy_path,
            },
        }

        self.save_output(result)
        return result
