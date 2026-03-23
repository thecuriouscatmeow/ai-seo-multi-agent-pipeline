# Phase 7 — QA Agent
Plan: v2 | Steps: 24–26 | Status: ✅ Complete

## Tasks
- [x] **Step 24** — Build `qa_agent.py`: validate reports for unsupported claims
- [x] **Step 25** — Detect contradictions and missing data references
- [x] **Step 26** — Implement re-run loop: if QA fails → re-run synthesis agent

## Key Files
- `agents/qa_agent.py`
- `reports/` (input for validation)

## Definition of Done
Final report contains only verified, evidence-backed data.

## Notes
- This is the last gate before a report is considered "done".
- Must enforce the SRS principle: "LLM must never invent data."
