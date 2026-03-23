# QA Plan — SEO Intelligence Orchestrator Verification Harness
Created: 2026-03-14 | Status: Active | Parent Plan: plan_v2

## Goal
Systematically verify every layer of the pipeline: Data correctness, Transformation correctness, Agent reasoning correctness, and Decision correctness. Each phase is context-independent so it can run in a separate conversation without token carry-over.

## Dual Execution Modes

The pipeline supports two execution paths that produce schema-compatible outputs:

| | Python Path | Subagent Path |
|---|---|---|
| **Invocation** | `python orchestrator.py --phase N` | `/seo-audit <target>` |
| **Analysis engine** | Heuristic keyword matching (`agents/*.py`) | LLM-powered Claude Code subagents |
| **Pre-computation** | N/A | `utils/data_prep.py` → `analysis_prep.json` |
| **Shared utilities** | `utils/extractors.py` (constants + functions) | Same — subagents receive pre-computed metrics |
| **Strengths** | Fast, deterministic, 21/21 tests pass | Semantic understanding, cross-agent reasoning, deduplication |
| **Limitations** | Negation blindness, concat synthesis, no funnel consumption | Requires LLM API calls, non-deterministic |

**Key files introduced by the subagent refactor:**
- `seo-orchestrator/utils/extractors.py` — consolidated computational functions extracted from agent files (entity matching, heading normalization, readability, funnel classification, reference counting)
- `seo-orchestrator/utils/data_prep.py` — pre-computes all mechanical metrics before subagent dispatch → writes `.seo-memory/analysis_prep.json`
- `/seo-audit` skill (SKILL.md) — orchestrates the full pipeline via subagents with model-appropriate allocation (Haiku/Sonnet/Opus)

**QA approach:** Existing heuristic tests remain valid — they test the Python path and `extractors.py` regression. Each affected QA phase adds subagent path validation tasks.

## Four Verification Layers

```
Layer A — Data Extraction (Phases 1–2)
Layer B — Transformation & Normalization (Phase 3)
Layer C — Agent Reasoning (Phases 4–7)
Layer D — Decision & Output Quality (Phases 8–9)
```

Layers are independent. You can run Layer C without needing Layer A context — you just need the fixture files each phase specifies.

## Phase Index

| Phase | Layer | Name | Parallel? | Status | Mode |
|---|---|---|---|---|---|
| QA-0 | Setup | Ground Truth Benchmark | Start here | ⬜ | |
| QA-1A | A | Site Crawler Validation | ↕ parallel with QA-1B | ⬜ | |
| QA-1B | A | Competitor Crawler + SERP API Validation | ↕ parallel with QA-1A | ⬜ | |
| QA-2 | B | Normalizer + Schema Validation | after QA-1A | ⬜ | |
| QA-3A | C | E-E-A-T Agent Correctness | ↕ parallel: QA-3A–3E | ⬜ | dual-mode |
| QA-3B | C | SERP Subagent Correctness | ↕ parallel | ⬜ | subagent |
| QA-3C | C | Entity Agent Correctness | ↕ parallel | ⬜ | dual-mode |
| QA-3D | C | Psychology Agent Correctness | ↕ parallel | ⬜ | dual-mode |
| QA-3E | C | Funnel Agent Correctness | ↕ parallel | ⬜ | dual-mode |
| QA-4 | C | Opportunity Detector Validation | after QA-3A–3E | ⬜ | dual-mode |
| QA-5 | C | Synthesis Agent Validation | after QA-4 | ⬜ | dual-mode |
| QA-6 | D | Report Compiler Validation | after QA-5 | ⬜ | |
| QA-7 | D | QA Agent + Loop Fix | after QA-5 | ⬜ | dual-mode |
| QA-8 | D | Competitor Discovery + Change Detector | ↕ parallel with QA-6 | ⬜ | |
| QA-9 | D | End-to-End Pipeline Smoke Test | after all above | ⬜ | dual-mode |

## Parallelism Map

### Python Path (`orchestrator.py --phase N`)
```
QA-0 (benchmark)
  │
  ├── QA-1A (site crawler)  ──┐
  │                            ├── QA-2 (normalizer)
  └── QA-1B (competitor/SERP) ─┘       │
                                        ├── QA-3A (EEAT)  ─┐
                                        ├── QA-3C (Entity) ├── QA-4 (Opportunity)
                                        ├── QA-3D (Psych)  │       │
                                        └── QA-3E (Funnel) ┘       │
                                                                    ├── QA-5 (Synthesis)
                                                                    │       │
                                                              QA-8 ─┤       ├── QA-6 (Reports)
                                                                    │       └── QA-7 (QA Loop)
                                                                    │
                                                                    └── QA-9 (E2E Smoke)
```

### Subagent Path (`/seo-audit <target>`)
```
QA-0 (benchmark)
  │
  ├── QA-1A (site crawler)  ──┐
  │                            ├── QA-2 (normalizer)
  └── QA-1B (competitor/SERP) ─┘       │
                                  data_prep.py → analysis_prep.json
                                        │
                                        ├── EEAT subagent (Haiku)   ─┐
                                        ├── SERP subagent (Haiku) ←QA-3B
                                        ├── Entity subagent (Haiku)  ├─ Opportunity (Sonnet, Layer 2.5)
                                        ├── Psychology subagent (Sonnet) │        │
                                        └── Funnel subagent (Haiku)  ┘        │
                                                                       Synthesis (Opus, Layer 3)
                                                                               │
                                                                    ┌──────────┼──────────┐
                                                              QA-8  │  Report Compiler    QA Verifier
                                                                    │  (Sonnet)           (Haiku)
                                                                    │
                                                                    └── QA-9 (E2E Smoke)
```

## Target Outputs

The system should produce **decision intelligence**, not raw data dumps.

Good synthesis output:
```
Action: Add section "Complete Amino Acid Profile"
Reason:
  - SERPAgent: competitor heading "Amino Acid Profile" has no equivalent
  - EntityAgent: amino acid coverage gap (leucine, valine missing)
  - PsychologyAgent: benefit clarity weak on ingredient detail
Priority: HIGH
```

Good competitor intelligence:
```
Competitor added section: "protein digestion speed"
Possible strategy: target digestion keywords
```

Good opportunity detection:
```
Topic: plant protein digestion
Competitor coverage: HIGH | Search volume: RISING | Your coverage: NONE
Recommendation: create article + link to product page
```

## Known Issues to Fix During QA
1. **QA Agent infinite loop** — ~~Phase 7 reruns Phase 5 on failure, but same inputs = same outputs. Need max_retries guard.~~ **RESOLVED (subagent path):** `/seo-audit` runs QA once with no rerun loop. Python path has one-retry guard (not infinite).
2. **SynthesisAgent is concat, not synthesis** — ~~merges findings without cross-agent reasoning or deduplication.~~ **RESOLVED (subagent path):** Opus subagent performs real cross-agent deduplication, cross-referencing, and priority ranking. Python wrapper retained for backwards compatibility.
3. **Existing tests are smoke tests** — check "did it run" not "is it correct". E.g. `assert len(all_missing) >= 0` can never fail.
4. **No normalizer test against real crawl data**.
5. **`infer_page_type()` only handles ecowellonline.com URLs** — competitor URLs all become "unknown".
6. **LLM client only implements Gemini** — Claude path returns error string.
7. **E-E-A-T negation blindness** — ~~"No research supports this" counts "research" as a positive signal.~~ **RESOLVED (subagent path):** Subagent evaluates signals semantically. Python heuristic retained for backwards compatibility.
8. **SynthesisAgent ignores funnel_analysis.json** — ~~Phase 3 produces funnel analysis but synthesis doesn't consume it.~~ **RESOLVED (subagent path):** Synthesis subagent reads all 7 inputs including funnel_analysis.json.

## File Reference (Token-Optimized)

### Core Pipeline
| Component | File | Lines |
|---|---|---|
| Orchestrator | `seo-orchestrator/orchestrator.py` | 278 |
| Config | `seo-orchestrator/config.yaml` | 68 |

### Layer A — Data Extraction
| Component | File | Lines |
|---|---|---|
| Site Crawler | `seo-orchestrator/crawler/site_crawler.py` | 397 |
| Competitor Crawler | `seo-orchestrator/crawler/competitor_crawler.py` | 135 |
| SERP Service | `seo-orchestrator/utils/serp_service.py` | 74 |

### Layer B — Transformation
| Component | File | Lines |
|---|---|---|
| Normalizer | `seo-orchestrator/structuring/normalizer.py` | 323 |
| Schema | `seo-orchestrator/structuring/schema.py` | 127 |
| Validator | `seo-orchestrator/structuring/validator.py` | 110 |

### Shared Utilities (Subagent Refactor)
| Component | File | Purpose |
|---|---|---|
| Extractors | `seo-orchestrator/utils/extractors.py` | Consolidated computational functions (entity matching, heading normalization, readability, funnel classification, reference counting) |
| Data Prep | `seo-orchestrator/utils/data_prep.py` | Pre-computes all mechanical metrics → `analysis_prep.json` |
| Skill | `/seo-audit` SKILL.md | Orchestrates subagent pipeline (Haiku/Sonnet/Opus) |

### Layer C — Agent Reasoning
| Component | File | Lines |
|---|---|---|
| Base Agent | `seo-orchestrator/agents/base_agent.py` | 167 |
| E-E-A-T Agent | deleted — Haiku subagent in `/seo-audit` | — |
| Entity Agent | deleted — `utils/data_prep.py` + Haiku subagent | — |
| Psychology Agent | `seo-orchestrator/agents/psychology_agent.py` | 194 |
| Funnel Agent | `seo-orchestrator/agents/funnel_agent.py` | 190 |
| Opportunity Detector | `seo-orchestrator/agents/opportunity_detector.py` | 137 |
| Synthesis Agent | `seo-orchestrator/agents/synthesis_agent.py` | 171 |

### Layer D — Output & Decision
| Component | File | Lines |
|---|---|---|
| Report Compiler | `seo-orchestrator/reporting/compiler.py` | 202 |
| QA Agent | `seo-orchestrator/agents/qa_agent.py` | 140 |
| Competitor Discovery | `seo-orchestrator/agents/competitor_discovery.py` | 120 |
| Change Detector | `seo-orchestrator/agents/change_detector.py` | 121 |
| Programmatic Generator | `seo-orchestrator/generator/programmatic_generator.py` | 204 |
| LLM Client | `seo-orchestrator/utils/llm_client.py` | 80 |

### Data Files
| File | Purpose |
|---|---|
| `.seo-memory/audit_state.json` | Raw crawl output (Phase 1) |
| `.seo-memory/competitor_cache.json` | Competitor crawl data (Phase 1) |
| `.seo-memory/structured_pages.json` | Normalized canonical pages (Phase 2) |
| `.seo-memory/eat_analysis.json` | E-E-A-T signals (Phase 3) |
| `.seo-memory/serp_analysis.json` | SERP heading gaps (Phase 3) |
| `.seo-memory/entity_gaps.json` | Entity coverage gaps (Phase 3) |
| `.seo-memory/psychology_analysis.json` | Persuasion signals (Phase 3) |
| `.seo-memory/funnel_analysis.json` | Funnel stage classification (Phase 3) |
| `.seo-memory/analysis_prep.json` | Pre-computed metrics for subagent path (Layer 1.5) |
| `.seo-memory/content_opportunities.json` | Gap analysis (Phase 4) |
| `.seo-memory/synthesis.json` | Merged recommendations (Phase 5) |
| `.seo-memory/qa_audit.json` | Evidence verification (Phase 7) |
| `.seo-memory/discovered_competitors.json` | SERP discovery (Phase 8) |
| `.seo-memory/programmatic_content.json` | Generated drafts (Phase 9) |

### Existing Tests
| File | Covers |
|---|---|
| `agents/tests/test_phase3_integration.py` | Entity, Psychology, Funnel agents (smoke) — SERP handled by subagent |
| `agents/tests/test_phase4_opportunity.py` | Opportunity detector |
| `agents/tests/test_phase5_synthesis.py` | Synthesis agent |
| `agents/tests/test_phase6_reporting.py` | Report compiler |
| `agents/tests/test_phase7_qa.py` | QA agent |
| `agents/tests/test_phase8_discovery.py` | Competitor discovery |
| `agents/tests/test_phase8_changes.py` | Change detector |
| `agents/tests/test_phase9_generator.py` | Programmatic generator |

### Context Files
| File | Purpose |
|---|---|
| `.seo-context/brand_strategy.md` | Brand voice, USP, target audience |
| `.seo-context/keyword_bank.md` | Target keywords and clusters |
| `.seo-context/content_templates.md` | Content generation templates |
