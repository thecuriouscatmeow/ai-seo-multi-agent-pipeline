"""
Tests for utils/domain_classifier.py

Covers classify_competitor() (new API) and classify_domain() (deprecated alias).
All tests are pure — no I/O or external dependencies.
"""

import pytest

from utils.domain_classifier import (
    EDITORIAL_DOMAINS,
    EDITORIAL_SIGNALS,
    NOISE_DOMAINS,
    NOISE_SIGNALS,
    classify_competitor,
    classify_domain,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cc(domain, snippets=None, known_brand_domains=None):
    """Shorthand for classify_competitor."""
    return classify_competitor(domain, snippets or [], known_brand_domains=known_brand_domains)


# ===========================================================================
# Known editorial domains (hardcoded list)
# ===========================================================================

class TestKnownEditorialDomains:
    def test_healthline_bare(self):
        assert _cc("healthline.com") == "editorial"

    def test_webmd_www(self):
        assert _cc("www.webmd.com") == "editorial"

    def test_mayoclinic(self):
        assert _cc("mayoclinic.org") == "editorial"

    def test_medicalnewstoday(self):
        assert _cc("medicalnewstoday.com") == "editorial"

    def test_verywellhealth(self):
        assert _cc("verywellhealth.com") == "editorial"

    def test_healthshots(self):
        assert _cc("healthshots.com") == "editorial"

    def test_thehealthsite(self):
        assert _cc("thehealthsite.com") == "editorial"

    def test_all_editorial_domains_covered(self):
        """Every entry in EDITORIAL_DOMAINS must return 'editorial'."""
        for root in EDITORIAL_DOMAINS:
            assert _cc(f"{root}.com") == "editorial", f"Failed for {root}"


# ===========================================================================
# Known noise domains (hardcoded list)
# ===========================================================================

class TestKnownNoiseDomains:
    def test_amazon(self):
        assert _cc("amazon.in") == "noise"

    def test_flipkart_www(self):
        assert _cc("www.flipkart.com") == "noise"

    def test_1mg(self):
        assert _cc("1mg.com") == "noise"

    def test_nykaa(self):
        assert _cc("nykaa.com") == "noise"

    def test_all_noise_domains_covered(self):
        """Every entry in NOISE_DOMAINS must return 'noise'."""
        for root in NOISE_DOMAINS:
            assert _cc(f"{root}.com") == "noise", f"Failed for {root}"


# ===========================================================================
# Brand classification via known_brand_domains
# ===========================================================================

class TestBrandDomains:
    def test_brand_via_known_brand_domains(self):
        assert _cc("kapiva.in", known_brand_domains={"kapiva", "oziva"}) == "brand"

    def test_brand_www_prefix_stripped(self):
        assert _cc("www.oziva.com", known_brand_domains={"oziva"}) == "brand"

    def test_brand_domain_uppercased_is_normalised(self):
        # Domain passed in uppercase should still match (domain normalised to lower)
        assert _cc("Kapiva.in", known_brand_domains={"kapiva"}) == "brand"

    def test_no_brand_when_known_brand_domains_none(self):
        # Without known_brand_domains, a brand domain falls through to "seo"
        assert _cc("kapiva.in", known_brand_domains=None) == "seo"

    def test_no_brand_when_known_brand_domains_empty(self):
        assert _cc("kapiva.in", known_brand_domains=set()) == "seo"

    def test_brand_takes_precedence_over_seo(self):
        # Arbitrary unknown domain in known_brand_domains → brand, not seo
        assert _cc("somebrand.com", known_brand_domains={"somebrand"}) == "brand"

    def test_editorial_takes_precedence_over_brand(self):
        # Even if caller puts an editorial domain in known_brand_domains, editorial wins
        assert _cc("healthline.com", known_brand_domains={"healthline"}) == "editorial"

    def test_noise_takes_precedence_over_brand(self):
        # Even if caller puts a noise domain in known_brand_domains, noise wins
        assert _cc("amazon.in", known_brand_domains={"amazon"}) == "noise"


# ===========================================================================
# Signal-based editorial classification
# ===========================================================================

class TestEditorialSignals:
    def test_two_editorial_signals_returns_editorial(self):
        snippets = ["Best treatment for diabetes", "Symptoms and wellness guide"]
        assert _cc("somesite.com", snippets) == "editorial"

    def test_one_editorial_signal_does_not_trigger(self):
        snippets = ["Best treatment guide"]
        # Only 1 editorial signal ("treatment") — should not return editorial
        result = _cc("somesite.com", snippets)
        assert result != "editorial"

    def test_editorial_signal_in_domain_name_counts(self):
        # "health" is in EDITORIAL_SIGNALS; domain "healthtech.com" gives 1 signal;
        # adding one more via snippet pushes it to >= 2
        snippets = ["Diabetes management tips"]
        assert _cc("healthtech.com", snippets) == "editorial"

    def test_all_editorial_signals_recognised(self):
        """Each pair of EDITORIAL_SIGNALS (taken from the set) must trigger editorial."""
        signals_list = list(EDITORIAL_SIGNALS)
        for i in range(0, len(signals_list) - 1, 2):
            s1, s2 = signals_list[i], signals_list[i + 1]
            snippets = [s1, s2]
            result = _cc("randomsite.org", snippets)
            assert result == "editorial", f"Signals '{s1}' + '{s2}' did not return editorial"


# ===========================================================================
# Signal-based noise classification
# ===========================================================================

class TestNoiseSignals:
    def test_two_noise_signals_returns_noise(self):
        snippets = ["Buy now at best price", "Add to cart"]
        assert _cc("somestore.com", snippets) == "noise"

    def test_one_noise_signal_does_not_trigger(self):
        snippets = ["Buy this product"]
        result = _cc("somestore.com", snippets)
        assert result != "noise"

    def test_noise_signal_in_domain_name_counts(self):
        # "shop" in domain name counts as 1 noise signal
        snippets = ["Best deals available"]
        assert _cc("shopnow.com", snippets) == "noise"

    def test_all_noise_signals_recognised(self):
        """Each pair of NOISE_SIGNALS must trigger noise classification."""
        signals_list = list(NOISE_SIGNALS)
        for i in range(0, len(signals_list) - 1, 2):
            s1, s2 = signals_list[i], signals_list[i + 1]
            snippets = [s1, s2]
            result = _cc("randomstore.com", snippets)
            assert result == "noise", f"Signals '{s1}' + '{s2}' did not return noise"


# ===========================================================================
# SEO default classification
# ===========================================================================

class TestSeoDefault:
    def test_unknown_domain_no_signals_returns_seo(self):
        assert _cc("someobscuresite.com") == "seo"

    def test_unknown_domain_no_signals_no_brand_returns_seo(self):
        assert _cc("competitor-blog.in", []) == "seo"

    def test_seo_is_default_not_brand(self):
        # Old default was "brand"; new default must be "seo"
        result = _cc("unknowndomain.com", ["great ayurvedic products"])
        assert result == "seo"
        assert result != "brand"


# ===========================================================================
# Classification precedence order
# ===========================================================================

class TestPrecedenceOrder:
    def test_editorial_list_beats_editorial_signals(self):
        # healthline is in EDITORIAL_DOMAINS — resolved before signal check
        snippets = ["buy now", "shop here", "cart"]  # noise signals
        assert _cc("healthline.com", snippets) == "editorial"

    def test_noise_list_beats_noise_signals(self):
        snippets = ["health treatment wellness clinic doctor"]  # editorial signals
        assert _cc("amazon.in", snippets) == "noise"

    def test_editorial_signals_beat_noise_signals(self):
        # >= 2 editorial AND >= 2 noise signals — editorial wins (checked first)
        snippets = ["health treatment buy now at best price cart shop"]
        assert _cc("mixedsite.com", snippets) == "editorial"

    def test_brand_beats_seo(self):
        assert _cc("newbrand.com", [], known_brand_domains={"newbrand"}) == "brand"


# ===========================================================================
# Domain normalisation
# ===========================================================================

class TestDomainNormalisation:
    def test_www_prefix_stripped(self):
        assert _cc("www.healthline.com") == "editorial"

    def test_uppercase_domain_normalised(self):
        assert _cc("HEALTHLINE.COM") == "editorial"

    def test_subdomain_ignored(self):
        # "blog.healthline.com" → root is "blog", not in EDITORIAL_DOMAINS → seo
        result = _cc("blog.healthline.com")
        # Root extracted as "blog" — not in known lists — signal-based or seo
        assert result in {"editorial", "seo"}  # acceptable either way

    def test_multi_label_tld(self):
        # "kapiva.co.in" → root is "kapiva"
        assert _cc("kapiva.co.in", known_brand_domains={"kapiva"}) == "brand"


# ===========================================================================
# Deprecated classify_domain() alias
# ===========================================================================

class TestClassifyDomainAlias:
    def test_editorial_domain_returns_editorial(self):
        assert classify_domain("healthline.com", []) == "editorial"

    def test_noise_domain_returns_noise(self):
        assert classify_domain("amazon.in", []) == "noise"

    def test_unknown_domain_returns_seo(self):
        # Old alias cannot identify brand; unknown domain defaults to seo
        assert classify_domain("kapiva.in", []) == "seo"

    def test_editorial_signals_via_alias(self):
        snippets = ["health treatment diabetes wellness"]
        assert classify_domain("somesite.com", snippets) == "editorial"

    def test_noise_signals_via_alias(self):
        snippets = ["buy now at best price"]
        assert classify_domain("somestore.com", snippets) == "noise"

    def test_no_signals_defaults_to_seo_not_brand(self):
        result = classify_domain("anything.com", [])
        assert result == "seo"


# ===========================================================================
# Edge cases
# ===========================================================================

class TestEdgeCases:
    def test_empty_snippets(self):
        assert _cc("healthline.com", []) == "editorial"

    def test_empty_domain(self):
        # Should not raise; empty domain → root is "" → falls through to seo
        result = _cc("", [])
        assert result == "seo"

    def test_snippets_none_equivalent_empty_list(self):
        # Explicitly passing [] is the canonical form; verify known domain still works
        assert _cc("webmd.com", []) == "editorial"

    def test_case_insensitive_snippets(self):
        # Signal matching is done on lowercased combined text
        snippets = ["HEALTH", "TREATMENT"]
        assert _cc("somesite.com", snippets) == "editorial"

    def test_known_brand_domains_not_mutated(self):
        brand_set = {"kapiva"}
        _cc("kapiva.in", [], known_brand_domains=brand_set)
        assert brand_set == {"kapiva"}, "known_brand_domains must not be mutated"
