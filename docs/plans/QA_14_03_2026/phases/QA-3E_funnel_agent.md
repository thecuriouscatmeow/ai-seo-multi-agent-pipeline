# QA-3E — Funnel Agent Correctness
Layer: C (Agent Reasoning) | Depends on: QA-2 | Parallel with: QA-3A–3D

## Objective
Verify the funnel agent correctly classifies pages into ToFu/MoFu/BoFu stages and identifies funnel balance issues across the site.

## Note on Shared Classification Logic
Classification logic is shared between both paths via `classify_funnel_stage()` in `utils/extractors.py`, pre-computed by `utils/data_prep.py`. The subagent validates the pre-computed classification and adds strategic recommendations.

## Files to Read
- `seo-orchestrator/agents/funnel_agent.py` — full file (190 lines):
  - URL patterns: `TOFU_URL_PATTERNS` (line 25), `MOFU_URL_PATTERNS` (line 36), `BOFU_URL_PATTERNS` (line 47)
  - Signal vocabularies: heading + content signals per stage (lines 26–56)
  - `PAGE_TYPE_STAGE` (line 58) — schema-declared priority: product→bofu, blog→tofu, collection→mofu
  - `_classify_page()` (lines 71–105) — priority: page_type > URL > signal score
  - `_funnel_score()` (lines 108–123) — site-level balance evaluation
  - `FunnelAgent.run()` (lines 129–189) — classification + gap detection
- `seo-orchestrator/utils/extractors.py` — `classify_funnel_stage()`, `compute_funnel_score()`, `PAGE_TYPE_STAGE`, URL/signal pattern lists (shared with subagent path)

## Files to Create/Modify
- `seo-orchestrator/tests/test_funnel_correctness.py` — new

## Tasks

### Task 3E.1 — Validate Classification Priority
The classification has three tiers of priority. Verify each:

**Tier 1 — Page type (line 88–89):**
- `page_type: "product"` → always BoFu regardless of URL or signals
- `page_type: "blog"` → always ToFu
- `page_type: "collection"` → always MoFu

**Tier 2 — URL pattern (lines 92–97):**
- `/blog/xyz` → ToFu
- `/compare/xyz` → MoFu
- `/products/xyz` → BoFu

**Tier 3 — Signal scoring (lines 100–105):**
- Ties broken by signal count
- All zero signals → default BoFu (line 105)

### Task 3E.2 — Test URL Pattern Matching
| URL | Expected Stage | Matched By |
|---|---|---|
| `/blogs/learn/what-is-protein` | ToFu | URL `/blog` |
| `/products/plant-protein` | BoFu | page_type "product" (Tier 1) |
| `/collections/supplements` | MoFu | page_type "collection" (Tier 1) |
| `/pages/about-us` | depends on signals | Tier 3 |
| `/compare/protein-powders` | MoFu | URL `/compare` |

### Task 3E.3 — Test Signal Scoring
Create pages with known signals:
- Page with "what is", "guide to", "learn more" → should score high on ToFu
- Page with "compare", "vs", "difference between" → should score high on MoFu
- Page with "add to cart", "buy now", "money-back" → should score high on BoFu

### Task 3E.4 — Validate Funnel Balance Scoring
Test `_funnel_score()` with various distributions:
- 80% BoFu, 10% ToFu, 10% MoFu → score 3 ("heavily BoFu")
- 40% ToFu, 30% MoFu, 30% BoFu → score 9 (ideal)
- 5% ToFu, 45% MoFu, 50% BoFu → score 5 ("lacking awareness")
- 50% ToFu, 5% MoFu, 45% BoFu → score 6 ("lacking comparison")

### Task 3E.5 — Validate Funnel Gap Detection
Check gap messages:
- ToFu < 15% → "Very low ToFu content" message
- MoFu < 10% → "Very low MoFu content" message
- BoFu > 75% → "Site is heavily BoFu" message

### Task 3E.6 — Benchmark Validation
Run on benchmark pages:
- Ecowell product pages → BoFu
- Ecowell blog → ToFu
- Site with only 2 product pages → funnel_gaps should flag imbalance

### Task 3E.7 — Edge Case: Default BoFu
When a page has no page_type, no URL match, and zero signals (line 105), it defaults to BoFu. Is this the right default? For an e-commerce site, probably yes. Document the reasoning.

## Known Issues
- Default BoFu for unknown pages inflates BoFu percentage — **Both paths, but subagent can correct misclassifications** based on actual content evaluation
- Competitor pages are not classified (agent only runs on `load_structured_pages()` which is own pages)
- `_classify_page()` reads headings in mixed format (dict or str) — relies on BaseAgent._headings() handling both

### Task 3E.8 — Subagent Path Validation
Verify the Funnel subagent (Haiku) produces correct output:
- **Validates/corrects pre-computed stages:** Subagent reviews `analysis_prep.json` classifications and can correct misclassifications
- **Schema compat:** Output `funnel_analysis.json` has same top-level keys as Python path (funnel_stage, funnel_balance, funnel_gaps)
- **Strategic recommendations:** Subagent adds content type recommendations for missing funnel stages (not just threshold-based gap messages)

## Success Criteria
- [ ] Page type → stage mapping correct for all known types
- [ ] URL pattern matching fires before signal scoring
- [ ] Signal scoring breaks ties correctly
- [ ] Funnel balance scoring identifies imbalanced sites
- [ ] Gap messages trigger at documented thresholds
- [ ] Default BoFu behavior documented and justified
