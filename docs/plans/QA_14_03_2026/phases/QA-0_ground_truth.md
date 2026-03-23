# QA-0 — Ground Truth Benchmark
Layer: Setup | Depends on: Nothing | Blocks: All other QA phases

## Objective
Create a manually-annotated benchmark dataset that serves as the evaluation oracle for all downstream verification. Without this, we're testing "does code run" not "does code work."

## Files to Create
- `seo-orchestrator/tests/fixtures/benchmark_truth.json` — annotated page expectations
- `seo-orchestrator/tests/fixtures/benchmark_pages_raw.json` — raw HTML snapshots for deterministic re-testing

## Files to Read
- `seo-orchestrator/config.yaml` — for target URLs and competitor URLs
- `.seo-memory/audit_state.json` — to see what the crawler currently extracts
- `.seo-memory/structured_pages.json` — to see what the normalizer currently produces

## Tasks

### Task 0.1 — Select Benchmark Pages
Pick 5 pages from Ecowell site + 5 competitor pages with intentionally varied characteristics:

| # | URL Source | Expected Characteristic |
|---|---|---|
| 1 | Ecowell product page | Strong product schema, has CTA, BoFu |
| 2 | Ecowell homepage | Navigation-heavy, mixed signals |
| 3 | Ecowell blog (if exists) | Educational, ToFu, should have E-E-A-T |
| 4 | Kapiva product page | Strong competitor with reviews |
| 5 | Kapiva blog/educational | Competitor ToFu content |
| 6 | Wellbeing Nutrition product | Different schema patterns |
| 7 | Aceblend collection page | Collection/category page type |
| 8 | Page with thin content | Weak signals across all agents |
| 9 | Page with strong E-E-A-T | Citations, author bios, .gov links |
| 10 | Page with comparison content | MoFu signals, vs-style |

### Task 0.2 — Create Raw HTML Snapshots
For each benchmark page:
1. Crawl with `crawler/site_crawler.py` standalone
2. Save raw HTML to `tests/fixtures/benchmark_pages_raw.json`
3. This enables deterministic re-testing without live crawling

### Task 0.3 — Manually Annotate Ground Truth
For each page, create `benchmark_truth.json` with expected values:

```json
{
  "pages": [
    {
      "url": "https://www.ecowellonline.com/products/anti-diabetic-powder-diabevita-sugar-control",
      "expected": {
        "page_type": "product",
        "h1_count": 1,
        "h2_count": 4,
        "has_schema_product": true,
        "has_faq_schema": false,
        "internal_link_count_approx": 15,
        "meta_description_present": true,
        "title_length_ok": true,
        "seo_issues": ["title_too_long"],
        "eat_signals": {
          "expertise_present": true,
          "author_attribution": false,
          "external_citations": false,
          "expected_score_range": [2, 6]
        },
        "entity_coverage": {
          "expected_entities": ["protein", "organic"],
          "expected_missing": ["amino acid", "bcaa"],
          "coverage_level": "medium"
        },
        "funnel_stage": "bofu",
        "psychology": {
          "has_cta": true,
          "has_benefit_language": true,
          "has_problem_framing": false
        },
        "serp_expected_gaps": ["amino acid profile", "customer reviews"]
      }
    }
  ]
}
```

### Task 0.4 — Create Screaming Frog Export (Optional but Recommended)
Run Screaming Frog on the same 10 URLs. Export:
- Internal HTML report (titles, H1s, H2s, status codes)
- Save as `tests/fixtures/screaming_frog_export.csv`
- This becomes the validation baseline for crawler accuracy

## Success Criteria
- [ ] `benchmark_truth.json` has 10 pages with full annotations
- [ ] Raw HTML snapshots saved for deterministic re-testing
- [ ] Each page has expected values for: headings, schema, entities, funnel stage, psychology signals, E-E-A-T range
- [ ] Optional: Screaming Frog CSV for cross-validation
