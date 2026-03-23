# QA-2 — Normalizer + Schema Validation
Layer: B (Transformation) | Depends on: QA-1A | Blocks: QA-3A–3E

## Objective
Verify the normalizer correctly transforms raw crawl data into the canonical schema. This is the system's chokepoint — if normalization is wrong, all agents analyze garbage.

## Files to Read
- `seo-orchestrator/structuring/normalizer.py` — all functions:
  - `_extract_faqs()` (lines 62–98)
  - `_extract_product_data()` (lines 103–146)
  - `_deduplicate_media()` (lines 154–176)
  - `_detect_seo_issues()` (lines 181–209)
  - `_clean_bullets()` (lines 214–223)
  - `normalize_page()` (lines 228–273)
  - `run_normalizer()` (lines 278–322)
- `seo-orchestrator/structuring/schema.py` — Pydantic models:
  - `CanonicalPage` (lines 83–127)
  - `infer_page_type()` (lines 70–78)
  - Sub-models: `Heading`, `InternalLink`, `MediaItem`, `FaqItem`, `ProductData` (lines 15–56)
- `seo-orchestrator/structuring/validator.py` — `run_validator()` (lines 34–73)

## Files to Create/Modify
- `seo-orchestrator/tests/test_normalizer_correctness.py` — new

## Tasks

### Task 2.1 — Verify Schema Compliance
Run `normalize_page()` on each benchmark page's raw data:
- Output must pass `CanonicalPage.model_validate()` without errors
- All required fields populated (url, page_type, crawled_at)
- Optional fields (product_data) only populated for product pages

### Task 2.2 — Verify `infer_page_type()` Accuracy
Test against all URL patterns:

| URL | Expected Type |
|---|---|
| `https://www.ecowellonline.com/` | `homepage` |
| `https://www.ecowellonline.com/products/xyz` | `product` |
| `https://www.ecowellonline.com/blogs/learn/abc` | `blog` |
| `https://www.ecowellonline.com/collections/xyz` | `collection` |
| `https://www.ecowellonline.com/pages/about` | `page` |
| `https://www.ecowellonline.com/policies/refund` | `policies` |
| `https://kapiva.in/blood-sugar/capsules` | `unknown` |
| `https://wellbeingnutrition.com/products/xyz` | `unknown` |

**Known bug:** Competitor URLs all return `unknown` because `infer_page_type()` hardcodes `ecowellonline.com` (line 72). Decide: fix or document as expected behavior.

### Task 2.3 — Verify FAQ Extraction
Two code paths to test:
1. **Schema FAQPage path** (lines 70–77): When `schema_markup` contains `@type: FAQPage`
   - Verify questions and answers extracted correctly
   - Verify early return (doesn't fall through to heuristic)
2. **Heuristic h4 path** (lines 80–98): When no FAQPage schema
   - h4 ending in `?` → should be detected as question
   - h4 starting with question word → should be detected
   - Answer pairing: next substantial paragraph (>60 chars)
   - Test: h4 question with no matching paragraph → should be skipped

### Task 2.4 — Verify Product Data Extraction
Test `_extract_product_data()` with:
- Valid Product schema → brand, price_inr, availability, variants populated
- Multiple offers → all variants captured, first price used as `price_inr`
- Missing brand node → brand = None
- Price as string "499.00" → should convert to float
- Non-product page → returns None

### Task 2.5 — Verify Media Deduplication
Test `_deduplicate_media()`:
- Same image with `?width=200` and `?width=400` → deduplicated to canonical
- Alt text preserved from the best variant
- Missing alt → `missing_alt: true`

### Task 2.6 — Verify SEO Issue Detection
Test `_detect_seo_issues()` against known cases:

| Scenario | Expected Issue |
|---|---|
| No H1 tags | `missing_h1` |
| 2+ H1 tags | `duplicate_h1` |
| No title tag | `missing_title` |
| Title > 60 chars | `title_too_long` |
| No meta description | `missing_meta_description` |
| Image without alt | `missing_alt_text` |
| Canonical != URL | `canonical_mismatch` |

### Task 2.7 — Verify Navigation Noise Filtering
Test `_clean_bullets()`:
- "Home", "Shop All", "Contact Us" → filtered out
- Strings < 3 chars → filtered
- Legitimate bullet points → preserved

### Task 2.8 — Determinism Check
Run `normalize_page()` on same input twice:
- Output must be byte-identical (except `structured_at` timestamp in `run_normalizer()`)
- No random ordering of lists

### Task 2.9 — Verify Validator
Test `run_validator()`:
- Valid structured_pages.json → returns True
- Invalid page (missing required field) → returns False with error details
- Empty pages array → returns True (no pages to validate)

## Success Criteria
- [ ] All benchmark pages pass `CanonicalPage.model_validate()`
- [ ] `infer_page_type()` correct for all ecowell URL patterns
- [ ] FAQ extraction works for both schema and heuristic paths
- [ ] Product data extraction handles all Product schema variants
- [ ] SEO issue detection catches all documented issue types
- [ ] Same input → same output (deterministic)
- [ ] Navigation noise filtered without removing real content

---

## Cross-Reference: Avoid Redundant Testing

### SEO Issue Checks Already Owned by QA-1A
The crawler (`site_crawler.py`) detects and emits `seo_issues[]` directly in `audit_state.json`. The normalizer (`_detect_seo_issues()`) re-emits a subset of these into `structured_pages.json` for agent consumption.

**Do NOT re-test detection thresholds in QA-2.** The following are already verified and owned by `tests/test_crawler_accuracy.py` (QA-1A):

| Issue | Owned by | Where tested |
|---|---|---|
| `title_too_long` / `title_too_short` | `site_crawler.py` constants (`TITLE_MAX_CHARS=60`) | QA-1A: `TestGroundTruthComparison` |
| `missing_h1` / `duplicate_h1` / `h1_over_70_chars` | `_analyse_headings()` in site_crawler | QA-1A: `TestEdgeCaseExtraction` |
| `meta_description_missing` / `meta_description_over_155_chars` | `site_crawler.py` constants (`META_MAX_CHARS=155`) | QA-1A: `TestGroundTruthComparison` |
| `images_missing_alt_attribute` / `images_missing_alt_text` | `extract_page_data()` media loop | QA-1A: `TestOutputStructure` |
| `canonical_is_different` | `extract_page_data()` canonical comparison | QA-1A: `TestOutputStructure` |
| `blocked_by_robots` | `_fetch_robots_txt()` + `_is_blocked_by_robots()` | QA-1A: edge case coverage |
| Security headers, readability, URL analysis | `_analyse_security_headers()`, `_flesch_score()`, `_analyse_url()` | QA-1A: `TestOutputStructure` |

**What QA-2 SHOULD test for `_detect_seo_issues()`:**
- That the normalizer reads the correct input fields from the raw page dict
- That detected issues are correctly propagated into `CanonicalPage.seo_issues`
- That no issues are spuriously added (a clean page → empty issues list)
- Do NOT copy threshold constants (`TITLE_MAX_CHARS`, `META_MAX_CHARS`, etc.) — import them from `site_crawler.py` if needed

### Key Reference Files for QA-2
- `docs/architecture/06_TESTING_ARCHITECTURE.md` — full test file index + responsibility boundary table
- `tests/test_crawler_accuracy.py` — see `TestSeoIssueDetection` class for what's already covered
- `tests/fixtures/benchmark_truth.json` — ground truth `seo_issues` per page (use these as expected values, not re-derived thresholds)
