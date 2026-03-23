# Phase 8 — Competitor Detection & Discovery
Plan: v2 | Steps: 27–29 | Status: ✅ Complete

## Tasks
- [x] **Step 27** — Build `serp_service.py` using Google Search API (100 free queries/day)
- [x] **Step 28** — Build `competitor_discovery.py` to identify new high-threat domains from keyword gaps
- [x] **Step 29** — Implement `competitor_cache.json` diffing (store previous crawl snapshots for change detection)

## Key Files
- `utils/serp_service.py`
- `agents/competitor_discovery.py`
- `agents/change_detector.py`
- `crawler/competitor_crawler.py`
- `.seo-memory/discovered_competitors.json`
- `.seo-memory/competitor_changes.json`

## Key Files
- `crawler/competitor_crawler.py` (extended)
- `.seo-memory/competitor_cache.json`
- `reports/competitor_reports/`

## Notes
- Depends on Phase 1 crawler being stable.
- Can be developed in parallel with Phases 4–6 if desired.
