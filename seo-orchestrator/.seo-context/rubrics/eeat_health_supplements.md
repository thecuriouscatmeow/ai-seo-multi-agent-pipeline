# E-E-A-T Scoring Rubric — Health Supplements

**Domain:** Nutraceuticals / Health Supplements (e.g., Ecowell Diabevita)
**Version:** 1.0 | Created: 2026-03-17
**Used by:** E-E-A-T subagent in `/seo-audit` (SKILL.md section 2.1)

---

## Scoring Rules

- Each dimension scores 0–10 using **exact definitions** from the tables below.
- If a page sits between two levels, assign the **lower** score.
- Score dimensions in sequence: **Trust → Expertise → Experience → Authoritativeness**
  (Trust gates everything — see Improvement Sequence Rule below.)

---

## Trust (T) — Score First. Gates Everything Else.

| Score | Exact definition: what IS present / what is NOT |
|---|---|
| 0 | No certifications mentioned. No policy pages. Claims like "clinically proven" appear with zero verification. |
| 2 | FSSAI or GMP mentioned by name only — no license number, no badge, no link. Return policy exists but requires navigation to find. |
| 4 | FSSAI license number visible on page. Refund/return policy linked in footer or product page. SSL implied by URL only. |
| 6 | FSSAI + GMP/ISO visible with verifiable numbers. Satisfaction guarantee stated with terms (e.g., "30-day money-back"). Secure checkout badge present. |
| 8 | All of 6 + Certificate of Analysis (CoA) linked or downloadable. Third-party testing lab named. |
| 10 | All of 8 + named doctor/nutritionist with verifiable credentials endorsing the product. Multiple certifications with public verification links. |

**Action format for Trust gaps:**
```
Current: Trust score = [N] — [exact condition from table above]
Action: [specific change — e.g., "Add FSSAI license number XXXXXXXX to product page header"]
Expected after action: Trust score → [target N]
Prerequisite for: Expertise signals will only be believed once Trust is established
Re-evaluate: 30 days after publishing change
```

---

## Expertise (E) — Score Only After Trust ≥ 4

| Score | Exact definition |
|---|---|
| 0 | No scientific terminology. No dosage data. No mechanism of action. |
| 2 | Scientific terms present (e.g., "chromium", "berberine") but no dosage, no mechanism, no citation. Ingredient list only. |
| 4 | Dosage data present (mg/mcg per serving) AND at least one mechanism stated ("chromium improves insulin sensitivity"). No citation. |
| 6 | Dosage + mechanism + 1–2 citations (named study, journal, or PMID number). Bioavailability not addressed. |
| 8 | Dosage + mechanism + 2+ specific citations with PMID/DOI + bioavailability form explained (e.g., "chromium picolinate has 2.8× better absorption than chromium chloride"). |
| 10 | All of 8 + clinical trial data citing the specific formula used, explaining why this dose and form was selected over alternatives. |

**Action format for Expertise gaps:**
```
Current: Expertise score = [N] — [exact condition from table above]
Action: [specific change — e.g., "Add mechanism sentence: 'Berberine activates AMPK, which regulates glucose uptake in muscle cells'"]
Expected after action: Expertise score → [target N]
Prerequisite: Trust score must be ≥ 4 before expertise signals are credible to AI evaluators
Re-evaluate: 30 days after publishing change
```

---

## Experience (Exp) — First-Hand Signal Layer

| Score | Exact definition |
|---|---|
| 0 | No customer testimonials. No usage timeline guidance. No first-hand signals. |
| 2 | 1–3 generic star reviews ("great product, fast delivery") with no context. |
| 4 | Named testimonials with usage context ("I took this for 8 weeks alongside diet changes — my HbA1c dropped"). |
| 6 | Named testimonials + usage timeline explicitly stated ("visible results expected in 4–6 weeks of consistent use"). |
| 8 | All of 6 + before/after framing with measurable outcomes (HbA1c, fasting glucose, energy levels). |
| 10 | All of 8 + structured case study or user study with methodology, n=, and result metrics. |

---

## Authoritativeness (A) — Score Only After Trust ≥ 6 and Expertise ≥ 4

| Score | Exact definition |
|---|---|
| 0 | No external links. No citations. No third-party mentions. |
| 2 | 1–2 external links to general health blogs or non-authoritative sources. |
| 4 | 1+ link to .gov/.edu/.org/PubMed relevant to the product's health claims. |
| 6 | 3+ authoritative external links + at least one inbound mention (press, health publication, comparison article). |
| 8 | All of 6 + product named in third-party "best of" or comparison articles. |
| 10 | All of 8 + cited or recommended by a named medical professional externally (not on Ecowell's own site). |

---

## Improvement Sequence Rule (mandatory in all outputs)

Every gap in `gaps[]` must include a `sequence_priority` field. Enforce this order:

```
SEQUENCE: T (Trust) → E (Expertise) → Exp (Experience) → A (Authoritativeness)

Rationale for AI search:
- AI systems will not amplify expertise claims from an unverified source
- AI systems will not recommend a product without trust signals (certifications, policies)
- Authoritativeness (external citations) is earned, not created — it follows after content is credible
```

- No Expertise gap should be marked `sequence_priority: immediate` if Trust score < 4.
- No Authoritativeness gap should be marked `sequence_priority: immediate` if Trust < 6.

---

## Gap Schema (required output format)

```json
"gaps": [
  {
    "dimension": "<Trust|Expertise|Experience|Authoritativeness>",
    "current_score": <int>,
    "current_state": "<exact definition from rubric — what IS and IS NOT present>",
    "action": "<specific, implementable change — name exact content to add or remove>",
    "expected_score_after_action": <int>,
    "sequence_priority": "<immediate|after_trust_fixed|after_expertise_fixed>",
    "re_evaluate_days": 30
  }
]
```

**Rules for `action` field — no vague statements allowed:**
- BAD: "Add more expertise signals"
- GOOD: "Add PMID 23674806 citation after the berberine mechanism sentence on line 3 of the ingredients section"
- BAD: "Improve trust signals"
- GOOD: "Display FSSAI license number 10019022009757 in product page header below product name"
