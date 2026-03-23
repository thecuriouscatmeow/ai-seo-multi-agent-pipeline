"""
Tests for utils/competitor_registry.py

All tests are pure — no real disk I/O (tmp_path used for persistence tests).
Tests cover:
  - load_from_config()   brand + product + cross-listed competitor merging
  - merge_discoveries()  new + update + noise skip
  - get_competitors()    unfiltered, by type, by slug
  - get_crawl_targets()  brand/product (target_urls) vs editorial/seo (examples)
  - save() / load()      round-trip persistence
  - known_brand_domains  property
  - Internal helpers     _normalize_domain, _root_label
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from utils.competitor_registry import CompetitorRegistry, _normalize_domain, _root_label


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SAMPLE_CONFIG = {
    "brand_competitors": [
        {
            "name": "Wellbeing Nutrition",
            "base_url": "https://wellbeingnutrition.com",
            "target_urls": ["https://wellbeingnutrition.com/"],
        },
        {
            "name": "Kapiva",
            "base_url": "https://kapiva.in",
            "target_urls": ["https://kapiva.in/"],
        },
    ],
    "product_competitors": [
        {
            "product_slug": "diabevita",
            "competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": [
                        "https://kapiva.in/blood-sugar-chronic-care/dia-free-capsules/",
                        "https://kapiva.in/kapiva-dia-free-juice-1-l/",
                    ],
                },
                {
                    "name": "Organic India",
                    "base_url": "https://organicindia.com",
                    "target_urls": [
                        "https://organicindia.com/products/sugar-balance-capsules"
                    ],
                },
            ],
        },
    ],
}

SAMPLE_DISCOVERIES = [
    {
        "domain": "healthshots.com",
        "threat_score": 3.5,
        "overlapping_keywords": ["diabetic powder", "blood sugar"],
        "domain_type": "editorial",
        "examples": [
            {"url": "https://healthshots.com/healthy-eating/diabetes-diet/", "snippet": "diabetes diet"}
        ],
    },
    {
        "domain": "ayurvedaforall.com",
        "threat_score": 1.8,
        "overlapping_keywords": ["ayurvedic diabetes"],
        "domain_type": "seo",
        "examples": [
            {"url": "https://ayurvedaforall.com/blood-sugar-herbs/", "snippet": "herbs for blood sugar"}
        ],
    },
    {
        "domain": "amazon.in",
        "threat_score": 5.0,
        "overlapping_keywords": ["buy diabevita"],
        "domain_type": "noise",
        "examples": [],
    },
]


def _make_registry(config=None) -> CompetitorRegistry:
    reg = CompetitorRegistry(memory_dir=".seo-memory")
    if config is not None:
        reg.load_from_config(config)
    return reg


# ===========================================================================
# Internal helper tests
# ===========================================================================

class TestNormalizeDomain:
    def test_full_url(self):
        assert _normalize_domain("https://www.kapiva.in/some/path") == "kapiva.in"

    def test_bare_domain_with_www(self):
        assert _normalize_domain("www.kapiva.in") == "kapiva.in"

    def test_bare_domain_no_www(self):
        assert _normalize_domain("kapiva.in") == "kapiva.in"

    def test_uppercase_lowercased(self):
        assert _normalize_domain("https://KAPIVA.IN/") == "kapiva.in"

    def test_empty_string(self):
        assert _normalize_domain("") == ""

    def test_url_no_path(self):
        assert _normalize_domain("https://wellbeingnutrition.com") == "wellbeingnutrition.com"


class TestRootLabel:
    def test_simple(self):
        assert _root_label("kapiva.in") == "kapiva"

    def test_multi_label_tld(self):
        assert _root_label("kapiva.co.in") == "kapiva"

    def test_empty(self):
        assert _root_label("") == ""


# ===========================================================================
# load_from_config()
# ===========================================================================

class TestLoadFromConfig:
    def test_brand_competitors_loaded(self):
        reg = _make_registry(SAMPLE_CONFIG)
        brands = reg.get_competitors(competitor_type="brand")
        domains = {c["domain"] for c in brands}
        assert "wellbeingnutrition.com" in domains
        assert "kapiva.in" in domains

    def test_brand_competitor_has_type(self):
        reg = _make_registry(SAMPLE_CONFIG)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "wellbeingnutrition.com")
        assert "brand" in comp["competitor_types"]

    def test_product_competitor_loaded(self):
        reg = _make_registry(SAMPLE_CONFIG)
        product_comps = reg.get_competitors(competitor_type="product")
        domains = {c["domain"] for c in product_comps}
        assert "organicindia.com" in domains

    def test_product_competitor_has_slug(self):
        reg = _make_registry(SAMPLE_CONFIG)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "organicindia.com")
        assert "diabevita" in comp["product_slugs"]

    def test_cross_listed_competitor_has_both_types(self):
        """Kapiva is in brand_competitors AND product_competitors → both types."""
        reg = _make_registry(SAMPLE_CONFIG)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        assert "brand" in comp["competitor_types"]
        assert "product" in comp["competitor_types"]

    def test_cross_listed_competitor_product_slug_present(self):
        reg = _make_registry(SAMPLE_CONFIG)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        assert "diabevita" in comp["product_slugs"]

    def test_cross_listed_competitor_urls_unioned(self):
        """Brand URL + product URLs should all appear (no duplicates)."""
        reg = _make_registry(SAMPLE_CONFIG)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        urls = comp["target_urls"]
        # Brand homepage
        assert "https://kapiva.in/" in urls
        # Product-specific URLs
        assert "https://kapiva.in/blood-sugar-chronic-care/dia-free-capsules/" in urls
        assert "https://kapiva.in/kapiva-dia-free-juice-1-l/" in urls

    def test_no_duplicate_urls(self):
        """If same URL appears twice in config, it should be stored once."""
        config = {
            "brand_competitors": [
                {"name": "X", "base_url": "https://x.com", "target_urls": ["https://x.com/"]}
            ],
            "product_competitors": [
                {
                    "product_slug": "foo",
                    "competitors": [
                        {"name": "X", "base_url": "https://x.com", "target_urls": ["https://x.com/"]}
                    ],
                }
            ],
        }
        reg = _make_registry(config)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "x.com")
        assert comp["target_urls"].count("https://x.com/") == 1

    def test_source_is_config(self):
        reg = _make_registry(SAMPLE_CONFIG)
        for comp in reg.get_competitors():
            assert comp["source"] in ("config", "both", "discovered")
        config_comps = [c for c in reg.get_competitors() if c["source"] == "config"]
        assert len(config_comps) > 0

    def test_returns_self_for_chaining(self):
        reg = CompetitorRegistry()
        result = reg.load_from_config(SAMPLE_CONFIG)
        assert result is reg

    def test_empty_config(self):
        reg = _make_registry({})
        assert len(reg) == 0

    def test_missing_base_url_skipped(self):
        config = {
            "brand_competitors": [
                {"name": "No URL", "base_url": "", "target_urls": []}
            ]
        }
        reg = _make_registry(config)
        assert len(reg) == 0


# ===========================================================================
# merge_discoveries()
# ===========================================================================

class TestMergeDiscoveries:
    def test_new_competitor_added(self):
        reg = _make_registry(SAMPLE_CONFIG)
        before = len(reg)
        added = reg.merge_discoveries(SAMPLE_DISCOVERIES)
        # 2 non-noise discoveries (healthshots, ayurvedaforall); noise (amazon) skipped
        assert added == 2
        assert len(reg) == before + 2

    def test_noise_skipped(self):
        reg = _make_registry(SAMPLE_CONFIG)
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        domains = {c["domain"] for c in reg.get_competitors()}
        assert "amazon.in" not in domains

    def test_discovered_competitor_type_assigned(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "healthshots.com")
        assert "editorial" in comp["competitor_types"]

    def test_seo_type_assigned(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "ayurvedaforall.com")
        assert "seo" in comp["competitor_types"]

    def test_threat_score_stored(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "healthshots.com")
        assert comp["threat_score"] == 3.5

    def test_overlapping_keywords_stored(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "healthshots.com")
        assert "diabetic powder" in comp["overlapping_keywords"]

    def test_existing_competitor_threat_score_updated(self):
        """If a config competitor is also discovered, its threat_score is updated."""
        config = {
            "brand_competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": ["https://kapiva.in/"],
                }
            ]
        }
        disc = [
            {
                "domain": "kapiva.in",
                "threat_score": 4.2,
                "overlapping_keywords": ["diabetic remedy"],
                "domain_type": "brand",
                "examples": [],
            }
        ]
        reg = _make_registry(config)
        added = reg.merge_discoveries(disc)
        assert added == 0  # not new
        comp = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        assert comp["threat_score"] == 4.2

    def test_existing_competitor_type_not_changed(self):
        """Config-assigned type must survive discovery merge."""
        config = {
            "brand_competitors": [
                {
                    "name": "Kapiva",
                    "base_url": "https://kapiva.in",
                    "target_urls": ["https://kapiva.in/"],
                }
            ]
        }
        disc = [
            {
                "domain": "kapiva.in",
                "threat_score": 4.2,
                "overlapping_keywords": [],
                "domain_type": "seo",  # discovery says seo, but config says brand
                "examples": [],
            }
        ]
        reg = _make_registry(config)
        reg.merge_discoveries(disc)
        comp = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        assert "brand" in comp["competitor_types"]

    def test_existing_keywords_unioned(self):
        config = {
            "brand_competitors": [
                {"name": "Kapiva", "base_url": "https://kapiva.in", "target_urls": []}
            ]
        }
        disc = [
            {
                "domain": "kapiva.in",
                "threat_score": 2.0,
                "overlapping_keywords": ["new keyword"],
                "domain_type": "brand",
                "examples": [],
            }
        ]
        reg = _make_registry(config)
        # Manually add an existing keyword
        reg._competitors["kapiva.in"]["overlapping_keywords"] = ["existing keyword"]
        reg.merge_discoveries(disc)
        comp = reg._competitors["kapiva.in"]
        kws = set(comp["overlapping_keywords"])
        assert "existing keyword" in kws
        assert "new keyword" in kws

    def test_source_updated_to_both(self):
        config = {
            "brand_competitors": [
                {"name": "Kapiva", "base_url": "https://kapiva.in", "target_urls": []}
            ]
        }
        disc = [
            {
                "domain": "kapiva.in",
                "threat_score": 2.0,
                "overlapping_keywords": [],
                "domain_type": "brand",
                "examples": [],
            }
        ]
        reg = _make_registry(config)
        reg.merge_discoveries(disc)
        comp = reg._competitors["kapiva.in"]
        assert comp["source"] == "both"

    def test_returns_new_count(self):
        reg = _make_registry({})
        count = reg.merge_discoveries(SAMPLE_DISCOVERIES)
        assert count == 2  # healthshots + ayurvedaforall (amazon is noise)

    def test_empty_discoveries(self):
        reg = _make_registry(SAMPLE_CONFIG)
        before = len(reg)
        added = reg.merge_discoveries([])
        assert added == 0
        assert len(reg) == before

    def test_missing_domain_entry_skipped(self):
        reg = _make_registry({})
        disc = [{"threat_score": 1.0, "domain_type": "seo", "overlapping_keywords": []}]
        added = reg.merge_discoveries(disc)
        assert added == 0


# ===========================================================================
# get_competitors()
# ===========================================================================

class TestGetCompetitors:
    def test_all_competitors_returned_when_no_filter(self):
        reg = _make_registry(SAMPLE_CONFIG)
        all_comps = reg.get_competitors()
        # 3 unique domains: wellbeingnutrition, kapiva, organicindia
        assert len(all_comps) == 3

    def test_filter_by_brand_type(self):
        reg = _make_registry(SAMPLE_CONFIG)
        brands = reg.get_competitors(competitor_type="brand")
        for c in brands:
            assert "brand" in c["competitor_types"]

    def test_filter_by_product_type(self):
        reg = _make_registry(SAMPLE_CONFIG)
        products = reg.get_competitors(competitor_type="product")
        for c in products:
            assert "product" in c["competitor_types"]

    def test_filter_by_product_slug(self):
        reg = _make_registry(SAMPLE_CONFIG)
        diabevita = reg.get_competitors(product_slug="diabevita")
        for c in diabevita:
            assert "diabevita" in c["product_slugs"]

    def test_filter_by_slug_excludes_brand_only(self):
        """Wellbeing Nutrition is brand-only (not in product_competitors) → excluded."""
        reg = _make_registry(SAMPLE_CONFIG)
        diabevita = reg.get_competitors(product_slug="diabevita")
        domains = {c["domain"] for c in diabevita}
        assert "wellbeingnutrition.com" not in domains

    def test_combined_type_and_slug_filter(self):
        reg = _make_registry(SAMPLE_CONFIG)
        result = reg.get_competitors(competitor_type="product", product_slug="diabevita")
        for c in result:
            assert "product" in c["competitor_types"]
            assert "diabevita" in c["product_slugs"]

    def test_unknown_type_returns_empty(self):
        reg = _make_registry(SAMPLE_CONFIG)
        assert reg.get_competitors(competitor_type="nonexistent") == []

    def test_returns_copies_not_references(self):
        reg = _make_registry(SAMPLE_CONFIG)
        comps = reg.get_competitors()
        comps[0]["name"] = "MUTATED"
        # Original should be unchanged
        original = list(reg._competitors.values())[0]
        assert original["name"] != "MUTATED"

    def test_editorial_type_filter_after_discovery(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        editorial = reg.get_competitors(competitor_type="editorial")
        domains = {c["domain"] for c in editorial}
        assert "healthshots.com" in domains
        assert "ayurvedaforall.com" not in domains


# ===========================================================================
# get_crawl_targets()
# ===========================================================================

class TestGetCrawlTargets:
    def test_brand_competitor_target_urls_used(self):
        reg = _make_registry(SAMPLE_CONFIG)
        targets = reg.get_crawl_targets(competitor_type="brand")
        kapiva = next(t for t in targets if t["domain"] == "kapiva.in")
        assert "https://kapiva.in/" in kapiva["urls"]

    def test_editorial_competitor_uses_example_urls(self):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        targets = reg.get_crawl_targets(competitor_type="editorial")
        hs = next(t for t in targets if t["domain"] == "healthshots.com")
        assert "https://healthshots.com/healthy-eating/diabetes-diet/" in hs["urls"]

    def test_target_has_required_keys(self):
        reg = _make_registry(SAMPLE_CONFIG)
        for target in reg.get_crawl_targets():
            assert "name" in target
            assert "domain" in target
            assert "competitor_types" in target
            assert "product_slugs" in target
            assert "urls" in target

    def test_filter_by_type_applied(self):
        reg = _make_registry(SAMPLE_CONFIG)
        brand_targets = reg.get_crawl_targets(competitor_type="brand")
        for t in brand_targets:
            assert "brand" in t["competitor_types"]

    def test_no_type_filter_returns_all(self):
        reg = _make_registry(SAMPLE_CONFIG)
        all_targets = reg.get_crawl_targets()
        assert len(all_targets) == len(reg)

    def test_competitor_without_urls_has_empty_list(self):
        config = {
            "brand_competitors": [
                {"name": "Empty Co", "base_url": "https://emptyco.com", "target_urls": []}
            ]
        }
        reg = _make_registry(config)
        targets = reg.get_crawl_targets()
        assert targets[0]["urls"] == []


# ===========================================================================
# save() / load()  — persistence round-trip
# ===========================================================================

class TestPersistence:
    def test_save_creates_file(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        out = reg.save(tmp_path / "registry.json")
        assert out.exists()

    def test_save_default_path(self, tmp_path):
        reg = CompetitorRegistry(memory_dir=tmp_path)
        reg.load_from_config(SAMPLE_CONFIG)
        out = reg.save()
        assert out == tmp_path / CompetitorRegistry.REGISTRY_FILENAME
        assert out.exists()

    def test_save_creates_parent_dirs(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        deep_path = tmp_path / "nested" / "deep" / "registry.json"
        reg.save(deep_path)
        assert deep_path.exists()

    def test_round_trip_competitor_count(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        path = reg.save(tmp_path / "registry.json")
        loaded = CompetitorRegistry.load(path)
        assert len(loaded) == len(reg)

    def test_round_trip_competitor_types(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        path = reg.save(tmp_path / "registry.json")
        loaded = CompetitorRegistry.load(path)
        orig = next(c for c in reg.get_competitors() if c["domain"] == "kapiva.in")
        restored = next(c for c in loaded.get_competitors() if c["domain"] == "kapiva.in")
        assert set(orig["competitor_types"]) == set(restored["competitor_types"])

    def test_round_trip_product_slugs(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        path = reg.save(tmp_path / "registry.json")
        loaded = CompetitorRegistry.load(path)
        restored = next(c for c in loaded.get_competitors() if c["domain"] == "kapiva.in")
        assert "diabevita" in restored["product_slugs"]

    def test_round_trip_threat_score(self, tmp_path):
        reg = _make_registry({})
        reg.merge_discoveries(SAMPLE_DISCOVERIES)
        path = reg.save(tmp_path / "registry.json")
        loaded = CompetitorRegistry.load(path)
        comp = next(c for c in loaded.get_competitors() if c["domain"] == "healthshots.com")
        assert comp["threat_score"] == 3.5

    def test_json_is_valid(self, tmp_path):
        reg = _make_registry(SAMPLE_CONFIG)
        path = reg.save(tmp_path / "registry.json")
        with open(path) as f:
            data = json.load(f)
        assert "competitors" in data
        assert isinstance(data["competitors"], list)


# ===========================================================================
# known_brand_domains property
# ===========================================================================

class TestKnownBrandDomains:
    def test_returns_root_labels_for_brands(self):
        reg = _make_registry(SAMPLE_CONFIG)
        roots = reg.known_brand_domains
        assert "kapiva" in roots
        assert "wellbeingnutrition" in roots

    def test_product_only_competitor_excluded(self):
        reg = _make_registry(SAMPLE_CONFIG)
        roots = reg.known_brand_domains
        # Organic India is product-only
        assert "organicindia" not in roots

    def test_returns_set(self):
        reg = _make_registry(SAMPLE_CONFIG)
        assert isinstance(reg.known_brand_domains, set)

    def test_empty_registry_returns_empty_set(self):
        reg = CompetitorRegistry()
        assert reg.known_brand_domains == set()

    def test_compatible_with_classify_competitor(self):
        """Verify output format works with domain_classifier.classify_competitor()."""
        from utils.domain_classifier import classify_competitor
        reg = _make_registry(SAMPLE_CONFIG)
        result = classify_competitor("kapiva.in", [], known_brand_domains=reg.known_brand_domains)
        assert result == "brand"


# ===========================================================================
# __len__ and __repr__
# ===========================================================================

class TestDunderMethods:
    def test_len_empty(self):
        assert len(CompetitorRegistry()) == 0

    def test_len_after_load(self):
        reg = _make_registry(SAMPLE_CONFIG)
        assert len(reg) == 3

    def test_repr_contains_count(self):
        reg = _make_registry(SAMPLE_CONFIG)
        assert "3" in repr(reg)


# ===========================================================================
# Edge cases / robustness
# ===========================================================================

class TestEdgeCases:
    def test_www_prefix_in_config_normalized(self):
        config = {
            "brand_competitors": [
                {
                    "name": "Oziva",
                    "base_url": "https://www.oziva.in",
                    "target_urls": ["https://www.oziva.in/"],
                }
            ]
        }
        reg = _make_registry(config)
        domains = {c["domain"] for c in reg.get_competitors()}
        assert "oziva.in" in domains
        assert "www.oziva.in" not in domains

    def test_multiple_products_same_competitor(self):
        config = {
            "product_competitors": [
                {
                    "product_slug": "diabevita",
                    "competitors": [
                        {"name": "Brand A", "base_url": "https://branda.com", "target_urls": []}
                    ],
                },
                {
                    "product_slug": "ecovita",
                    "competitors": [
                        {"name": "Brand A", "base_url": "https://branda.com", "target_urls": []}
                    ],
                },
            ]
        }
        reg = _make_registry(config)
        assert len(reg) == 1
        comp = next(c for c in reg.get_competitors() if c["domain"] == "branda.com")
        assert set(comp["product_slugs"]) == {"diabevita", "ecovita"}

    def test_discovery_with_www_domain(self):
        reg = _make_registry({})
        disc = [
            {
                "domain": "www.newsite.com",
                "threat_score": 2.0,
                "overlapping_keywords": [],
                "domain_type": "seo",
                "examples": [],
            }
        ]
        reg.merge_discoveries(disc)
        domains = {c["domain"] for c in reg.get_competitors()}
        assert "newsite.com" in domains
        assert "www.newsite.com" not in domains
