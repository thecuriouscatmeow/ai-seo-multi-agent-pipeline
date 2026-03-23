# Phase 1 — Crawling Layer
Plan: v2 | Steps: 1–4 | Status: ✅ Complete (2026-03-13)

## Tasks
- [x] **Step 1** — Setup project skeleton + directory architecture (`/seo-orchestrator`, `/crawler`, `/.seo-memory`, `/.seo-context`)
- [x] **Step 2** — Implement `site_crawler.py` with Crawl4AI (extract title, meta, headings, paragraphs, links, media, schema)
- [x] **Step 3** — Implement `competitor_crawler.py` (same extraction for competitor URLs)
- [x] **Step 4** — Produce output JSON files: `audit_state.json`, `tech_metrics.json`, `site_structure.json`

## Key Files
- `crawler/site_crawler.py`
- `crawler/competitor_crawler.py`
- `.seo-memory/audit_state.json`
- `.seo-memory/tech_metrics.json`
- `.seo-memory/site_structure.json`

## Definition of Done
Crawler successfully produces JSON data **without any LLM involvement**.

## Notes
- Lighthouse CLI integration for LCP, CLS, FID metrics.
- Must support async crawling via `asyncio`.
- Target: < 10 seconds per page.
