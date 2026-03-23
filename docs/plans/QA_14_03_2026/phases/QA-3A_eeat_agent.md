# QA-3A — E-E-A-T Agent Correctness
Layer: C (Agent Reasoning) | Depends on: QA-2 | Parallel with: QA-3B–3E

## Objective
Verify the E-E-A-T agent produces meaningful analysis, not just keyword counting. The current implementation uses signal-word matching — validate that scores correlate with actual page quality, not just vocabulary density.

> **Dual-mode note:** Two execution paths exist:
> - **Python path:** Heuristic keyword matching via `eat_agent.py` (imports from `utils/extractors.py`). Known limitation: negation blindness.
> - **Subagent path:** LLM-powered Haiku subagent reads actual content and evaluates whether signals are genuine vs marketing. Negation blindness is **RESOLVED**.
>
> Tasks 3A.1–3A.5 test the Python path / `extractors.py` regression. Task 3A.6 validates the subagent path.

## Files to Read
- `seo-orchestrator/agents/eat_agent.py` — full file (161 lines):
  - `EXPERTISE_SIGNALS` (lines 21–30) — 28 terms
  - `TRUST_SIGNALS` (lines 32–38) — 17 terms
  - `AUTHOR_SIGNALS` (lines 40–43) — 9 terms
  - `REFERENCE_PATTERNS` (lines 45–49) — 3 regex patterns
  - `_count_signals()` (lines 52–54) — case-insensitive substring match
  - `_count_references()` (lines 57–61) — regex match count
  - `_score()` (lines 64–76) — threshold-based 0–10 scoring
  - `EEATAgent.run()` (lines 83–160) — weighted composite score
- `seo-orchestrator/agents/base_agent.py` — `_all_text()` (lines 123–140)
- `seo-orchestrator/utils/extractors.py` — `count_references()`, `REFERENCE_PATTERNS` (shared with subagent path)
- `docs/agent_plan.md` — E-E-A-T Subagent specification (Haiku, Layer 2): negation awareness, AI search focus

## Files to Create/Modify
- `seo-orchestrator/tests/test_eat_correctness.py` — new adversarial test file

## Tasks

### Task 3A.1 — Adversarial Text Tests
Create test cases that expose the keyword-matching weakness:

| Input Text | Python Path Behavior | Correct Behavior | Issue | Subagent Behavior |
|---|---|---|---|---|
| "No research supports this claim" | expertise signal detected ("research") | Should NOT count as evidence | False positive | **RESOLVED** — subagent detects negation |
| "This is not clinically proven" | expertise signal detected ("clinically") | Should NOT count | Negation blind | **RESOLVED** — subagent detects negation |
| "Published on our blog 2024" | expertise signal ("published") | Not a journal reference | Context-blind | **RESOLVED** — subagent evaluates context |
| "Dr. Oz recommends this" | author signal ("dr.") | Not a credentialed author attribution | No context check | **RESOLVED** — subagent evaluates credibility |
| "GMP certified facility" | trust signal | Correct | True positive | Correct |
| "[1] Smith et al. 2023. J Nutrition." | reference detected | Correct | True positive | Correct |

### Task 3A.2 — Validate Score Thresholds
Test `_score()` function with known inputs:
- 0 signals → score 0
- 1 signal with threshold (2,5,9,14) → score 2
- 5 signals → score 4
- 14 signals → score 8
- 15+ signals → score 10

Verify the composite weighting (expertise 0.35, trust 0.25, author 0.15, authority 0.25) produces sensible results:
- Product page with certifications but no author → medium score (~4–6)
- Blog with author + citations → high score (~7–9)
- Thin page with zero signals → score 0

### Task 3A.3 — Validate Gap Detection
Check gap messages trigger at correct thresholds:
- `expertise_score < 4` → "Low expertise signal" gap
- `trust_score < 4` → "Low trust signal" gap
- `author_score == 0` → "No author/reviewer attribution" gap
- `authority_score < 4` → "Low authority signal" gap

### Task 3A.4 — Benchmark Score Validation
Run agent on all 10 benchmark pages. Compare scores against manually assigned expectations:
- Page with strong E-E-A-T (citations, author, .gov links) → should score 7+
- Page with weak E-E-A-T (no citations, no author) → should score < 4
- Product page with certifications → should score 4–6

### Task 3A.5 — Document Known Limitations
Create a "limitation notes" section in test file documenting:
1. **Negation blindness** — "not clinically proven" counts as a positive signal — **Python path only. RESOLVED on subagent path.**
2. **No context awareness** — can't distinguish "published on blog" from "published in journal" — **Python path only. RESOLVED on subagent path.**
3. **No semantic analysis** — just substring matching, not NLP — **Python path only. RESOLVED on subagent path.**
4. **No competitor comparison** — E-E-A-T is scored in isolation, not relative to competitors

These limitations are acceptable for v1 heuristics but must be documented so stakeholders understand the gap. Items 1–3 are resolved when using the subagent path.

### Task 3A.6 — Subagent Path Validation
Verify the E-E-A-T subagent (Haiku) produces correct output:
- **Schema compat:** Output `eat_analysis.json` has same top-level keys as Python path (url, page_type, eat_score, signals, gaps[])
- **Negation awareness:** "No research supports this" should NOT produce a positive expertise signal
- **`analysis_prep.json` consumption:** Subagent reads pre-computed reference counts from `analysis_prep.json`
- **AI search focus:** Gaps should identify what prevents AI systems from trusting the content (not just low signal counts)

## Improvement Recommendations (for later, not now)
- Add negation detection: skip signal if preceded by "not", "no", "never", "isn't"
- Add reference quality scoring: `.gov` > `.edu` > `.org` > generic
- Wire in LLM for contextual E-E-A-T evaluation via `_llm_analyze()`

## Success Criteria
- [ ] Agent produces non-zero scores for pages with real expertise signals
- [ ] Agent produces zero/low scores for thin content
- [ ] False positive rate documented with adversarial tests
- [ ] Gap detection triggers at documented thresholds
- [ ] Scores on benchmark pages within expected ranges (from QA-0)
