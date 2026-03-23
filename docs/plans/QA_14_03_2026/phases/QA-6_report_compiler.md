# QA-6 — Report Compiler Validation
Layer: D (Decision & Output) | Depends on: QA-5 | Parallel with: QA-7, QA-8

## Objective
Verify reports are accurate, complete, and actionable. An executive reading these reports should get decisions, not data dumps.

## Files to Read
- `seo-orchestrator/reporting/compiler.py` — full file (202 lines):
  - `compile_product_reports()` (lines 54–100) — one .md per analyzed URL
  - `compile_strategy_report()` (lines 102–140) — site-wide opportunities
  - `compile_competitor_landscape()` (lines 142–179) — competitor summary
  - `run()` (lines 181–201) — orchestrates all three

## Files to Create/Modify
- `seo-orchestrator/tests/test_report_correctness.py` — new or enhance existing

## Tasks

### Task 6.1 — Verify Product Reports
For each URL in synthesis.json `page_specific_actions`:
- Report file exists at `reports/product_reports/{sanitized_url}.md`
- Contains all actions for that URL
- Each action has: priority emoji, reason, evidence bullets
- No actions from other URLs leaked into this report

### Task 6.2 — Verify Strategy Report
- File: `reports/opportunity_reports/site_strategy_and_opportunities.md`
- Contains all `site_wide_actions` from synthesis
- Grouped by `target_type` (new_page_or_section, new_page_cluster)
- Evidence cited for each opportunity

### Task 6.3 — Verify Competitor Landscape Report
- File: `reports/competitor_reports/competitive_landscape_summary.md`
- Lists all competitors from config
- Includes top ingredient gaps from `content_opportunities.json`
- No hallucinated data (all claims traceable to `.seo-memory/` files)

### Task 6.4 — Verify No Hallucinated Data
Cross-check every claim in reports against source JSON:
- Every "missing keyword" in report → exists in `serp_analysis.json`
- Every "entity gap" in report → exists in `entity_gaps.json`
- Every "competitor theme" → exists in `content_opportunities.json`
- **No fabricated recommendations**

### Task 6.5 — Verify URL Sanitization
Test `_sanitize_filename()`:
- `https://www.ecowellonline.com/products/xyz` → `www.ecowellonline.com_products_xyz`
- URL with query params → `?` and `&` replaced with `_`
- Empty URL → "homepage"

### Task 6.6 — Report Quality Check
Does the report answer executive questions?
- What's wrong with each page? (product reports)
- What content should we create next? (strategy report)
- Who are our competitors and what are they doing? (competitor report)
- What's the priority order? (HIGH/MEDIUM/LOW markers)

## Success Criteria
- [ ] Every URL with actions has a product report
- [ ] Strategy report contains all site-wide opportunities
- [ ] Competitor report lists all configured competitors
- [ ] Zero hallucinated claims (all traceable to source data)
- [ ] Reports are readable and decision-oriented
- [ ] File naming handles edge cases (special chars, empty URLs)
