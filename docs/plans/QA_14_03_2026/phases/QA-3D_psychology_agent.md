# QA-3D — Psychology Agent Correctness
Layer: C (Agent Reasoning) | Depends on: QA-2 | Parallel with: QA-3A–3C, 3E

## Objective
Verify the psychology agent correctly evaluates benefit clarity, problem framing, CTA presence, and readability. These are conversion signals, not SEO ranking factors — verify the output is actionable for CRO.

> **Dual-mode note:** Two execution paths exist:
> - **Python path:** Phrase counting via `psychology_agent.py`. Known issues: above-fold proxy (first 500 words), generic phrase matching.
> - **Subagent path:** LLM-powered **Sonnet** subagent (note: uses Sonnet, not Haiku) reads actual copy and evaluates quality holistically — benefit framing, problem empathy, CTA positioning, brand voice compliance. Known issues are **RESOLVED**.
>
> Tasks 3D.1–3D.7 test the Python path. Task 3D.8 validates the subagent path.

## Files to Read
- `seo-orchestrator/agents/psychology_agent.py` — full file (194 lines):
  - `BENEFIT_PHRASES` (lines 23–29) — 24 phrases
  - `FEATURE_PHRASES` (lines 31–35) — 13 phrases
  - `PROBLEM_PHRASES` (lines 37–42) — 17 phrases
  - `CTA_PHRASES` (lines 44–48) — 14 phrases
  - `_benefit_ratio()` (lines 78–84) — benefits / (benefits + features)
  - `_psychology_score()` (lines 87–109) — composite 0–10
  - `PsychologyAgent.run()` (lines 116–193) — above-fold proxy (first 500 words)
- `seo-orchestrator/utils/extractors.py` — `compute_word_count()`, `compute_sentence_count()`, `compute_avg_sentence_length()`, `compute_readability_label()` (shared with subagent path)
- `docs/agent_plan.md` — Psychology Subagent specification (Sonnet, Layer 2): holistic quality evaluation, brand voice check

## Files to Create/Modify
- `seo-orchestrator/tests/test_psychology_correctness.py` — new

## Tasks

### Task 3D.1 — Validate Benefit vs Feature Detection
Test `_count_matches()` and `_benefit_ratio()`:

| Input Text | Benefits | Features | Ratio |
|---|---|---|---|
| "This supplement helps you boost energy and supports immunity" | 3 (helps you, boosts, supports) | 0 | 1.0 |
| "Contains 20mg zinc, formulated with vitamin C, per serving" | 0 | 3 (contains, formulated with, per serving) | 0.0 |
| "Supports your health. Made with organic ingredients." | 1 | 1 | 0.5 |
| "" | 0 | 0 | 0.0 (division safe) |

### Task 3D.2 — Validate Problem Framing Detection
Test above-fold proxy (first 500 words):
- Text with "tired of low energy" in first 100 words → `problem_phrase_count >= 1`
- Text with problem phrases only after word 500 → `problem_phrase_count = 0` (above-fold miss)
- Multiple problem phrases → count all

### Task 3D.3 — Validate CTA Detection
- "Add to cart" → detected
- "Buy Now" → detected (case-insensitive via `text.lower()`)
- "Continue shopping" → NOT in CTA_PHRASES (this is nav, not CTA) — verify
- Page with no CTA → `detected: false`, should trigger recommendation

### Task 3D.4 — Validate Readability Scoring
Test `_avg_sentence_length()` and `_readability_label()`:
- 10 words per sentence → "easy"
- 18 words per sentence → "moderate"
- 25 words per sentence → "complex"
- Text with no sentence-ending punctuation → `_sentence_count()` returns 1 (safe)

### Task 3D.5 — Validate Composite Score
Test `_psychology_score()`:
- All signals strong (ratio=1.0, problems=3, CTA=true, short sentences) → score 10
- All signals weak (ratio=0, problems=0, no CTA, long sentences) → score 0
- Mixed signals → proportional score

### Task 3D.6 — Validate Recommendations
Check that recommendations trigger correctly:
- `benefit_ratio < 0.4` → "Shift copy from feature-listing..."
- `problem_count == 0` → "Add problem-framing language..."
- `cta_found == false` → "No clear CTA detected..."
- `readability == "complex"` → "Simplify sentences..."

### Task 3D.7 — Benchmark Validation
Run on benchmark pages:
- Product page with "Add to cart" → CTA detected, BoFu signals strong
- Blog page → likely no CTA, more benefit language
- Thin content page → low scores across the board

## Known Issues
- "Above fold" proxy (first 500 words) is crude — doesn't account for actual DOM position — **Python path only. Subagent reads full content and evaluates holistically.**
- Some benefit phrases are generic ("naturally", "experience") and may match non-benefit context — **Python path only. Subagent evaluates quality, not phrases.**
- CTA detection doesn't distinguish primary CTA from secondary navigation CTAs

### Task 3D.8 — Subagent Path Validation
Verify the Psychology subagent (Sonnet) produces correct output:
- **Holistic quality evaluation:** Subagent evaluates actual copy quality (compelling benefit framing, empathetic problem framing, clear CTAs) — not phrase counting
- **Brand voice check:** Subagent references `brand_strategy.md` language rules (supports/helps vs cures/treats)
- **Schema compat:** Output `psychology_analysis.json` has same top-level keys as Python path (psychology_score, benefit_clarity, problem_framing, cta, readability, recommendations)
- **`analysis_prep.json` consumption:** Subagent reads pre-computed readability metrics from `analysis_prep.json`

## Success Criteria
- [ ] Benefit ratio correctly separates benefit-led vs feature-led copy
- [ ] Problem framing only detected in above-fold proxy
- [ ] CTA detection correct for all CTA_PHRASES
- [ ] Readability scoring matches expected labels
- [ ] Recommendations trigger at documented thresholds
- [ ] Composite score proportional to signal strength
