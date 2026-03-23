# Phase 6 — Report Compiler
Plan: v2 | Steps: 21–23 | Status: ✅ Complete

## Tasks
- [x] **Step 21** — Define fixed report template (Page, Problem, Evidence, Recommendation, Priority)
- [x] **Step 22** — Build report compiler → `/reports/product_reports/*.md`
- [x] **Step 23** — Generate competitor_reports and opportunity_reports

## Key Files
- `reporting/compiler.py`
- `reports/product_reports/`
- `reports/competitor_reports/`
- `reports/opportunity_reports/`

## Notes
- Template is rigid by design: every report section must be filled or explicitly marked N/A.
- Reads `synthesis.json` as primary input.
