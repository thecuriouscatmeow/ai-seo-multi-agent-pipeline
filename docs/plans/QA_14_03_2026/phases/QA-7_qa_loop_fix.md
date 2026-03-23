# QA-7 — QA Agent + Loop Fix Validation
Layer: D (Decision & Output) | Depends on: QA-5 | Parallel with: QA-6, QA-8

## Objective
Verify the QA agent correctly validates evidence citations and that the infinite loop bug is resolved.

> **Dual-mode note:** The infinite loop bug is **RESOLVED**:
> - **Subagent path:** `/seo-audit` runs QA once with no rerun loop. QA Verifier subagent (Haiku) performs semantic cross-referencing against source data — not string matching.
> - **Python path:** Has one-retry guard (not infinite). Still uses string-based evidence checking.
>
> This QA phase focuses on validation quality, not loop fixing. Tasks 7.1–7.6 test both paths. Task 7.7 validates the subagent QA Verifier.

## Files to Read
- `seo-orchestrator/agents/qa_agent.py` — full file (140 lines):
  - `run()` (lines 41–139) — validates page_specific_actions and site_wide_actions
  - Evidence check: looks for agent name strings in evidence array (lines 80–95)
  - Status: "PASSED" if no high-severity issues, "FAILED" otherwise (line 118)
- `seo-orchestrator/orchestrator.py` — `run_phase_7()` (lines 173–201):
  - If QA fails → reruns Phase 5 → reruns QA (ONE retry)
  - **BUG:** Phase 5 is deterministic (same inputs = same outputs), so rerun produces same result

## Files to Create/Modify
- `seo-orchestrator/orchestrator.py` — fix rerun logic
- `seo-orchestrator/tests/test_qa_correctness.py` — new or enhance existing

## Tasks

### Task 7.1 — Validate Evidence Detection
Test with known synthesis data:

**Should PASS:**
- Evidence: `["EEATAgent found missing signal 'author'"]` → agent name found → verified
- Evidence: `["SERPAgent identified 5 missing keywords"]` → verified
- Evidence: `["OpportunityDetector identified 'probiotic'"]` → verified (site-wide)

**Should FAIL:**
- Evidence: `[]` → "Missing Evidence" (high severity)
- Evidence: `["I think we should improve this"]` → "Vague Evidence Citation" (medium)
- Evidence: `["Content is weak"]` → "Vague Evidence" (no agent name)

### Task 7.2 — Validate Status Logic
- No high-severity issues → status "PASSED"
- Any high-severity issue → status "FAILED"
- Medium-only issues → status "PASSED" (not blocking)

### Task 7.3 — Verify Infinite Loop Bug Is Resolved
**Status: NO ACTION NEEDED** — The infinite loop bug is resolved on both paths:
- **Subagent path:** No rerun loop exists. QA Verifier runs once and reports issues to user.
- **Python path:** One-retry guard prevents infinite loop (logs error and continues).

**Verification only:** Confirm that `orchestrator.py` does NOT have an unbounded rerun loop. The existing one-retry guard is sufficient for the Python path.

### Task 7.4 — Validate Self-Critique Loop
The QA agent is a self-critique loop: `report → validator → fix errors`.
Verify it checks for:
- [ ] Unsupported claims (evidence empty)
- [ ] Missing evidence references (no agent name)
- [ ] ~~Contradictions~~ (NOT implemented — document as gap)
- [ ] ~~Missing data references~~ (checks string presence, not actual data lookup)

### Task 7.5 — Validate QA Output Structure
Check `qa_audit.json`:
- `status`: "PASSED" or "FAILED"
- `summary.total_actions_checked`: matches synthesis total
- `summary.verified_with_evidence`: count of verified actions
- `summary.issues_found`: count of issues
- `issues[]`: each with type, severity, and context
- `requires_rerun`: boolean

### Task 7.6 — Deeper Validation Ideas (Future)
Currently the Python path QA checks string presence. More rigorous validation would:
- Look up cited agent output file and verify the claim actually exists there
- Check for contradictions (Agent A says "strong" but Agent B says "weak")
- Verify data references point to actual URLs in structured_pages.json

**NOW IMPLEMENTED on subagent path:** The QA Verifier subagent (Haiku) performs actual data lookup — cross-references every claim in synthesis.json against its cited source JSON. These are still documented as future improvements for the Python path.

### Task 7.7 — Subagent QA Verifier Validation
Verify the QA Verifier subagent (Haiku, Layer 3.5) works correctly:
- **Data lookup:** Verifier reads ALL source analysis JSONs and cross-references claims (not string matching)
- **Data Mismatch severity:** Unsupported claims flagged as "Data Mismatch" (high severity), not just "Missing Evidence"
- **No auto-rerun:** Verifier reports issues — does NOT trigger automatic re-synthesis
- **Schema compat:** `qa_audit.json` output has same top-level keys as Python path (status, summary, issues[], requires_rerun)
- **Evidence detection:** Same test cases as Task 7.1 should produce correct results on both paths

## Success Criteria
- [ ] QA correctly identifies missing evidence (high severity) — both paths
- [ ] QA correctly identifies vague evidence (medium severity) — both paths
- [ ] QA passes when all evidence cites agent names — both paths
- [ ] Infinite loop bug confirmed resolved (one-retry guard on Python path, no loop on subagent path)
- [ ] QA output structure complete and valid — both paths
- [ ] Python path limitations documented (no contradiction detection, no data lookup)
- [ ] Subagent QA Verifier performs actual data lookup and cross-referencing
- [ ] Both paths produce schema-compatible `qa_audit.json`
