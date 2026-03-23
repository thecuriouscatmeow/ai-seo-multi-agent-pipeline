"""
Test utils/domain_classifier.py
================================
Covers classify_competitor() and the backward-compat classify_domain() wrapper.

Run:
    python -m pytest agents/tests/test_domain_classifier.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from utils.domain_classifier import classify_competitor, classify_domain


# ── classify_competitor() ────────────────────────────────────────────────────

class TestKnownEditorialDomains:
    def test_healthline_is_editorial(self):
        assert classify_competitor("healthline.com", []) == "editorial"

    def test_webmd_is_editorial(self):
        assert classify_competitor("webmd.com", []) == "editorial"

    def test_mayoclinic_is_editorial(self):
        assert classify_competitor("mayoclinic.org", []) == "editorial"

    def test_medicalnewstoday_is_editorial(self):
        assert classify_competitor("medicalnewstoday.com", []) == "editorial"

    def test_verywellhealth_is_editorial(self):
        assert classify_competitor("verywellhealth.com", []) == "editorial"

    def test_www_prefix_stripped_before_check(self):
        assert classify_competitor("www.healthline.com", []) == "editorial"

    def test_www_prefix_stripped_for_webmd(self):
        assert classify_competitor("www.webmd.com", []) == "editorial"


class TestKnownNoiseDomains:
    def test_amazon_is_noise(self):
        assert classify_competitor("amazon.com", []) == "noise"

    def test_flipkart_is_noise(self):
        assert classify_competitor("flipkart.com", []) == "noise"

    def test_1mg_is_noise(self):
        assert classify_competitor("1mg.com", []) == "noise"

    def test_nykaa_is_noise(self):
        assert classify_competitor("nykaa.com", []) == "noise"

    def test_www_amazon_is_noise(self):
        assert classify_competitor("www.amazon.com", []) == "noise"


class TestKnownBrandDomains:
    def test_known_brand_classified_as_brand(self):
        result = classify_competitor("kapiva.in", [], known_brand_domains={"kapiva"})
        assert result == "brand"

    def test_known_brand_with_www_prefix(self):
        result = classify_competitor("www.kapiva.in", [], known_brand_domains={"kapiva"})
        assert result == "brand"

    def test_no_brand_domains_param_does_not_return_brand(self):
        # Without known_brand_domains, kapiva.in cannot be classified as brand
        result = classify_competitor("kapiva.in", [])
        assert result != "brand"

    def test_empty_brand_domains_does_not_return_brand(self):
        result = classify_competitor("kapiva.in", [], known_brand_domains=set())
        assert result != "brand"


class TestEditorialSignalFallback:
    def test_two_health_signals_in_snippets_returns_editorial(self):
        snippets = ["diabetes management tips", "nutrition for wellness"]
        result = classify_competitor("unknownblog.com", snippets)
        assert result == "editorial"

    def test_two_signals_in_domain_plus_snippet(self):
        # domain contains "health", snippet contains "nutrition" → 2 signals
        snippets = ["best nutrition advice"]
        result = classify_competitor("healthblog.com", snippets)
        assert result == "editorial"

    def test_one_signal_not_enough_for_editorial(self):
        snippets = ["health tips and more"]
        result = classify_competitor("randomsite.com", snippets)
        # Only 1 signal from snippet — should not be editorial
        assert result != "editorial"

    def test_editorial_beats_noise_when_both_signals_present(self):
        # ≥2 editorial signals come first in the check order
        snippets = ["health clinic diabetes treatment buy now cart price deal"]
        result = classify_competitor("healthclinic.com", snippets)
        assert result == "editorial"


class TestNoiseSIgnalFallback:
    def test_two_noise_signals_in_snippets_returns_noise(self):
        snippets = ["buy now at best price", "add to cart today"]
        result = classify_competitor("somestore.com", snippets)
        assert result == "noise"

    def test_one_noise_signal_not_enough(self):
        snippets = ["buy online"]
        result = classify_competitor("somesite.com", snippets)
        assert result != "noise"


class TestDefaultSEO:
    def test_unknown_domain_no_signals_returns_seo(self):
        assert classify_competitor("newbrand.in", []) == "seo"

    def test_unknown_domain_with_one_weak_signal_returns_seo(self):
        assert classify_competitor("fitnessbrand.com", ["great products"]) == "seo"


class TestPriorityOrdering:
    """Known domain lists take precedence over known_brand_domains and signals."""

    def test_editorial_domain_wins_over_brand_param(self):
        # Even if healthline were passed as a known brand, it should still be editorial
        result = classify_competitor("healthline.com", [], known_brand_domains={"healthline"})
        assert result == "editorial"

    def test_noise_domain_wins_over_brand_param(self):
        result = classify_competitor("amazon.com", [], known_brand_domains={"amazon"})
        assert result == "noise"

    def test_brand_wins_before_signal_counting(self):
        # domain is in known_brand_domains; even with editorial signals it's brand
        snippets = ["diabetes health clinic wellness nutrition"]
        result = classify_competitor("somesite.in", snippets, known_brand_domains={"somesite"})
        assert result == "brand"


# ── classify_domain() backward-compat wrapper ────────────────────────────────

class TestClassifyDomainWrapper:
    def test_editorial_domain_maps_to_editorial(self):
        assert classify_domain("healthline.com", []) == "editorial"

    def test_noise_domain_maps_to_noise(self):
        assert classify_domain("amazon.com", []) == "noise"

    def test_unknown_domain_maps_to_seo(self):
        assert classify_domain("unknownsite.com", []) == "seo"

    def test_wrapper_accepts_two_args(self):
        # Ensure backward-compat signature doesn't break
        result = classify_domain("somesite.com", ["test snippet"])
        assert isinstance(result, str)
