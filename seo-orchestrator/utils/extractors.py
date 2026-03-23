"""
Extractors — Consolidated Computational Functions
==================================================
Pure functions extracted from Phase 3 agents for reuse by both
the Python agent wrappers and the /seo-audit skill's data_prep module.

No I/O, no logging, no side effects — just computation.
"""

from __future__ import annotations

import re
from collections import Counter


# ═══════════════════════════════════════════════════════════════════════════════
# From eat_agent.py
# ═══════════════════════════════════════════════════════════════════════════════

REFERENCE_PATTERNS = [
    r"https?://\S+\.(gov|edu|org|nih\.gov|pubmed)",  # authoritative external refs
    r"\[\d+\]",          # inline citation markers [1]
    r"et al\.",          # academic citation style
]


def count_references(text: str) -> int:
    """Count authoritative reference patterns in text."""
    count = 0
    for pattern in REFERENCE_PATTERNS:
        count += len(re.findall(pattern, text, re.IGNORECASE))
    return count


# ═══════════════════════════════════════════════════════════════════════════════
# SERP heading utilities (used by data_prep.py for subagent pre-computation)
# ═══════════════════════════════════════════════════════════════════════════════

_STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "in", "to", "for",
    "is", "it", "with", "our", "your", "we", "you", "on", "at",
    "by", "from", "as", "are", "how",
}


def normalize_heading(text: str) -> str:
    """Lowercase + strip punctuation for heading comparison."""
    return re.sub(r"[^a-z0-9 ]+", "", text.lower()).strip()


def extract_heading_keywords(heading: str, stop_words: set[str] | None = None) -> set[str]:
    """Extract meaningful words from a heading."""
    stops = stop_words or _STOP_WORDS
    return {w for w in normalize_heading(heading).split() if w not in stops and len(w) > 2}


# ═══════════════════════════════════════════════════════════════════════════════
# Entity functions — used by utils/data_prep.py + Entity subagent in /seo-audit
# ═══════════════════════════════════════════════════════════════════════════════

ENTITY_VOCABULARY: list[str] = [
    # Proteins & amino acids
    "protein", "whey protein", "plant protein", "casein", "collagen",
    "amino acid", "leucine", "isoleucine", "valine", "bcaa", "eaa",
    "glutamine", "arginine", "lysine", "tryptophan",
    # Vitamins
    "vitamin a", "vitamin b", "vitamin b12", "vitamin c", "vitamin d",
    "vitamin d3", "vitamin e", "vitamin k", "niacin", "riboflavin",
    "thiamine", "folate", "folic acid", "biotin",
    # Minerals
    "calcium", "magnesium", "zinc", "iron", "selenium", "potassium",
    "phosphorus", "manganese", "chromium", "copper", "iodine",
    # Gut & digestion
    "probiotic", "prebiotic", "digestive enzyme", "fibre", "fiber",
    "gut health", "microbiome", "lactobacillus", "bifidobacterium",
    "inulin", "psyllium",
    # Adaptogens & herbs
    "ashwagandha", "turmeric", "ginger", "curcumin", "ginseng",
    "rhodiola", "holy basil", "moringa", "brahmi", "amla",
    "shatavari", "triphala",
    # Omega / fats
    "omega-3", "omega 3", "fish oil", "dha", "epa", "flaxseed",
    "mct oil", "coconut oil",
    # Energy & metabolism
    "energy", "metabolism", "metabolic", "thermogenic", "caffeine",
    "coenzyme q10", "coq10", "l-carnitine", "creatine",
    # Immunity
    "immunity", "immune", "antioxidant", "elderberry", "echinacea",
    "quercetin", "resveratrol", "glutathione",
    # Women's / men's health
    "hormonal balance", "testosterone", "estrogen", "menopause",
    "pcos", "fertility", "prenatal",
    # Health goals
    "weight loss", "weight management", "muscle gain", "muscle recovery",
    "sleep", "stress", "anxiety", "mood", "cognitive", "brain health",
    "joint health", "bone health", "hair growth", "skin health",
    # Product/quality concepts
    "bioavailability", "absorption", "third-party tested", "gmp",
    "organic", "non-gmo", "vegan", "gluten-free", "sugar-free",
    "preservative-free", "natural", "clinically studied",
]


def extract_entities(text: str, vocab: list[str]) -> list[str]:
    """Return list of entities from vocab found in text (case-insensitive)."""
    text_lower = text.lower()
    found: list[str] = []
    for entity in vocab:
        pattern = r"\b" + re.escape(entity) + r"\b"
        if re.search(pattern, text_lower):
            found.append(entity)
    return found


def extract_entities_from_clusters(clusters: dict) -> list[str]:
    """
    Extract entity terms from a product's keyword_clusters JSON.
    Pulls ingredient entity names and benefit keywords into a flat list
    so they can be merged into the vocabulary for that product's pages.
    """
    entities: list[str] = []

    # Ingredients — primary actives (entity_name + local_name + keywords)
    for ingredient_data in clusters.get("ingredient_focus", {}).get("primary_actives", {}).values():
        for field in ("entity_name", "local_name"):
            val = ingredient_data.get(field, "")
            if val:
                entities.append(val.lower())
        entities.extend(kw.lower() for kw in ingredient_data.get("keywords", []))

    # Ingredients — supporting
    for ingredient_data in clusters.get("ingredient_focus", {}).get("supporting_ingredients", {}).values():
        val = ingredient_data.get("entity_name", "")
        if val:
            entities.append(val.lower())
        entities.extend(kw.lower() for kw in ingredient_data.get("keywords", []))

    # Benefit messaging — primary AND secondary benefits
    for benefit in clusters.get("benefit_messaging", {}).get("primary_benefits", {}).values():
        entities.extend(kw.lower() for kw in benefit.get("keywords", []))
    for benefit in clusters.get("benefit_messaging", {}).get("secondary_benefits", {}).values():
        entities.extend(kw.lower() for kw in benefit.get("keywords", []))

    # Use-case timing (morning/pre-meal/evening — each has a keywords list)
    for timing in clusters.get("use_case_timing", {}).values():
        entities.extend(kw.lower() for kw in timing.get("keywords", []))

    # Audience segments
    for segment in clusters.get("audience_segments", {}).values():
        entities.extend(kw.lower() for kw in segment.get("keywords", []))

    # Trust & clean label
    for trust in clusters.get("trust_and_clean_label", {}).values():
        entities.extend(kw.lower() for kw in trust.get("keywords", []))

    # Comparative keywords (safe comparisons only — skip danger_zone)
    safe_comp = clusters.get("comparative_keywords", {}).get("safe_comparisons", {})
    entities.extend(kw.lower() for kw in safe_comp.get("keywords", []))

    return list(set(entities))


def compute_coverage_score(found: int, total: int) -> int:
    """Map entity coverage ratio to a 0-10 score."""
    ratio = found / max(total, 1)
    if ratio >= 0.35:
        return 10
    if ratio >= 0.25:
        return 8
    if ratio >= 0.15:
        return 6
    if ratio >= 0.08:
        return 4
    if ratio >= 0.03:
        return 2
    return 0


# ═══════════════════════════════════════════════════════════════════════════════
# From psychology_agent.py
# ═══════════════════════════════════════════════════════════════════════════════

def compute_word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


def compute_sentence_count(text: str) -> int:
    return max(1, len(re.findall(r"[.!?]+", text)))


def compute_avg_sentence_length(text: str) -> float:
    wc = compute_word_count(text)
    sc = compute_sentence_count(text)
    return round(wc / sc, 1)


def compute_readability_label(avg_len: float) -> str:
    if avg_len <= 15:
        return "easy"
    if avg_len <= 22:
        return "moderate"
    return "complex"


# ═══════════════════════════════════════════════════════════════════════════════
# From funnel_agent.py
# ═══════════════════════════════════════════════════════════════════════════════

TOFU_URL_PATTERNS = ["/blog", "/learn", "/guide", "/article", "/how-to", "/tips", "/news"]
TOFU_HEADING_SIGNALS = [
    "what is", "how to", "benefits of", "why you should", "the truth about",
    "understanding", "guide to", "introduction to", "all about",
    "top tips", "best ways", "did you know",
]
TOFU_CONTENT_SIGNALS = [
    "you might be wondering", "let's explore", "in this article",
    "learn more", "educational", "beginners", "for everyone",
]

MOFU_URL_PATTERNS = ["/compare", "/vs", "/versus", "/ingredient", "/collection", "/category"]
MOFU_HEADING_SIGNALS = [
    "vs", "versus", "compare", "difference between", "why choose",
    "which is better", "our ingredients", "how it works", "key ingredients",
    "side effects", "dosage", "where to buy",
]
MOFU_CONTENT_SIGNALS = [
    "compared to", "unlike other", "what sets us apart", "how we differ",
    "our formula", "our approach",
]

BOFU_URL_PATTERNS = ["/products", "/product", "/add-to-cart", "/buy", "/bundle", "/shop"]
BOFU_HEADING_SIGNALS = [
    "add to cart", "buy now", "shop now", "order now", "get yours",
    "subscribe & save", "bundle", "limited offer", "best seller",
    "customer reviews", "what our customers say", "as seen in",
]
BOFU_CONTENT_SIGNALS = [
    "add to cart", "checkout", "free shipping", "money-back guarantee",
    "30-day", "60-day", "90-day", "satisfaction guarantee",
]

PAGE_TYPE_STAGE = {"product": "bofu", "blog": "tofu", "collection": "mofu"}


def _signal_score(text: str, heading_signals: list[str], content_signals: list[str]) -> int:
    tl = text.lower()
    return sum(1 for s in heading_signals if s in tl) + sum(1 for s in content_signals if s in tl)


def _url_matches(url: str, patterns: list[str]) -> bool:
    url_lower = url.lower()
    return any(p in url_lower for p in patterns)


def classify_funnel_stage(page: dict) -> str:
    """Classify a page into tofu/mofu/bofu funnel stage."""
    url = page.get("url", "")
    page_type = page.get("page_type", "")
    text = ""
    for h in page.get("headings", []):
        if isinstance(h, dict):
            text += f" {h.get('text', '')} {h.get('content', '')}"
        elif isinstance(h, str):
            text += f" {h}"
    for field in ("title", "meta_description", "content"):
        val = page.get(field, "")
        if isinstance(val, str):
            text += f" {val}"

    if page_type in PAGE_TYPE_STAGE:
        return PAGE_TYPE_STAGE[page_type]

    if _url_matches(url, TOFU_URL_PATTERNS):
        return "tofu"
    if _url_matches(url, MOFU_URL_PATTERNS):
        return "mofu"
    if _url_matches(url, BOFU_URL_PATTERNS):
        return "bofu"

    tofu_s = _signal_score(text, TOFU_HEADING_SIGNALS, TOFU_CONTENT_SIGNALS)
    mofu_s = _signal_score(text, MOFU_HEADING_SIGNALS, MOFU_CONTENT_SIGNALS)
    bofu_s = _signal_score(text, BOFU_HEADING_SIGNALS, BOFU_CONTENT_SIGNALS)

    scores = {"tofu": tofu_s, "mofu": mofu_s, "bofu": bofu_s}
    return max(scores, key=lambda k: scores[k]) if max(scores.values()) > 0 else "bofu"


def compute_funnel_score(stage: str, stage_distribution: Counter, total: int) -> int:
    """Score how well this page's stage is balanced in the overall funnel."""
    if total == 0:
        return 0
    tofu_pct = stage_distribution["tofu"] / total
    mofu_pct = stage_distribution["mofu"] / total
    bofu_pct = stage_distribution["bofu"] / total
    if bofu_pct > 0.7:
        return 3
    if tofu_pct < 0.1:
        return 5
    if mofu_pct < 0.1:
        return 6
    return 9
