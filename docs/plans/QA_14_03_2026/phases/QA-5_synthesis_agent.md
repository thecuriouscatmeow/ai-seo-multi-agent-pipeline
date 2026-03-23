# QA-5 — Synthesis Agent Validation
Layer: C (Agent Reasoning) | Depends on: QA-4 | Blocks: QA-6, QA-7

## Objective
Verify the synthesis agent produces **decision intelligence** — not just concatenated findings. Every action must cite evidence, be deduplicated, and be prioritized. This is the critical agent that converts analysis into action.

> **Dual-mode note:** Two execution paths exist:
> - **Python path** (`orchestrator.py --phase 5`): Backwards-compatible heuristic merge — loops through each agent output and creates per-source actions. Known issues: no deduplication, no cross-agent reasoning, ignores `funnel_analysis.json`.
> - **Subagent path** (`/seo-audit`, Layer 3 — Opus): Real cross-agent reasoning with deduplication, cross-referencing, P0/P1/P2 priority ranking, and reads ALL 7 inputs including funnel_analysis.json.
>
> Tasks 5.1–5.8 test the Python path / `extractors.py` regression. Tasks 5.9–5.10 validate the subagent path.

## Files to Read
- `seo-orchestrator/agents/synthesis_agent.py` — full file (171 lines):
  - `load_analysis_data()` (lines 33–39) — loads 6 agent outputs
  - `run()` (lines 42–170) — merges findings:
    - E-E-A-T gaps → actions (lines 66–77)
    - SERP gaps → actions (lines 79–104)
    - Entity gaps → actions (lines 106–119)
    - Psychology gaps → actions (lines 121–132)
    - Opportunities → site-wide actions (lines 134–155)
  - Output: `page_specific_actions[]`, `site_wide_actions[]`, `page_summaries[]`
- `docs/agent_plan.md` — Synthesis Subagent specification (Layer 3, Opus): dedup, cross-reference, P0/P1/P2 priorities, reads ALL 7 inputs

## Files to Create/Modify
- `seo-orchestrator/tests/test_synthesis_correctness.py` — new or enhance existing

## Tasks

### Task 5.1 — Validate Evidence-Citation Rule
Every action in `page_specific_actions[]` must have:
- `evidence[]` array with at least one entry
- Each evidence string must name the source agent (e.g., "EEATAgent found...", "SERPAgent identified...")

Test:
- Action from E-E-A-T gap → evidence mentions "EEATAgent"
- Action from SERP gap → evidence mentions "SERPAgent"
- Action with empty evidence → should never happen

### Task 5.2 — Validate Deduplication
**Python path known issue:** The synthesis agent does NOT deduplicate. If E-E-A-T, SERP, and Entity agents all flag the same URL, it creates 3+ separate actions. **RESOLVED on subagent path** — Opus subagent consolidates same-URL findings into single actions with multi-source evidence.

Test (Python path):
- URL with gaps from 3 agents → count actions for that URL
- Check for redundant recommendations (e.g., "add scientific terminology" and "add evidence" are essentially the same action)
- **Expected fix:** Group by URL + action type, merge evidence lists

### Task 5.3 — Validate Priority Assignment
Current priority logic:
- E-E-A-T: "high" if "Author" or "Medical" in gap text, else "medium" (line 76)
- SERP keywords: always "high" (line 93)
- SERP sections: always "medium" (line 103)
- Entity: always "medium" (line 118)
- Psychology CTA: always "high" (line 131)
- Opportunities: inherit from opportunity data (line 144/154)

**Python path issue:** Priority is per-source, not synthesized. A URL flagged by 4 agents should be higher priority than one flagged by 1. **RESOLVED on subagent path** — subagent uses P0/P1/P2 priorities based on AI search impact and cross-agent evidence weight.

### Task 5.4 — Validate Cross-Agent Reasoning
The synthesis agent should produce output like:

```
Action: Add section "Complete Amino Acid Profile"
Reason:
  - SERPAgent: competitor heading "Amino Acid Profile" has no equivalent
  - EntityAgent: amino acid coverage gap (leucine, valine missing)
  - PsychologyAgent: benefit clarity weak on ingredient detail
Priority: HIGH
```

**Test (Python path):** Does the current agent produce cross-referenced evidence, or just per-source actions?
**Python path behavior:** Per-source actions only. Each agent gap becomes a separate action. **RESOLVED on subagent path** — Opus subagent cross-references findings (e.g., SERP missing heading + Entity gap + Psychology weakness → single consolidated action).

### Task 5.5 — Validate Site-Wide Actions
From opportunity detector:
- `ingredient_opportunities` → site-wide actions with "new_page_or_section" type
- `structural_opportunities` → site-wide actions with "new_page_cluster" type
- Evidence must reference "OpportunityDetector" (for QA agent validation)

### Task 5.6 — Validate Page Summaries
`page_summaries` should contain:
- All URLs that have any action
- Issues list from each source agent
- No duplicate URLs

### Task 5.7 — Validate Action Counts
`summary.total_actions_identified` must equal `len(page_specific_actions) + len(site_wide_actions)`.

### Task 5.8 — Benchmark Validation
Run on benchmark data. Expected output should resemble:

```
For Ecowell product page:
  - "Add E-E-A-T signal: No author/reviewer attribution" (HIGH)
  - "Integrate missing SERP keywords" (HIGH)
  - "Expand content to cover entities: probiotic, ashwagandha" (MEDIUM)
  - "Add problem-framing language" (via Psychology agent if detected)
```

Verify the output is **decision-quality** — an executive reading this should know exactly what to do.

## Improvement Recommendations (Python Path)
1. **Deduplicate actions** — merge evidence from multiple agents for same URL + similar action — **RESOLVED (subagent path)**
2. **Cross-agent priority** — URL flagged by 3+ agents → automatically HIGH — **RESOLVED (subagent path)**
3. **Action grouping** — group by URL, then by action type (content, trust, technical) — **RESOLVED (subagent path)**
4. **Missing: funnel_analysis.json** — not consumed despite being Phase 3 output — **RESOLVED (subagent path)**

### Task 5.9 — Subagent Path Validation
Verify the Opus synthesis subagent produces correct output:
- **Deduplication:** Same URL flagged by 3 agents → ONE consolidated action with multi-source evidence (not 3 separate actions)
- **Cross-referencing:** Evidence cites specific findings from multiple agents (e.g., "SERPAgent: missing heading + EntityAgent: leucine gap")
- **P0/P1/P2 priorities:** Actions ranked by AI search impact, not per-source hardcoded levels
- **Evidence citations:** Every action lists specific evidence from specific agent outputs
- **Funnel consumption:** synthesis.json references funnel_analysis.json findings (Python path does not)
- **All 7 inputs consumed:** eat_analysis, serp_analysis, entity_gaps, psychology_analysis, funnel_analysis, content_opportunities, structured_pages

### Task 5.10 — Schema Compatibility
Both paths must produce the same top-level JSON keys in `synthesis.json`:
- `page_specific_actions[]` — present in both
- `site_wide_actions[]` — present in both
- `page_summaries[]` — present in both
- `summary.total_actions_identified` — matches action count in both

Test: Run both paths on same input data, verify output structure is identical (content quality will differ).

## Success Criteria
- [ ] Every action has non-empty evidence citing source agent by name
- [ ] Action count matches summary total
- [ ] Page summaries contain all flagged URLs
- [ ] Priority assignments follow documented rules
- [ ] Known deduplication gap documented with improvement recommendation
- [ ] Output is decision-quality, not data-dump
