# QA-1A — Site Crawler Validation
Layer: A (Data Extraction) | Depends on: QA-0 | Parallel with: QA-1B

## Objective
Verify that `site_crawler.py` correctly extracts all SEO-relevant fields from raw HTML. Compare against ground truth (manual annotation) and optionally Screaming Frog export.

## Files to Read
- `seo-orchestrator/crawler/site_crawler.py` — `extract_page_data()`, `crawl_page()`, `crawl_site()` (line numbers shifted after QA-0 upgrade — read by function name)
- `seo-orchestrator/crawler/site_crawler.py` — `run_lighthouse()`, `_analyse_headings()`, `_analyse_security_headers()`, `_flesch_score()`
- `seo-orchestrator/config.yaml` — crawler settings (timeout, concurrency, check_image_sizes, check_external_links)
- `tests/fixtures/benchmark_truth.json` — expected values from QA-0
- `.seo-memory/audit_state.json` — actual crawler output (35 fields per page post-upgrade)

## Files to Create/Modify
- `seo-orchestrator/tests/test_crawler_accuracy.py` — new correctness test file

## Tasks

### Task 1A.1 — Verify HTML Extraction Against Ground Truth
For each benchmark page, compare `extract_page_data()` output against ground truth:

| Check | Function/Logic | Expected |
|---|---|---|
| Title extraction | `soup.find("title")` | Matches ground truth title |
| Meta description | `soup.find("meta", attrs={"name": "description"})` | Present/absent matches |
| H1 count | `soup.find_all("h1")` | Exact count match |
| H2 count | `soup.find_all("h2")` | Exact count match |
| H3 count | `soup.find_all("h3")` | Count within ±1 |
| Canonical URL | `soup.find("link", rel="canonical")` | Exact match |
| Robots meta | `soup.find("meta", attrs={"name": "robots"})` | Exact match |
| Internal link count | `soup.find_all("a", href=True)` filtering | Within ±3 of ground truth |
| Schema/JSON-LD | `soup.find_all("script", type="application/ld+json")` | Type detection matches |
| OG tags | `soup.find_all("meta", property=re.compile(r"^og:"))` | Key tags present |
| Image count + alt text | `soup.find_all("img")` | Missing alt detection correct |

### Task 1A.2 — Write Deterministic Extraction Test
Create `test_crawler_accuracy.py` that:
1. Loads raw HTML from `tests/fixtures/benchmark_pages_raw.json`
2. Runs `extract_page_data()` on each
3. Asserts field-by-field against `benchmark_truth.json`
4. No live crawling — purely deterministic

### Task 1A.3 — Verify Crawl4AI vs httpx Fallback
Test both code paths in `crawl_page()`:
- With `CRAWL4AI_AVAILABLE = True` (JS rendering)
- With `CRAWL4AI_AVAILABLE = False` (httpx fallback, line 263–269)
- Compare outputs for same page — should be identical for static HTML, may differ for JS-rendered

### Task 1A.4 — Verify Lighthouse Integration
- Check `run_lighthouse()` returns valid metrics when lighthouse is installed
- Check graceful fallback when lighthouse CLI is missing (line 99–101)
- Verify `tech_metrics.json` structure matches expected fields

### Task 1A.5 — Verify Output JSON Structure
Check all three output files:
- `audit_state.json` — has `crawled_at`, `page_count`, `pages[]`
- `tech_metrics.json` — has `pages[].lcp_ms`, `cls_score`, etc.
- `site_structure.json` — has `url_tree`, `internal_link_graph`

### Task 1A.6 — Edge Case Testing
- Page with no H1 — should still extract, not crash
- Page with multiple H1s — should capture all
- Page with broken schema JSON — should skip gracefully (line 177–180)
- Page returning 4xx/5xx — should return None (line 273–275)
- Timeout scenario — should log warning and continue

## Known Issues
- Paragraph filter `len(p.get_text(strip=True)) > 20` may miss short but meaningful paragraphs
- Internal link detection relies on `base_domain` match — doesn't handle subdomain variations
- `word_count` only counts words from paragraphs, not headings or bullet points
- `protocol_relative_resources` count (402 on Diabevita) is inflated by Shopify CDN resources — not a real SEO issue per page, it's a platform-level pattern
- `check_image_sizes` and `check_external_links` are off by default; audit_state.json lacks image KB data until re-run with flags enabled
- Robots.txt disallowed paths are fetched fresh each run (no persistent cache across runs)

## Success Criteria
- [ ] All benchmark pages: heading counts match ground truth (exact for H1, ±1 for H2+)
- [ ] Schema detection: 100% accuracy on Product, FAQPage, Article types
- [ ] Internal links: within ±3 of ground truth count
- [ ] No crashes on edge cases (missing elements, broken HTML)
- [ ] Deterministic: same HTML input = same output every run
