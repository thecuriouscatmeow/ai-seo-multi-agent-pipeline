# QA-9 — End-to-End Pipeline Smoke Test
Layer: All | Depends on: All QA phases | Final phase

## Objective
Run the complete pipeline (Phase 1–9) on benchmark data and verify end-to-end correctness. This is the final integration test that catches cross-phase data flow issues.

> **Dual-mode note:** Both execution paths must produce valid, schema-compatible outputs:
> - **Python path** (`orchestrator.py`): Full pipeline run, all 9 phases sequential.
> - **Subagent path** (`/seo-audit all`): Full pipeline run via subagent orchestration, includes `analysis_prep.json` pre-computation step.
>
> Tasks 9.1–9.9 test the Python path. Tasks 9.10–9.11 validate the subagent path and cross-mode comparison.

## Files to Read
- `seo-orchestrator/orchestrator.py` — `main()` (lines 244–268), all `run_phase_*()` functions
- All `.seo-memory/*.json` — verify complete chain
- All `reports/**/*.md` — verify final outputs

## Tasks

### Task 9.1 — Full Pipeline Run (Dry Run)
```bash
cd seo-orchestrator
python orchestrator.py --dry-run
```
Verify: all 9 phases print intent without errors.

### Task 9.2 — Full Pipeline Run (Live)
```bash
cd seo-orchestrator
python orchestrator.py
```
Verify: all phases complete without errors. Check logs for:
- Phase 1: "Crawled X/Y pages"
- Phase 2: "All N page(s) passed schema validation"
- Phase 3: All 5 agents run
- Phase 4: Opportunity detection complete
- Phase 5: Synthesis output written
- Phase 6: Reports generated
- Phase 7: QA Passed/Failed
- Phase 8: Discovery + change detection
- Phase 9: Content generation

### Task 9.3 — Phase-by-Phase Run
Test independent phase execution:
```bash
python orchestrator.py --phase 3  # requires Phase 2 output
python orchestrator.py --phase 5  # requires Phase 3+4 output
python orchestrator.py --phase 6  # requires Phase 5 output
```
Verify: each phase runs with pre-existing dependencies.

### Task 9.4 — Data Flow Verification
Check the complete data chain:

**Python Path:**
```
audit_state.json (Phase 1)
  ↓ normalizer.py
structured_pages.json (Phase 2)
  ↓ 5 agents
eat_analysis.json, serp_analysis.json, entity_gaps.json,
psychology_analysis.json, funnel_analysis.json (Phase 3)
  ↓ opportunity_detector.py
content_opportunities.json (Phase 4)
  ↓ synthesis_agent.py
synthesis.json (Phase 5)
  ↓ compiler.py
reports/**/*.md (Phase 6)
  ↓ qa_agent.py
qa_audit.json (Phase 7)
```

**Subagent Path:**
```
audit_state.json (Layer 1 — crawlers)
  ↓ normalizer.py
structured_pages.json (Layer 1 — normalizer)
  ↓ data_prep.py
analysis_prep.json (Layer 1.5 — pre-computation)
  ↓ 5 parallel subagents (Haiku/Sonnet)
eat_analysis.json, serp_analysis.json, entity_gaps.json,
psychology_analysis.json, funnel_analysis.json (Layer 2)
  ↓ Opportunity subagent (Sonnet)
content_opportunities.json (Layer 2.5)
  ↓ Synthesis subagent (Opus)
synthesis.json (Layer 3)
  ↓ 2 parallel subagents
reports/**/*.md (Report Compiler, Sonnet) + qa_audit.json (QA Verifier, Haiku) (Layer 3.5)
```

For each file, verify:
- File exists after its phase runs
- File is valid JSON (parseable)
- File has expected top-level keys
- Data flows correctly (e.g., URLs in synthesis match URLs in structured_pages)

### Task 9.5 — Determinism Check
Run full pipeline twice on same input data:
- Compare all `.seo-memory/*.json` outputs (excluding timestamps)
- Outputs must be functionally identical
- Report files must be identical

### Task 9.6 — Performance Baseline
Measure and record:
- Phase 1 (crawling): time for 2 site + 5 competitor URLs
- Phase 2 (normalization): time
- Phase 3 (all agents): time
- Phase 5 (synthesis): time
- Total pipeline time
- Peak memory usage (if possible)
- Total `.seo-memory/` disk usage

### Task 9.7 — Error Recovery Testing
Test failure scenarios:
- Delete `structured_pages.json` → Phase 3 should fail with clear error message
- Delete `synthesis.json` → Phase 6 should fail with clear error message
- Invalid JSON in `audit_state.json` → Phase 2 should crash with traceable error
- Missing API keys → Phases 8 (SERP) and 9 (LLM) should degrade gracefully

### Task 9.8 — Final Output Quality Assessment
Read the generated reports as an executive would:

**Product report should answer:**
- What's wrong with this page?
- What should we fix first?
- What evidence supports each recommendation?

**Strategy report should answer:**
- What content should we create next?
- Why? (competitor evidence)

**Competitor report should answer:**
- Who are our competitors?
- What are they covering that we're not?

Rate each report: 1 (useless) to 5 (decision-ready).

### Task 9.9 — Create Evaluation Metrics Summary
After all tests, compile:
```json
{
  "python_path": {
    "crawler_accuracy": "95%",
    "normalizer_accuracy": "100%",
    "eat_agent_accuracy": "70% (false positives from negation blindness)",
    "serp_agent_accuracy": "85% (semantic gaps not detected)",
    "entity_agent_accuracy": "90% (vocabulary dependent)",
    "psychology_agent_accuracy": "80% (above-fold proxy crude)",
    "funnel_agent_accuracy": "95% (page_type override reliable)",
    "synthesis_quality": "60% (concat not synthesize, no dedup)",
    "report_quality": "3/5 (accurate but not executive-ready)",
    "qa_agent_coverage": "70% (string matching, no data lookup)"
  },
  "subagent_path": {
    "crawler_accuracy": "95% (shared)",
    "normalizer_accuracy": "100% (shared)",
    "eat_agent_accuracy": "TBD (negation blindness resolved)",
    "serp_agent_accuracy": "TBD (semantic comparison enabled)",
    "entity_agent_accuracy": "TBD (relevance ordering enabled)",
    "psychology_agent_accuracy": "TBD (holistic evaluation enabled)",
    "funnel_agent_accuracy": "TBD (validates pre-computed stages)",
    "synthesis_quality": "TBD (dedup + cross-referencing enabled)",
    "report_quality": "TBD",
    "qa_agent_coverage": "TBD (actual data lookup enabled)"
  }
}
```

Save to `seo-orchestrator/tests/evaluation_metrics.json`.

### Task 9.10 — Subagent Path E2E Test
Run the full subagent pipeline:
```bash
# Invoke /seo-audit all
```
Verify:
- All output files exist (same set as Python path + `analysis_prep.json`)
- All JSON files are valid and parseable
- No auto-rerun triggered (QA Verifier reports but doesn't loop)
- Reports generated successfully

### Task 9.11 — Cross-Mode Comparison
Run both paths on the same benchmark data and compare:
- **Schema compatibility:** Both paths produce same top-level JSON keys in every output file
- **Output quality delta:** Compare synthesis.json from both paths — subagent should have fewer duplicate actions and cross-referenced evidence
- **Report quality:** Compare generated reports — subagent should produce more specific, evidence-backed recommendations
- **File completeness:** Subagent path also produces `analysis_prep.json` (Python path does not)

## Success Criteria
- [ ] Full pipeline runs without errors — both paths
- [ ] All output files exist and are valid JSON — both paths
- [ ] Data flows correctly across all phases — both paths (subagent includes `analysis_prep.json`)
- [ ] Phase-by-phase execution works with existing dependencies — Python path
- [ ] Deterministic outputs (same input = same output) — Python path only (subagent path is non-deterministic)
- [ ] Graceful failures with clear error messages — both paths
- [ ] Evaluation metrics documented — both paths
- [ ] Report quality assessed and scored — both paths
- [ ] Subagent path E2E runs successfully with no auto-rerun
- [ ] Cross-mode comparison confirms schema compatibility
