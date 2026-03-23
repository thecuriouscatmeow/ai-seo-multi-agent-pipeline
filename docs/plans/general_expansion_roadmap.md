# General Expansion Roadmap

**Status:** Phase 1 (Ecowell-specific) in progress. General expansion is a future phase — do not implement now.
**Created:** 2026-03-17

---

## Vision

Expand from an Ecowell-specific SEO audit tool to a general-purpose enterprise SEO audit system that can evaluate any domain type (SaaS, finance, e-commerce, health, etc.) with domain-appropriate scoring criteria.

---

## Architecture Principle

**Hardcode pipeline logic. Externalize domain knowledge.**

The crawling, structuring, analysis pipeline, synthesis, and reporting layers are universal — they work the same regardless of domain. What changes across domains is the *judgement criteria*: what counts as "expertise" for a SaaS product is completely different from a nutraceutical.

```
Pipeline (hardcoded)          Domain Knowledge (swappable)
─────────────────────         ──────────────────────────────
Layer 1: Crawl                .seo-context/rubrics/eeat_<domain>.md
Layer 1.5: Pre-compute        .seo-context/brand_strategy.md
Layer 2: Analyze         ←──  .seo-context/config.yaml
Layer 2.5: Opportunities
Layer 3: Synthesize
Layer 3.5: Report
```

---

## Plugin Pattern

Each domain type has its own rubric set under `.seo-context/rubrics/`:

```
.seo-context/rubrics/
├── eeat_health_supplements.md   ← EXISTS (Phase 1)
├── eeat_saas.md                 ← future
├── eeat_finance.md              ← future
└── eeat_generic_content.md      ← future
```

The E-E-A-T subagent reads the rubric file before scoring. To change domain: update the rubric file path in SKILL.md section 2.1. No other code changes needed.

---

## Current State (Phase 1 — Ecowell)

- Health supplements rubric: `seo-orchestrator/.seo-context/rubrics/eeat_health_supplements.md`
- Trust/Expertise/Experience/Authoritativeness scored with exact level definitions specific to nutraceuticals
- Scoring sequence enforced: Trust → Expertise → Experience → Authoritativeness

---

## Future: Site-Init Skill

A future `site-init` skill would:
1. Read site metadata (industry, product type, regulatory context)
2. Auto-select the matching rubric file, OR
3. Generate a new rubric file for an unsupported domain type using an LLM

This would make onboarding a new client a one-command operation.

---

## What NOT to Build Now

- Do not create rubric files for domains not yet in scope
- Do not add multi-tenancy to the pipeline
- Do not generalize config.yaml beyond Ecowell's structure
- Do not implement site-init

General expansion begins after Ecowell QA-9 passes and production reports are delivered.
