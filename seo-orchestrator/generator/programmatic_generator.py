"""
Programmatic SEO Generator — Phase 9
====================================
Identifies high-value question clusters and generates draft content based on
product-specific keyword context and brand guidelines.

Input (product-specific, loaded per product slug):
  - .seo-context/{slug}/{slug}_keywords.json       → keyword seeds (tier1 + tier2)
  - .seo-context/{slug}/{slug}_faq_prompts.json    → FAQ prompt clusters
  - .seo-context/{slug}/{slug}_content_map.json    → blog post priorities
  Fallback for products without a dedicated folder:
  - .seo-context/keyword_bank.md
  Always loaded:
  - .seo-context/content_templates.md
  - .seo-context/brand_strategy.md
  - .seo-memory/content_opportunities.json
Output:
  - .seo-memory/programmatic_content.json
  - reports/opportunity_reports/content_generation_report.md
"""

from __future__ import annotations

import json
from pathlib import Path
from agents.base_agent import BaseAgent
from utils.llm_client import LLMClient


class ProgrammaticGenerator(BaseAgent):
    agent_name = "ProgrammaticGenerator"
    output_filename = "programmatic_content.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)
        self.llm = LLMClient()
        # _context_dir is set by BaseAgent.__init__ from config["output"]["context_dir"]

    def _read_context_text(self, filename: str) -> str:
        """Read a plain-text context file from the root context directory."""
        path = self._context_dir / filename
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def _extract_seeds_from_product_json(self, product_slug: str) -> list[str]:
        """
        Load keyword seeds from the product's keywords JSON (tier1 + tier2).
        Also pulls priority blog post titles from the content map.
        Returns a deduplicated list of topic strings.
        """
        seeds: list[str] = []

        # Tier 1 + Tier 2 keywords → use as content topic seeds
        kw_data = self.load_product_context_json(product_slug, f"{product_slug}_keywords.json")
        for kw_entry in kw_data.get("tier1", []) + kw_data.get("tier2", []):
            kw = kw_entry.get("keyword", "").strip()
            if kw:
                seeds.append(kw)

        # Priority blog posts from content map → high-value content to generate
        content_map = self.load_product_context_json(product_slug, f"{product_slug}_content_map.json")
        for post in content_map.get("blog_posts", {}).get("posts", []):
            title = post.get("title", "").strip()
            if title:
                seeds.append(title)

        # Ingredient pages target keywords — high-priority ToFu/MoFu content seeds
        for page in content_map.get("ingredient_pages", {}).get("pages", []):
            for kw in page.get("target_keywords", []):
                kw = kw.strip()
                if kw:
                    seeds.append(kw)

        # FAQ prompt topics from AI-search clusters
        faq_data = self.load_product_context_json(product_slug, f"{product_slug}_faq_prompts.json")
        for cluster in faq_data.values():
            if not isinstance(cluster, dict):
                continue
            for prompt_entry in cluster.get("prompts", []):
                kws = prompt_entry.get("target_keywords", [])
                if kws:
                    seeds.append(kws[0])  # Lead keyword of each prompt cluster

        return list(dict.fromkeys(seeds))  # deduplicate preserving order

    def _extract_seeds_from_markdown(self, bank: str) -> list[str]:
        """Fallback: parse dash-list items from keyword_bank.md."""
        return [line[2:].strip() for line in bank.splitlines() if line.startswith("- ")]

    def run(self) -> dict:
        self.logger.info("Running Programmatic SEO Generator...")

        # Load shared context (brand strategy + templates — always global)
        templates = self._read_context_text("content_templates.md")
        brand_strategy = self._read_context_text("brand_strategy.md")

        # Load opportunities to determine which products are in scope
        opp_path = self._memory_dir / "content_opportunities.json"
        opportunities: dict = {}
        if opp_path.exists():
            with open(opp_path, "r", encoding="utf-8") as f:
                opportunities = json.load(f)

        # Determine product slugs in scope from keyword_optimization_gaps URLs
        product_slugs_in_scope: list[str] = []
        for gap in opportunities.get("keyword_optimization_gaps", []):
            url = gap.get("url", "")
            slug = self._product_slug_for_url(url)
            if slug and slug not in product_slugs_in_scope:
                product_slugs_in_scope.append(slug)

        # Collect seeds — product-specific JSON first, markdown fallback
        all_seeds: list[str] = []

        if product_slugs_in_scope:
            for slug in product_slugs_in_scope:
                product_seeds = self._extract_seeds_from_product_json(slug)
                self.logger.info(f"  {slug}: {len(product_seeds)} seeds from product JSON context")
                all_seeds.extend(product_seeds)
        else:
            # No product URLs in opportunities — fall back to generic keyword_bank.md
            self.logger.info("  No product URLs detected — falling back to keyword_bank.md")
            bank = self._read_context_text("keyword_bank.md")
            all_seeds = self._extract_seeds_from_markdown(bank)

        # Also pull ingredient opportunities from entity agent output
        for opp in opportunities.get("ingredient_opportunities", []):
            entity = opp.get("entity", "").strip()
            if entity and entity not in all_seeds:
                all_seeds.append(entity)

        all_seeds = list(dict.fromkeys(all_seeds))  # deduplicate
        self.logger.info(f"Identified {len(all_seeds)} potential topic seeds.")

        if not all_seeds:
            return {"status": "no_seeds_found"}

        # Generate drafts for top 3 topics
        topics = all_seeds[:3]
        drafts = []
        for topic in topics:
            self.logger.info(f"Generating content draft for: {topic}")
            draft = self._generate_draft(topic, templates, brand_strategy)
            drafts.append(draft)

        result = {
            "agent": self.agent_name,
            "products_in_scope": product_slugs_in_scope,
            "summary": {
                "total_topics_identified": len(all_seeds),
                "drafts_generated": len(drafts),
            },
            "drafts": drafts,
        }

        self.save_output(result)
        self._generate_markdown_report(result)
        return result

    def _generate_draft(self, topic: str, templates: str, brand_strategy: str) -> dict:
        """Use LLM to generate a draft; fallback to heuristic if LLM fails/missing."""
        system_instr = (
            "You are an expert SEO Content Strategist. Your goal is to draft high-quality content outlines "
            "and summaries for an e-commerce supplement brand called 'Ecowell'."
        )
        
        prompt = f"""
        ### Topic: {topic}
        ### Brand Strategy:
        {brand_strategy}
        ### Templates available:
        {templates}
        ### Task:
        Select the most appropriate template and generate a structured draft.
        Return the result ONLY as a JSON object with keys: 
        "title", "meta_description", "outline", "faq", "chosen_template".
        """
        
        draft = self.llm.generate_json(prompt, system_instr)
        
        # Heuristic Fallback if LLM returned empty or error
        if not draft or "error" in draft or not draft.get("title"):
             self.logger.info(f"  Using heuristic fallback for topic: {topic}")
             draft = self._heuristic_draft(topic)
             
        draft["topic"] = topic
        return draft

    def _heuristic_draft(self, topic: str) -> dict:
        """Simple template-based fallback when LLM is unavailable."""
        return {
            "title": f"The Ultimate Guide to {topic.title()} for Health",
            "meta_description": f"Discover the science-backed benefits of {topic} for blood sugar, metabolic health, and long-term wellness. An Ecowell evidence-first guide.",
            "chosen_template": "Ingredient Deep-Dive",
            "outline": [
                f"What is {topic.title()}?",
                f"Top 3 Health Benefits of {topic.title()}",
                f"How {topic.title()} Supports Metabolic Balance",
                f"Dosage and Scientific Research Summary",
                "Conclusion: Integrating it into your wellness routine"
            ],
            "faq": [
                {"q": f"Is {topic} safe for everyone?", "a": "Consult a healthcare professional before use."},
                {"q": f"When is the best time to take {topic}?", "a": "Typically with meals to maximize absorption."},
                {"q": f"How long until I see results with {topic}?", "a": "Consistent use for 4-8 weeks is recommended."}
            ]
        }

    def _generate_markdown_report(self, result: dict) -> None:
        """Create the final content generation report."""
        report_dir = Path.cwd() / "reports" / "opportunity_reports"
        if not report_dir.exists():
            # If running from project root but 'reports' is inside seo-orchestrator/
            alt_path = Path.cwd() / "seo-orchestrator" / "reports" / "opportunity_reports"
            if alt_path.parent.parent.exists():
                 report_dir = alt_path
        
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / "content_generation_report.md"

        lines = [
            "# Content Generation Report (Phase 9)",
            f"- **Topics Identified:** {result['summary']['total_topics_identified']}",
            f"- **Drafts Generated:** {result['summary']['drafts_generated']}",
            "\n---\n"
        ]

        for draft in result["drafts"]:
            lines.append(f"## 📄 {draft.get('title', draft.get('topic'))}")
            lines.append(f"- **Topic:** {draft.get('topic')}")
            lines.append(f"- **Template:** {draft.get('chosen_template')}")
            lines.append(f"- **Meta Description:** {draft.get('meta_description')}")
            lines.append("\n### Outline")
            
            outline = draft.get("outline")
            if isinstance(outline, list):
                 for item in outline:
                      lines.append(f"- {item}")
            elif isinstance(outline, dict):
                 for k, v in outline.items():
                      lines.append(f"- **{k}:** {v}")
            else:
                 lines.append(str(outline))

            lines.append("\n### FAQ")
            faq = draft.get("faq")
            if isinstance(faq, list):
                 for item in faq:
                      if isinstance(item, dict):
                           q = item.get("question", item.get("q"))
                           a = item.get("answer", item.get("a"))
                           lines.append(f"- **Q:** {q}\n  **A:** {a}")
                      else:
                           lines.append(f"- {item}")
            elif isinstance(faq, dict):
                 for q, a in faq.items():
                      lines.append(f"- **Q:** {q}\n  **A:** {a}")

            lines.append("\n---\n")

        report_path.write_text("\n".join(lines), encoding="utf-8")
        self.logger.info(f"✅ Report generated → {report_path}")
