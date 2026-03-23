# Phase 4 — Opportunity Detection
Plan: v2 | Steps: 15–17 | Status: ✅ Complete

## Tasks
- [x] **Step 15** — Build content gap detection logic (compare own pages vs competitor coverage)
- [x] **Step 16** — Identify missing query clusters, ingredient pages, and comparison pages
- [x] **Step 17** — Output `content_opportunities.json`

## Key Files
- `agents/opportunity_detector.py`
- `.seo-memory/content_opportunities.json`
- `agents/tests/test_phase4_opportunity.py`

## Notes
- Correctly pulls from both `structured_pages.json` (site) and `competitor_cache.json` (competitors).
- Identifies ingredient gaps, structural (comparison/educational) gaps, and keyword optimization gaps.
- Integrated into `orchestrator.py` as Phase 4.
