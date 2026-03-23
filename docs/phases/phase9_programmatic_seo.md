# Phase 9 — Programmatic SEO Generator
Plan: v2 | Steps: 30–32 | Status: ✅ Complete

## Tasks
- [x] **Step 30** — Build question cluster identifier (find missing query groups)
- [x] **Step 31** — Build template-based content generator (What is {ingredient}, Benefits, Mechanism, Research, Usage, FAQ)
- [x] **Step 32** — Output `content_generation_report.md`

## Key Files
- `generator/programmatic_generator.py`
- `reports/opportunity_reports/content_generation_report.md`
- `.seo-context/content_templates.md`
- `.seo-context/{product_slug}/{product_slug}_keywords.json` (Tier 1/2 keyword seeds)
- `.seo-context/{product_slug}/{product_slug}_content_map.json` (blog title seeds)
- `.seo-context/{product_slug}/{product_slug}_faq_prompts.json` (FAQ keyword leads)
- `.seo-context/keyword_bank.md` (fallback for non-product pages)

## Seed Resolution Logic
1. Read `content_opportunities.json` and extract all URLs with keyword gaps.
2. For each URL, call `_product_slug_for_url()` to detect product scope.
3. If a product slug is found, load seeds from the three product JSON files above (no markdown parsing).
4. If no slug is found (e.g. homepage or blog), fall back to `keyword_bank.md`.

## Notes
- Product JSON files are the primary seed source; `keyword_bank.md` is a fallback only.
- Example seeds from Diabevita: "blood sugar control powder", "berberine supplement India", blog titles from `content_map.json`, FAQ leads from `faq_prompts.json`.
