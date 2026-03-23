# QA-1B — Competitor Crawler + SERP API Validation
Layer: A (Data Extraction) | Depends on: QA-0 | Parallel with: QA-1A

## Objective
Verify competitor crawling produces correct data and SERP service returns valid results. These are independent data sources that feed Phases 3–8.

## Files to Read
- `seo-orchestrator/crawler/competitor_crawler.py` — `crawl_competitors()` (lines 33–70), `_write_competitor_cache()` (lines 73–93)
- `seo-orchestrator/crawler/site_crawler.py` — shared `crawl_page()` and `extract_page_data()`
- `seo-orchestrator/utils/serp_service.py` — `SERPService.search()` (lines 30–68)
- `seo-orchestrator/config.yaml` — competitor URLs (lines 20–37)

## Files to Create/Modify
- `seo-orchestrator/tests/test_competitor_crawler.py` — new
- `seo-orchestrator/tests/test_serp_service.py` — new

## Tasks

### Task 1B.1 — Verify Competitor Page Extraction
For each competitor benchmark page:
1. Run `extract_page_data(url, html, source="competitor")`
2. Verify `source` field = "competitor"
3. Verify `competitor_name` and `competitor_domain` are injected (lines 60–62)
4. Compare heading counts against ground truth

### Task 1B.2 — Verify Snapshot Mechanism
Test `_write_competitor_cache()` (lines 73–93):
- First run: `competitor_cache.json` created, no `competitor_cache_prev.json`
- Second run: old cache copied to `competitor_cache_prev.json`
- Both files valid JSON with `pages[]` array

### Task 1B.3 — Verify SERP Service
Test `SERPService.search()`:
- With valid API keys: returns list of `{title, url, snippet, domain}` dicts
- Without API keys: returns empty list + logs error (line 36–37)
- With invalid query: returns empty gracefully
- Domain extraction: `_extract_domain()` handles None and malformed URLs

### Task 1B.4 — Verify `competitor_cache.json` Structure
Check that cached competitor data has all fields needed by downstream agents:
- `url`, `source`, `title`, `headings`, `paragraphs`, `schema_markup`
- `competitor_name`, `competitor_domain` injected
- Headings in dict format: `{"h1": [...], "h2": [...], ...}`

### Task 1B.5 — Robots.txt Compliance Check
- Config has `respect_robots_txt: true` (line 44) but code doesn't enforce it
- Verify whether `Crawl4AI` handles robots.txt internally
- Document finding: is this a real gap or handled by the library?

### Task 1B.6 — Rate Limiting
- Verify `max_concurrent_pages` semaphore works (line 41 in competitor_crawler)
- SERP API: 100 free queries/day — verify code doesn't exceed this in a single pipeline run
- Count: max 10 seed keywords x 1 query each = 10 queries per run (safe)

## Known Issues
- No robots.txt verification at application level — relies on Crawl4AI internal behavior
- Competitor URLs returning to "unknown" page_type because `infer_page_type()` only handles ecowellonline.com
- No retry logic for failed competitor crawls — single attempt per URL

## Success Criteria
- [ ] Competitor pages have all required fields for agent consumption
- [ ] Snapshot mechanism creates valid `competitor_cache_prev.json`
- [ ] SERP service handles missing credentials gracefully
- [ ] No crashes on competitor site downtime or rate limiting
- [ ] Concurrent crawling respects semaphore limit
