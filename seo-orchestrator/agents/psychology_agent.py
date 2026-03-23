"""
Psychology Agent — Step 11
===========================
Evaluates customer psychology signals on each page:
  - Benefit clarity (benefit vs feature language)
  - Problem framing (problem-aware language near page top)
  - CTA detection (position and presence)
  - Readability (sentence length, paragraph density)

Input:  .seo-memory/structured_pages.json
Output: .seo-memory/psychology_analysis.json

Note: When invoked via /seo-audit, the real analysis is performed by a
Claude Code subagent (Sonnet). This Python wrapper provides backwards
compatibility for `python orchestrator.py --phase 3`.
"""

from __future__ import annotations

from agents.base_agent import BaseAgent
from utils.extractors import (
    compute_avg_sentence_length,
    compute_readability_label,
)


# ── Signal vocabularies ───────────────────────────────────────────────────────

BENEFIT_PHRASES = [
    "helps you", "supports", "boosts", "improves", "enhances",
    "promotes", "you'll feel", "you will", "your energy", "your health",
    "feel better", "stay healthy", "get stronger", "achieve", "transform",
    "experience", "power up", "maximize", "unlock", "revitalize",
    "feel confident", "naturally", "effortlessly", "works for you",
]

FEATURE_PHRASES = [
    "contains", "made with", "formulated with", "includes", "ingredients:",
    "per serving", "mg of", "mcg of", "each capsule", "each tablet",
    "proprietary blend", "supplement facts", "nutrition facts",
]

PROBLEM_PHRASES = [
    "tired of", "struggling with", "low energy", "feel sluggish",
    "can't sleep", "poor sleep", "weak immunity", "weight gain",
    "hair fall", "stress", "anxiety", "brain fog", "poor digestion",
    "gut issues", "bloating", "difficulty", "lack of",
]

CTA_PHRASES = [
    "add to cart", "buy now", "shop now", "order now", "get yours",
    "try now", "subscribe", "start today", "claim your", "check out",
    "learn more", "explore", "discover", "see results",
]


def _count_matches(text: str, phrases: list[str]) -> int:
    t = text.lower()
    return sum(1 for p in phrases if p in t)


def _benefit_ratio(text: str) -> float:
    benefits = _count_matches(text, BENEFIT_PHRASES)
    features = _count_matches(text, FEATURE_PHRASES)
    total = benefits + features
    if total == 0:
        return 0.0
    return round(benefits / total, 2)


def _psychology_score(
    benefit_ratio: float,
    problem_count: int,
    cta_found: bool,
    avg_sentence_len: float,
) -> int:
    score = 0
    score += min(4, round(benefit_ratio * 4))
    if problem_count >= 3:
        score += 2
    elif problem_count >= 1:
        score += 1
    if cta_found:
        score += 2
    if avg_sentence_len <= 15:
        score += 2
    elif avg_sentence_len <= 22:
        score += 1
    return min(10, score)


class PsychologyAgent(BaseAgent):
    agent_name = "PsychologyAgent"
    output_filename = "psychology_analysis.json"

    def run(self) -> dict:
        own_pages = self.load_structured_pages()
        self.logger.info(f"Running Psychology analysis over {len(own_pages)} pages...")

        # Load brand + product competitors for benchmarking
        comp_pages = self.load_competitor_pages_multi(["brand", "product"])

        results: list[dict] = []
        for page in own_pages:
            url = page.get("url", "unknown")
            full_text = self._all_text(page)

            words = full_text.split()
            above_fold_text = " ".join(words[:500])

            benefit_ratio = _benefit_ratio(full_text)
            problem_count = _count_matches(above_fold_text, PROBLEM_PHRASES)
            cta_count = _count_matches(full_text, CTA_PHRASES)
            cta_found = cta_count > 0
            avg_len = compute_avg_sentence_length(full_text)
            readability = compute_readability_label(avg_len)

            psych_score = _psychology_score(benefit_ratio, problem_count, cta_found, avg_len)

            recs: list[str] = []
            if benefit_ratio < 0.4:
                recs.append(
                    "Shift copy from feature-listing to benefit-led language "
                    f"(current benefit ratio: {benefit_ratio:.0%})."
                )
            if problem_count == 0:
                recs.append(
                    "Add problem-framing language near the top of the page to create empathy "
                    "(e.g., 'Struggling with low energy?')."
                )
            if not cta_found:
                recs.append("No clear CTA detected. Add buy/shop/try buttons with action-oriented copy.")
            if readability == "complex":
                recs.append(
                    f"Average sentence length is {avg_len} words — simplify sentences to improve readability."
                )

            results.append(
                {
                    "url": url,
                    "page_type": page.get("page_type", "unknown"),
                    "psychology_score": psych_score,
                    "benefit_clarity": {
                        "benefit_phrase_count": _count_matches(full_text, BENEFIT_PHRASES),
                        "feature_phrase_count": _count_matches(full_text, FEATURE_PHRASES),
                        "benefit_ratio": benefit_ratio,
                    },
                    "problem_framing": {
                        "problem_phrase_count": problem_count,
                        "detected_above_fold": problem_count > 0,
                    },
                    "cta": {
                        "detected": cta_found,
                        "cta_phrase_count": cta_count,
                    },
                    "readability": {
                        "avg_sentence_length_words": avg_len,
                        "label": readability,
                    },
                    "recommendations": recs,
                }
            )

        # Compute competitor benchmark for context
        comp_scores = []
        for cp in comp_pages:
            cp_text = self._all_text(cp)
            cp_br = _benefit_ratio(cp_text)
            cp_prob = _count_matches(" ".join(cp_text.split()[:500]), PROBLEM_PHRASES)
            cp_cta = _count_matches(cp_text, CTA_PHRASES) > 0
            cp_avg = compute_avg_sentence_length(cp_text)
            comp_scores.append(_psychology_score(cp_br, cp_prob, cp_cta, cp_avg))

        avg_comp_score = round(
            sum(comp_scores) / max(len(comp_scores), 1), 1
        ) if comp_scores else None

        output = {
            "agent": self.agent_name,
            "total_pages": len(results),
            "average_psychology_score": round(
                sum(r["psychology_score"] for r in results) / max(len(results), 1), 1
            ),
            "competitor_benchmark": {
                "average_score": avg_comp_score,
                "competitor_count": len(comp_pages),
                "competitor_types": ["brand", "product"],
            },
            "pages": results,
        }

        self.save_output(output)
        return output
