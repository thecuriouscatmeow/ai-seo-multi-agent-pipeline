"""
Funnel Agent — Step 12
======================
Classifies each page into a funnel stage (ToFu / MoFu / BoFu) and
evaluates funnel balance across the site.

Stages:
  ToFu (Top-of-Funnel) — Awareness: blogs, guides, educational content
  MoFu (Mid-of-Funnel) — Consideration: comparison, ingredient, category pages
  BoFu (Bottom-of-Funnel) — Conversion: product pages, checkout, bundles

Input:  .seo-memory/structured_pages.json
Output: .seo-memory/funnel_analysis.json

Note: When invoked via /seo-audit, the subagent validates and adds strategic
recommendations. This Python wrapper provides backwards compatibility
for `python orchestrator.py --phase 3`.
"""

from __future__ import annotations

from collections import Counter

from agents.base_agent import BaseAgent
from utils.extractors import classify_funnel_stage, compute_funnel_score


class FunnelAgent(BaseAgent):
    agent_name = "FunnelAgent"
    output_filename = "funnel_analysis.json"

    def run(self) -> dict:
        own_pages = self.load_structured_pages()
        self.logger.info(f"Running Funnel analysis over {len(own_pages)} pages...")

        # Load brand + editorial competitors for funnel benchmarking
        comp_pages = self.load_competitor_pages_multi(["brand", "editorial"])

        results: list[dict] = []
        stage_counter = Counter()

        for page in own_pages:
            url = page.get("url", "unknown")
            stage = classify_funnel_stage(page)
            stage_counter[stage] += 1
            results.append(
                {
                    "url": url,
                    "page_type": page.get("page_type", "unknown"),
                    "funnel_stage": stage,
                }
            )

        total = len(own_pages)
        stage_pcts = {
            stage: round(stage_counter[stage] / max(total, 1) * 100, 1)
            for stage in ("tofu", "mofu", "bofu")
        }

        page_results: list[dict] = []
        for r in results:
            score = compute_funnel_score(r["funnel_stage"], stage_counter, total)
            page_results.append({**r, "funnel_score": score})

        funnel_gaps: list[str] = []
        if stage_pcts.get("tofu", 0) < 15:
            funnel_gaps.append(
                "Very low ToFu content (<15%): add educational blog posts and guides to build awareness."
            )
        if stage_pcts.get("mofu", 0) < 10:
            funnel_gaps.append(
                "Very low MoFu content (<10%): add ingredient pages, comparison guides, and FAQ pages."
            )
        if stage_pcts.get("bofu", 0) > 75:
            funnel_gaps.append(
                "Site is heavily BoFu (>75% product/conversion pages): risk of low organic reach at awareness stage."
            )

        # Compute competitor funnel distribution for benchmarking
        comp_stage_counter = Counter()
        for cp in comp_pages:
            comp_stage_counter[classify_funnel_stage(cp)] += 1
        comp_total = len(comp_pages)
        comp_stage_pcts = {
            stage: round(comp_stage_counter[stage] / max(comp_total, 1) * 100, 1)
            for stage in ("tofu", "mofu", "bofu")
        } if comp_total > 0 else None

        output = {
            "agent": self.agent_name,
            "total_pages": total,
            "funnel_balance": {
                "tofu": {"count": stage_counter["tofu"], "pct": stage_pcts["tofu"]},
                "mofu": {"count": stage_counter["mofu"], "pct": stage_pcts["mofu"]},
                "bofu": {"count": stage_counter["bofu"], "pct": stage_pcts["bofu"]},
            },
            "competitor_funnel_balance": {
                "tofu_pct": comp_stage_pcts["tofu"] if comp_stage_pcts else None,
                "mofu_pct": comp_stage_pcts["mofu"] if comp_stage_pcts else None,
                "bofu_pct": comp_stage_pcts["bofu"] if comp_stage_pcts else None,
                "competitor_count": comp_total,
                "competitor_types": ["brand", "editorial"],
            },
            "ideal_balance": {"tofu": "~40%", "mofu": "~30%", "bofu": "~30%"},
            "funnel_gaps": funnel_gaps,
            "pages": page_results,
        }

        self.save_output(output)
        return output
