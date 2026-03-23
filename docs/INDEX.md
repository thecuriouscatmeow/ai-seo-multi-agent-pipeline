# Documentation Index
> Entry point for all project docs. Read this first. Always.
> Last updated: 2026-03-15 (session 4) | Active Plan: QA_14_03_2026

---

## ⚠ Before Writing Any Test → `architecture/06_TESTING_ARCHITECTURE.md`
The Pipeline Ownership Map shows which QA phase owns each check at each layer.
**Read it before adding any new test or QA check — prevents duplicate coverage across phases.**

---

## Quick Status → `STATUS.md`
For "where are we / what's next" — read STATUS.md only.

---

## ⚠ Data Regeneration Rule

> **Any improvement or bug fix to a source file MUST be followed by regenerating all downstream data files before running tests or advancing to the next QA phase. Tests on stale data are invalid.**

| If you changed… | Run this | Regenerates |
|---|---|---|
| `crawler/site_crawler.py` | `python -m crawler.site_crawler` | `audit_state.json`, `tech_metrics.json`, `site_structure.json` |
| `crawler/competitor_crawler.py` | `python -m crawler.competitor_crawler` | `competitor_cache.json` |
| `structuring/normalizer.py` or `structuring/schema.py` | `python -m structuring.normalizer` | `structured_pages.json`, `ecowell_structured.json`, `competitors/*.json` |
| Any analysis agent | Re-run orchestrator or agent directly | Corresponding `.seo-memory/*.json` |

See `architecture/06_TESTING_ARCHITECTURE.md` for the full table.

---

## Quick Research → `RESEARCH.md`
For "what was decided / what do we know" — read RESEARCH.md only.

## File Map

| File | Purpose | Read when |
|---|---|---|
| `INDEX.md` | This file. Navigation map. | Always first |
| `STATUS.md` | Development snapshot: phase, task, blockers | Dev status queries |
| `RESEARCH.md` | Decisions, findings, open questions | Planning queries |
| `CHANGELOG.md` | One-line-per-change activity log | Audit / history |
| `KNOWN_ISSUES.md` | Ongoing bugs, workarounds, caveats | Debugging |
| `architecture/README.md` | **System Architecture & Design** | **Deep implementation dives** |
| `DEPENDENCY_MAP.md` | Component → files → phases map | Before touching components |
| `adrs/ADR_TIMELINE.md` | Architectural decisions log | Session start |

## Plans

| Version | File | Covers | Date | Status |
|---|---|---|---|---|
| v1 | `plans/plan_v1.md` | Initialization only | 2026-03-12 | Archived |
| v2 | `plans/plan_v2.md` | Full SRS: 9 phases, 32 steps | 2026-03-12 | Complete |
| QA | `plans/QA_14_03_2026/plan_qa.md` | **Verification harness: 15 QA phases** | 2026-03-14 | **Active** |
| Expansion | `plans/general_expansion_roadmap.md` | Architecture vision for multi-domain expansion | Before adding new domain-specific logic |

### v2 Phase Docs (archived into `plans/plan_v2/`)
| File | Phase |
|---|---|
| `plans/plan_v2/phase1_crawling.md` | Crawling Layer |
| `plans/plan_v2/phase2_structuring.md` | Data Structuring |
| `plans/plan_v2/phase3_analysis_agents.md` | Analysis Agents |
| `plans/plan_v2/phase4_opportunity.md` | Opportunity Detection |
| `plans/plan_v2/phase5_synthesis.md` | Synthesis Agent |
| `plans/plan_v2/phase6_reports.md` | Report Compiler |
| `plans/plan_v2/phase7_qa.md` | QA Agent |
| `plans/plan_v2/phase8_competitor_detection.md` | Competitor Monitoring |
| `plans/plan_v2/phase9_programmatic_seo.md` | Programmatic SEO |

### QA Phase Docs (active, in `plans/QA_14_03_2026/phases/`)
| File | Phase | Layer | Parallel? |
|---|---|---|---|
| `QA-0_ground_truth.md` | Ground Truth Benchmark | Setup | Start here |
| `QA-1A_site_crawler.md` | Site Crawler Validation | A: Data | ↕ with QA-1B |
| `QA-1B_competitor_and_serp.md` | Competitor + SERP Validation | A: Data | ↕ with QA-1A |
| `QA-2_normalizer.md` | Normalizer + Schema | B: Transform | After QA-1A |
| `QA-3A_eeat_agent.md` | E-E-A-T Agent Correctness | C: Reasoning | ↕ QA-3A–3E |
| `QA-3B_serp_agent.md` | SERP Agent Correctness | C: Reasoning | ↕ parallel |
| `QA-3C_entity_agent.md` | Entity Agent Correctness | C: Reasoning | ↕ parallel |
| `QA-3D_psychology_agent.md` | Psychology Agent Correctness | C: Reasoning | ↕ parallel |
| `QA-3E_funnel_agent.md` | Funnel Agent Correctness | C: Reasoning | ↕ parallel |
| `QA-4_opportunity_detector.md` | Opportunity Detector | C: Reasoning | After QA-3* |
| `QA-5_synthesis_agent.md` | Synthesis Agent | C: Reasoning | After QA-4 |
| `QA-6_report_compiler.md` | Report Compiler | D: Output | After QA-5 |
| `QA-7_qa_loop_fix.md` | QA Agent + Loop Fix | D: Output | After QA-5 |
| `QA-8_competitor_intelligence.md` | Competitor Intelligence | D: Output | ↕ with QA-6 |
| `QA-9_e2e_smoke.md` | End-to-End Smoke Test | All | After all |

## End Goal — What We Are Building Toward

> Read this every session. The micro-tests (QA-0 through QA-9) exist to guarantee this output is correct and trustworthy.

### Deliverable: Three Production Reports for Ecowell

| Report | Scope | Output file (expected) |
|---|---|---|
| **Brand / Homepage Report** | `ecowellonline.com/` — overall brand SEO positioning, site-wide technical issues, competitor brand benchmarking | `reports/opportunity_reports/brand_report.md` |
| **Diabevita Product Report** | `/products/anti-diabetic-powder-diabevita-sugar-control` — deep single-page audit | `reports/product_reports/diabevita_report.md` |
| **Diabevita Content Guide** | What to write, what sections to add/remove/compress, entity gaps vs. competitors, keyword opportunities | `reports/product_reports/diabevita_content_guide.md` |

### What Each Report Must Contain (Verifiable Standard)

**Brand / Homepage Report:**
- Technical SEO audit (titles, metas, schema, security headers, redirects, robots)
- Site-wide H1/H2 patterns, readability scores
- Brand positioning vs. Wellbeing Nutrition, Kapiva, Cosmix, Aceblend, Oziva
- E-E-A-T assessment at brand level
- Internal link structure and crawl depth

**Diabevita Product Report:**
- Full technical audit (vs. benchmark_truth.json ground truth)
- E-E-A-T score with evidence (citations, author signals, trust indicators)
- SERP keyword gap vs. Kapiva Dia Free, Wellbeing Diabetes Care, Organic India Sugar Balance
- Entity coverage gap (missing ingredients, mechanisms, clinical terms competitors cover)
- Funnel stage assessment (BoFu signals present/missing)
- Psychology signals (CTA quality, benefit framing, problem framing, social proof)
- Readability score and recommendation

**Diabevita Content Guide (actionable):**
- Sections to ADD (with justification: competitor has it, keyword gap, E-E-A-T signal)
- Sections to REMOVE or COMPRESS (thin content, duplicate signals, noise)
- Specific entities/keywords to incorporate (with source: which competitor ranks for what)
- Schema markup recommendations (FAQ, HowTo, MedicalWebPage where applicable)
- Title and meta rewrite with character counts
- Internal linking opportunities from other Ecowell pages

### Final Report Generation (After QA-9 Passes)

> Once QA-9 (End-to-End Smoke Test) passes, the pipeline must produce three production-ready reports that are exact, accurate, complete, and verifiable against `benchmark_truth.json` ground truth. No placeholder sections. No unsupported claims. Every claim must cite a source file.

| Report | Output path | Generation command |
|---|---|---|
| Brand / Homepage Report | `reports/opportunity_reports/brand_report.md` | `python -m orchestrator --report brand` |
| Diabevita Product Report | `reports/product_reports/diabevita_report.md` | `python -m orchestrator --report diabevita` |
| Diabevita Content Guide | `reports/product_reports/diabevita_content_guide.md` | `python -m orchestrator --report diabevita_content` |

**Completeness checklist before declaring reports done:**
- [ ] All sections listed in "What Each Report Must Contain" below are present and populated
- [ ] Every claim about a competitor is traceable to `competitor_cache.json` or `serp_analysis.json`
- [ ] Every SEO issue flagged matches `audit_state.json` or `structured_pages.json` `seo_issues[]`
- [ ] E-E-A-T scores cite specific on-page evidence (not generic statements)
- [ ] Entity gaps name specific missing ingredients/terms and identify which competitor has them
- [ ] Title and meta rewrites include exact character counts
- [ ] Schema recommendations specify exact `@type` values

### Data Required (All Must Be Present Before QA-9)
- `.seo-memory/audit_state.json` — Ecowell site crawl (7 pages) ✅
- `.seo-memory/competitor_cache.json` — All competitor pages (9 pages) ✅
- `.seo-memory/structured_pages.json` — Normalizer output ✅ QA-2 complete (16 pages, 60 tests pass)
- `.seo-memory/eat_analysis.json` — E-E-A-T agent output ⬜ verify in QA-3A
- `.seo-memory/serp_analysis.json` — SERP agent output ⬜ verify in QA-3B
- `.seo-memory/entity_gaps.json` — Entity agent output ⬜ verify in QA-3C
- `.seo-memory/psychology_analysis.json` — Psychology agent output ⬜ verify in QA-3D
- `.seo-memory/funnel_analysis.json` — Funnel agent output ⬜ verify in QA-3E
- `.seo-memory/content_opportunities.json` — Opportunity detector output ⬜ verify in QA-4
- `.seo-memory/synthesis.json` — Synthesis agent output ⬜ verify in QA-5
- `tests/fixtures/benchmark_truth.json` — QA-0 ground truth (16 pages) ✅

### Crawler Coverage (config.yaml → all URLs crawled)
- Ecowell site: 7 pages (homepage + 6 products) ✅
- Brand competitors: 5 homepages (Wellbeing, Aceblend, Kapiva, Cosmix, Oziva) ✅
- Diabevita product competitors: 4 pages (Kapiva ×2, Wellbeing, Organic India) ✅

---

## Resume Point
**Active: QA Verification Harness (plan QA_14_03_2026)**
Core pipeline (v2) complete. Now verifying correctness layer by layer.
QA-0 complete. Next: QA-1A (Site Crawler Validation).
Start with: `plans/QA_14_03_2026/plan_qa.md`
