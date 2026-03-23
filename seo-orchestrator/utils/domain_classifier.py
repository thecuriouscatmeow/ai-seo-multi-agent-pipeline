"""
Domain classifier module for categorizing competitor websites into one of four types:
"brand" | "product" | "seo" | "editorial".

Classification types:
    editorial  — Health/wellness authority publishers (e.g. Healthline, WebMD). Previously
                 "healthcare". These are informational, not direct commerce competitors.
    noise      — Marketplace / ecommerce aggregators (e.g. Amazon, Flipkart, 1mg). These
                 are not meaningful SEO competitors and should be filtered by callers.
    brand      — Direct D2C brand competitors (e.g. Kapiva, Oziva). Must be supplied
                 explicitly via known_brand_domains; there are no generic signals for brand.
    seo        — All other domains found ranking in SERPs for relevant keywords. These are
                 non-brand sites competing for the same organic real estate.

Pure function module — no I/O, no logging, no side effects.
"""

EDITORIAL_DOMAINS = {
    "healthline",
    "webmd",
    "mayoclinic",
    "medicalnewstoday",
    "verywellhealth",
    "healthshots",
    "thehealthsite",
}

NOISE_DOMAINS = {
    "amazon",
    "flipkart",
    "1mg",
    "netmeds",
    "pharmeasy",
    "nykaa",
    "bigbasket",
    "meesho",
}

EDITORIAL_SIGNALS = {
    "health",
    "med",
    "clinic",
    "doctor",
    "patient",
    "disease",
    "symptom",
    "treatment",
    "diabetes",
    "nutrition",
    "wellness",
}

NOISE_SIGNALS = {"shop", "cart", "buy", "price", "deal", "offer", "₹", "mrp"}


def classify_competitor(
    domain: str,
    snippets: list[str],
    known_brand_domains: set[str] | None = None,
) -> str:
    """
    Classify a competitor domain into one of: "editorial", "noise", "brand", or "seo".

    Args:
        domain: The website domain (e.g. "www.healthline.com" or "kapiva.in").
        snippets: Text snippets associated with the domain (search result titles,
                  descriptions, page content, etc.) used for signal-based fallback.
        known_brand_domains: Optional set of root domain names (e.g. {"kapiva", "oziva"})
                             that are known direct brand competitors. When a domain's root
                             matches an entry here it is classified as "brand".

    Returns:
        One of: "editorial", "noise", "brand", "seo"

    Classification order:
        1. Known editorial domains list  → "editorial"
        2. Known noise domains list      → "noise"
        3. known_brand_domains param     → "brand"
        4. Editorial signals count >= 2  → "editorial"
        5. Noise signals count >= 2      → "noise"
        6. Default                       → "seo"

    The default is "seo" (not "brand") because any unknown domain appearing in SERP
    results is competing for the same keywords, making it an SEO competitor by definition.
    Brand classification requires explicit knowledge of the brand; it cannot be inferred
    from generic signals alone.
    """
    # Normalise: strip www prefix, lowercase, extract root label
    cleaned_domain = domain.replace("www.", "").lower()
    root_domain = cleaned_domain.split(".")[0]

    # Step 1: Known editorial authority sites
    if root_domain in EDITORIAL_DOMAINS:
        return "editorial"

    # Step 2: Known marketplace / aggregator noise
    if root_domain in NOISE_DOMAINS:
        return "noise"

    # Step 3: Explicitly supplied brand competitors
    if known_brand_domains and root_domain in known_brand_domains:
        return "brand"

    # Step 4 & 5: Signal-based classification over combined text
    combined_text_lower = (cleaned_domain + " " + " ".join(snippets)).lower()

    editorial_count = sum(
        1 for signal in EDITORIAL_SIGNALS if signal in combined_text_lower
    )
    if editorial_count >= 2:
        return "editorial"

    noise_count = sum(1 for signal in NOISE_SIGNALS if signal in combined_text_lower)
    if noise_count >= 2:
        return "noise"

    # Step 6: Default — unknown SERP-ranking domain is an SEO competitor
    return "seo"


# ---------------------------------------------------------------------------
# Backward-compatibility alias
# ---------------------------------------------------------------------------

def classify_domain(domain: str, snippets: list[str]) -> str:
    """
    Deprecated. Use classify_competitor() instead.

    Thin wrapper that maps the old three-type return values to the new four-type
    scheme as closely as possible:
        "healthcare" → "editorial"
        "ecommerce"  → "noise"
        "brand"      → "seo"  (old default; without known_brand_domains we cannot
                                distinguish brand from seo, so we return "seo")

    Note: This wrapper cannot return "brand" because it has no access to
    known_brand_domains. Callers that need accurate brand classification must
    migrate to classify_competitor().
    """
    return classify_competitor(domain, snippets, known_brand_domains=None)
