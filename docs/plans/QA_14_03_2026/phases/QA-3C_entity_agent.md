# QA-3C — Entity Agent Correctness
Layer: C (Agent Reasoning) | Depends on: QA-2 | Parallel with: QA-3A, 3B, 3D, 3E

## Objective
Verify the entity pipeline produces meaningful, correctly-ordered coverage analysis.

> **Architecture note:** `entity_agent.py` has been deleted. The entity pipeline is now:
> 1. **`utils/data_prep.py`** — all mechanical computation (vocabulary, regex matching, competitor pool, gap detection, frequency counting)
> 2. **Entity Subagent (Haiku)** — qualitative evaluation only (relevance filtering, topic-aware re-ordering, AI search focus)
>
> Tasks 3C.1–3C.6 test `extractors.py` functions and `data_prep.py` output.
> Task 3C.7 validates the subagent path end-to-end.

## Files to Read
- `seo-orchestrator/utils/extractors.py` — `ENTITY_VOCABULARY`, `extract_entities()`, `extract_entities_from_clusters()`, `compute_coverage_score()`
- `seo-orchestrator/utils/data_prep.py` — entity pre-computation pipeline; `entities_found`, `entity_gaps`, `coverage_score`, `competitor_entity_pool`, `top_by_frequency`
- `docs/agent_plan.md` — Entity Subagent specification (Haiku, Layer 2): relevance-based gap ordering, AI search entity graphs

## Files to Create/Modify
- `seo-orchestrator/tests/test_entity_correctness.py` — new (tests extractors.py + data_prep output)

## Tasks

### Task 3C.1 — Validate Entity Matching
Test `extract_entities()` with known texts:

| Input Text | Expected Entities | Notes |
|---|---|---|
| "Contains 20g protein per serving" | ["protein"] | Basic match |
| "BCAA complex with leucine and valine" | ["bcaa", "leucine", "valine"] | Multi-match |
| "Vitamin D3 1000 IU" | ["vitamin d3"] | Compound term |
| "omega-3 fatty acids" | ["omega-3"] | Hyphenated match |
| "protein powder protein shake" | ["protein"] | Should appear once (presence, not count) |

### Task 3C.2 — Validate Word Boundary Matching
The extractor uses `\b` word boundaries. Test edge cases:
- "whey protein isolate" → matches "whey protein" and "protein"
- "collagen peptides" → matches "collagen" (but "collagen peptides" not in vocab)
- "anti-inflammatory" → should NOT match "inflammatory" if not in vocab

### Task 3C.3 — Validate Coverage Score
Test `compute_coverage_score()` with vocab size = 100:
- 0 entities found → score 0
- 3 entities (3%) → score 2
- 8 entities (8%) → score 4
- 15 entities (15%) → score 6
- 25 entities (25%) → score 8
- 35 entities (35%) → score 10

### Task 3C.4 — Validate Competitor Gap Detection (data_prep.py)
Test with known competitor entity pool:
- Competitor has: protein, collagen, probiotic, ashwagandha
- Own page has: protein, collagen
- Expected gaps: probiotic, ashwagandha
- Gaps should be ordered by competitor frequency (most_common)

### Task 3C.5 — Validate `top_by_frequency` (data_prep.py)
Test that frequency counting (occurrences, not just presence) is correctly computed:
- Text mentioning "protein" 5 times → `top_by_frequency` includes `{"entity": "protein", "count": 5}`
- Text mentioning "ashwagandha" 1 time → count 1
- Entity not in text → not in top_by_frequency
- Verify `analysis_prep.json` includes `top_by_frequency[]` per page

### Task 3C.6 — Vocabulary Completeness Audit
Review `ENTITY_VOCABULARY` against Ecowell's actual product domain:
- Are anti-diabetic ingredients covered? (e.g., berberine, fenugreek, bitter melon, gymnema)
- Are Ecowell-specific product ingredients in the vocabulary?
- Missing categories to consider: antioxidants, detox, liver health, blood sugar
- **Action:** Add domain-specific terms if missing

### Task 3C.7 — Subagent Path Validation
Verify the Entity subagent (Haiku) produces correct output:
- **Relevance-ordered gaps:** Gaps ordered by relevance to the specific product (e.g., diabetes supplement missing "collagen" is low-priority, missing "berberine" is high-priority)
- **Schema compat:** Output `entity_gaps.json` has same top-level keys as Python path (entities_found, entity_gaps, coverage_score, competitor_entity_pool, top_by_frequency)
- **`analysis_prep.json` consumption:** Subagent reads pre-extracted entities, gaps, and top_by_frequency from `analysis_prep.json` — does NOT recompute them
- **AI search focus:** Missing entities should focus on those that establish topical authority in AI search entity graphs
- **Irrelevant gaps dropped:** Confirm gaps irrelevant to the product's domain are filtered out (not just reordered)

## Success Criteria
- [ ] Entity matching finds all vocabulary terms in test texts
- [ ] Word boundaries prevent partial matches
- [ ] Coverage score scales correctly with entity count
- [ ] Competitor gaps are meaningful and ordered by frequency (data_prep output)
- [ ] `top_by_frequency` in `analysis_prep.json` correctly counts occurrences per entity
- [ ] Vocabulary covers Ecowell's product domain adequately
- [ ] Subagent re-orders gaps by topic relevance, not just competitor frequency
- [ ] `entity_gaps.json` schema matches expected keys including `top_by_frequency`
