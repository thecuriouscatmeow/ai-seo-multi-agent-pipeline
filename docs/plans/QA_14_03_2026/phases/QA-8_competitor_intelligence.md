# QA-8 — Competitor Discovery + Change Detector Validation
Layer: D (Decision & Output) | Depends on: QA-4 | Parallel with: QA-6, QA-7

## Objective
Verify competitor discovery finds real threats from SERP data and change detection correctly identifies content updates. Target output: strategic competitor intelligence, not raw diffs.

## Files to Read
- `seo-orchestrator/agents/competitor_discovery.py` — full file (120 lines):
  - `__init__()` (lines 27–47) — noise domain filtering, ignored domains from config
  - `run()` (lines 49–119) — SERP mining + reciprocal rank scoring
- `seo-orchestrator/agents/change_detector.py` — full file (121 lines):
  - `load_cache()` (lines 29–37) — loads current and previous competitor caches
  - `run()` (lines 39–120) — URL-by-URL field comparison (title, headings)
- `seo-orchestrator/utils/serp_service.py` — `SERPService.search()` (lines 30–68)

## Files to Create/Modify
- `seo-orchestrator/tests/test_competitor_intelligence.py` — new or enhance existing

## Tasks

### Task 8.1 — Validate Competitor Discovery
**Seed extraction (line 63–67):**
- Seeds come from `content_opportunities.json` → `keyword_optimization_gaps[].missing`
- Max 3 keywords per gap, max 10 seeds total
- Test: 5 gaps with 4 keywords each → 10 unique seeds (capped)

**Noise filtering (lines 30–34):**
- amazon.com, wikipedia.org, reddit.com → filtered
- Own domain → filtered
- Known competitors from config → filtered
- Verify all noise domains in `self.noise_domains` set

**Threat scoring (lines 89–90):**
- Reciprocal rank: 1/rank for each appearance
- Domain appearing at rank 1 for 3 queries → score 3.0
- Domain appearing at rank 10 for 1 query → score 0.1
- Verify `sorted_competitors` sorted by threat_score descending

### Task 8.2 — Validate Discovery Output
Check `discovered_competitors.json`:
- `summary.keywords_searched`: matches seed count
- `summary.new_competitors_found`: count of unique domains
- `top_discoveries[]`: max 10, each with domain, threat_score, overlapping_keywords, examples

**Expected competitive intelligence output:**
```
Domain: newcompetitor.in
Threat Score: 2.5
Overlapping Keywords: ["probiotic", "gut health", "digestive enzyme"]
→ This competitor targets digestive health queries where we have gaps
```

### Task 8.3 — Validate Change Detection
**Test scenarios:**

1. **New page discovered:**
   - URL in current cache but NOT in previous → `change_type: "new_page_discovered"`

2. **Page removed:**
   - URL in previous but NOT in current → `change_type: "page_removed"`

3. **Title change:**
   - Same URL, different title → `diffs[].field: "title"` with old/new values

4. **Heading changes:**
   - New headings added → `diffs[].field: "headings"` with `added[]`
   - Headings removed → `removed[]`

5. **No changes:**
   - Same content → URL NOT in changes list

**Expected competitive intelligence output:**
```
Competitor: Kapiva
URL: kapiva.in/product
Change: Heading added "Protein Digestion Speed Comparison"
→ Possible strategy: target digestion keywords
```

### Task 8.4 — Validate Heading Comparison Logic
**Known issue (lines 88–89):**
```python
p_headings = set(p.get("headings", []))
c_headings = set(c.get("headings", []))
```
If headings are dicts (not strings), `set()` will fail because dicts are unhashable. Test with:
- Headings as strings → works
- Headings as `{"h1": [...], "h2": [...]}` dict → should handle or crash gracefully

### Task 8.5 — Missing Previous Cache
Test `run()` when `competitor_cache_prev.json` doesn't exist:
- Should return `{"status": "skipped", "reason": "Missing cache files"}`
- Should NOT crash

### Task 8.6 — SERP API Unavailability
Test competitor discovery when SERP service returns empty results:
- Missing API keys → empty results, logged warning
- API rate limit → empty results, no crash
- Discovery should produce empty `top_discoveries` list, not error

## Success Criteria
- [ ] Discovery correctly filters noise domains and own site
- [ ] Threat scoring uses reciprocal rank formula
- [ ] Top 10 discoveries sorted by threat score
- [ ] Change detection identifies new, removed, and modified pages
- [ ] Heading comparison handles different data formats
- [ ] Graceful behavior when SERP API unavailable
- [ ] Graceful behavior when no previous cache exists
- [ ] Output is strategic intelligence, not raw data
