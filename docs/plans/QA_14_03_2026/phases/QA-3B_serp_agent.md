# QA-3B — SERP Subagent Correctness
Layer: C (Agent Reasoning) | Depends on: QA-2 | Parallel with: QA-3A, 3C–3E

## Objective
Verify the SERP Haiku subagent (invoked by `/seo-audit`) produces meaningful competitive insights via semantic comparison, and that its output is schema-compatible with downstream agents.

> **Implementation note:** The Python path (`serp_agent.py`) has been deleted. SERP analysis is handled exclusively by the Haiku subagent in Layer 2 of `/seo-audit`. Pre-computation (heading extraction, keyword pools, normalization) is done by `utils/data_prep.py` → `analysis_prep.json` before subagent dispatch.

## Files to Read
- `seo-orchestrator/utils/data_prep.py` — pre-computes `own_heading_keywords`, `competitor_heading_keyword_pool`, `competitor_heading_texts` into `analysis_prep.json` (lines 229–241)
- `seo-orchestrator/utils/extractors.py` — `normalize_heading()`, `extract_heading_keywords()` used by data_prep (lines 46–54)
- `.claude/skills/seo-audit/SKILL.md` — SERP subagent prompt (section 2.2): semantic comparison instruction, scoping rule, schema contract
- `docs/agent_plan.md` — SERP Subagent specification (Haiku, Layer 2)

## Files to Create/Modify
- `seo-orchestrator/tests/test_serp_subagent.py` — new

## Tasks

### Task 3B.1 — Subagent Semantic Comparison
Verify the Haiku subagent compares headings SEMANTICALLY, not by keyword overlap:
- **Same topic, different wording:** "Protein Benefits" vs "Why Protein Is Good For You" → should NOT be flagged as a gap
- **Genuinely different:** "Amino Acid Profile" vs own page with no amino acid content → SHOULD be flagged
- **Health equivalents:** "Blood Sugar Management" vs "Glycemic Control" → same topic, not a gap

### Task 3B.2 — Schema Compatibility
Verify `serp_analysis.json` output has exact same top-level keys as the deleted Python path produced:
```json
{
  "agent": "SERPAgent",
  "own_pages_analysed": <int>,
  "note": "Product pages compared against product-specific competitors; brand/other pages compared against brand competitors.",
  "pages": [
    {
      "url": "<url>",
      "page_type": "<type>",
      "heading_coverage": {
        "own_heading_count": <int>,
        "competitor_keyword_pool_size": <int>,
        "covered_keywords": <int>,
        "coverage_pct": <float>,
        "coverage_score": <int 0-10>
      },
      "missing_keywords": ["<keyword>", ...],
      "missing_sections": ["<section title>", ...]
    }
  ]
}
```

### Task 3B.3 — `analysis_prep.json` Consumption
Verify the subagent reads pre-extracted heading data from `analysis_prep.json`:
- `own_heading_keywords` field used as the basis for gap detection
- `competitor_heading_keyword_pool` and `competitor_heading_texts` provided as input
- Subagent does NOT re-do the mechanical extraction (that is `data_prep.py`'s job)

### Task 3B.4 — Scoping Rule
Verify product vs brand competitor scoping works correctly via the `product_slug` field in `analysis_prep.json`:
- Product page → compared only against competitors with matching `product_slug`
- Brand/other page → compared against `competitor_type: "brand"` competitors
- No cross-contamination between product and brand competitor pools

### Task 3B.5 — AI Search Focus
Verify missing sections identify substantive content gaps, not superficial keyword differences:
- Subagent output should highlight sections that would cause an AI system (Google AI Overview, ChatGPT) to prefer competitor content
- Not just a list of missing words — each missing section should represent a genuine topic absence

## Success Criteria
- [ ] Semantic comparison: equivalent topics not flagged as gaps
- [ ] Schema-compatible output with all required top-level keys
- [ ] Pre-computed `analysis_prep.json` data consumed correctly — no redundant extraction
- [ ] Product/brand scoping enforced via `product_slug`
- [ ] Missing sections represent substantive content gaps, not keyword differences
