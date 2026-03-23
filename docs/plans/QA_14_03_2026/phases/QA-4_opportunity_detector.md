# QA-4 — Opportunity Detector Validation
Layer: C (Agent Reasoning) | Depends on: QA-3A–3E | Blocks: QA-5

## Objective
Verify the opportunity detector correctly identifies content gaps by combining entity, SERP, and structural analysis. This agent bridges Phase 3 findings into actionable opportunities.

> **Dual-mode note:** Two execution paths exist:
> - **Python path:** Rule-based gap detection via `opportunity_detector.py`. Reads entity_gaps + serp_analysis + competitor_cache. Does NOT read `funnel_analysis.json`.
> - **Subagent path:** LLM-powered **Sonnet** subagent (Layer 2.5) evaluates strategically. Also reads `funnel_analysis.json` (fixes Python path omission). Prioritizes opportunities by AI search impact.
>
> Tasks 4.1–4.6 test the Python path. Task 4.7 validates the subagent path.

## Files to Read
- `seo-orchestrator/agents/opportunity_detector.py` — full file (137 lines):
  - `load_competitor_pages()` (lines 34–41) — reads competitor_cache.json
  - `load_analysis_data()` (lines 43–49) — reads Phase 3 outputs
  - `run()` (lines 51–136) — three gap detection strategies:
    1. Entity-based gaps (lines 59–75)
    2. Structural gaps (lines 77–111)
    3. Keyword gaps from SERP (lines 113–122)
- Input files: `entity_gaps.json`, `serp_analysis.json`, `competitor_cache.json`, `structured_pages.json`
- `docs/agent_plan.md` — Opportunity Subagent specification (Sonnet, Layer 2.5): strategic evaluation, also reads `funnel_analysis.json`

## Files to Create/Modify
- `seo-orchestrator/tests/test_opportunity_correctness.py` — new or enhance existing `test_phase4_opportunity.py`

## Tasks

### Task 4.1 — Validate Entity-Based Opportunities
Test with known entity gap data:
- Competitor pool has: "probiotic" (freq 8), "collagen" (freq 3)
- Own pages have: "collagen"
- Expected: opportunity for "probiotic" (priority: high, freq > 5)
- Expected: "collagen" NOT flagged (already covered)

Verify priority logic:
- `frequency > 5` → priority "high"
- `frequency <= 5` → priority "medium"

### Task 4.2 — Validate Structural Gap Detection

**Comparison clusters (lines 91–99):**
- Competitor titles contain "vs" or "comparison" → flag if own titles don't
- Test: competitor has "Kapiva vs Ecowell", own site has none → structural gap
- Test: own site has "Protein Comparison" → should NOT flag

**Educational clusters (lines 102–111):**
- Competitor has "Benefits of X" or "What is X" → flag if own site lacks educational content
- Test: own site has blog with "Benefits" in title → should NOT flag
- Test: own site has only product pages → should flag

### Task 4.3 — Validate Keyword Optimization Gaps
From SERP analysis:
- Page with `missing_keywords: ["collagen", "bcaa"]` → opportunity to enhance
- Empty missing_keywords → no gap entry
- Verify `suggestion` field is actionable (includes page_type and keywords)

### Task 4.4 — Verify Output Structure
Check `content_opportunities.json` has:
- `summary.total_high_priority_gaps` — count of high-priority ingredient gaps
- `summary.structural_gaps_found` — count of structural gaps
- `ingredient_opportunities[]` — each with entity, priority, reason
- `structural_opportunities[]` — each with type, opportunity, evidence, suggested_topics
- `keyword_optimization_gaps[]` — each with url, missing, suggestion

### Task 4.5 — Cross-Agent Data Flow Verification
Verify the detector correctly reads Phase 3 outputs:
- `entity_gaps.json` → `competitor_entity_pool` field used for ingredient gaps
- `serp_analysis.json` → `pages[].missing_keywords` used for keyword gaps
- `competitor_cache.json` → `pages[].title` and headings used for structural gaps
- **Subagent path also reads:** `funnel_analysis.json` → funnel stage data used for opportunity context (Python path does NOT read this)

### Task 4.6 — Benchmark Validation
Run on benchmark data:
- Should produce at least 1 structural opportunity (if competitors have comparison/educational content)
- Entity opportunities should align with actual competitor coverage
- No duplicate opportunities (same entity appearing twice)

## Expected Output Format (Decision Intelligence)
Good output example:
```json
{
  "entity": "probiotic",
  "priority": "high",
  "reason": "Competitors mention 'probiotic' frequently (8 times), but it's missing from your site."
}
```

```json
{
  "type": "comparison_pages",
  "opportunity": "Product Comparison Guides (X vs Y)",
  "evidence": "Competitors are using comparison keywords in titles/headings; you have none.",
  "suggested_topics": ["kapiva dia free vs ecowell diabevita"]
}
```

### Task 4.7 — Subagent Path Validation
Verify the Opportunity subagent (Sonnet, Layer 2.5) produces correct output:
- **Strategic evaluation:** Opportunities assessed by search intent and content type, not just frequency threshold
- **Funnel consumption:** Subagent reads `funnel_analysis.json` to contextualize opportunities (e.g., "ToFu content gap for educational keywords")
- **Schema compat:** Output `content_opportunities.json` has same top-level keys as Python path (ingredient_opportunities, structural_opportunities, keyword_optimization_gaps)
- **AI search focus:** Opportunities prioritized by what would establish Ecowell as authoritative source in AI search results

## Success Criteria
- [ ] Entity gaps match actual missing entities from Phase 3 — both paths
- [ ] Structural gaps detect comparison and educational content needs — both paths
- [ ] Keyword gaps flow correctly from SERP analysis — both paths
- [ ] Priority scoring (high/medium) based on frequency threshold — Python path
- [ ] No duplicate opportunities — both paths
- [ ] Output actionable enough for content planning — both paths
- [ ] Subagent reads funnel data and produces strategic evaluation
- [ ] Both paths produce schema-compatible `content_opportunities.json`
