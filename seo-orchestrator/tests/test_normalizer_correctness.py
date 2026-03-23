"""
test_normalizer_correctness.py — QA-2: Normalizer + Schema Validation

Tasks covered:
  2.1  Schema compliance — all benchmark pages pass CanonicalPage.model_validate()
  2.2  infer_page_type() accuracy — Ecowell + competitor URL patterns
  2.3  FAQ extraction — schema path + heuristic h4 path
  2.4  Product data extraction — variants, price, brand, missing fields
  2.5  Media deduplication — ?width= CDN variants
  2.6  SEO issue detection — all documented issue types + new BTS-SF checks
  2.7  Navigation noise filtering — _clean_bullets()
  2.8  Determinism — same input → identical output
  2.9  Validator — run_validator() accept / reject
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

# ── Path setup ────────────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from structuring.normalizer import (
    _clean_bullets,
    _deduplicate_media,
    _detect_seo_issues,
    _extract_faqs,
    _extract_product_data,
    normalize_page,
)
from structuring.schema import CanonicalPage, infer_page_type
from structuring.validator import run_validator

MEMORY_DIR = REPO_ROOT / ".seo-memory"
AUDIT_STATE_FILE = MEMORY_DIR / "audit_state.json"
COMPETITOR_FILE = MEMORY_DIR / "competitor_cache.json"


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _load_all_raw_pages() -> list[dict]:
    pages = []
    for path in [AUDIT_STATE_FILE, COMPETITOR_FILE]:
        if path.exists():
            with open(path) as f:
                pages.extend(json.load(f).get("pages", []))
    return pages


def _minimal_raw(overrides: dict | None = None) -> dict:
    """Return a minimal valid raw page dict for unit tests."""
    base = {
        "url": "https://www.ecowellonline.com/products/test",
        "source": "site",
        "crawled_at": "2026-03-14T12:00:00+00:00",
        "title": "Test Product – Ecowell",
        "meta_description": "A test product with a decent meta description that is long enough.",
        "canonical_url": "https://www.ecowellonline.com/products/test",
        "robots": "index, follow",
        "headings": {"h1": ["Test Product"], "h2": ["Benefits"], "h3": [], "h4": [], "h5": [], "h6": []},
        "paragraphs": [],
        "bullet_points": [],
        "schema_markup": [{"@type": "Product", "name": "Test", "offers": [], "brand": {"name": "Ecowell"}}],
        "og_tags": {"og:image": "https://cdn.example.com/img.jpg"},
        "internal_links": [],
        "external_links": [],
        "media": [],
        "word_count": 350,
        "flesch_reading_ease": 55.0,
    }
    if overrides:
        base.update(overrides)
    return base


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.1 — Schema Compliance
# ═══════════════════════════════════════════════════════════════════════════════

class TestSchemaCompliance:

    @pytest.fixture(scope="class")
    def all_raw_pages(self):
        pages = _load_all_raw_pages()
        assert pages, "No raw pages found — check audit_state.json and competitor_cache.json"
        return pages

    def test_all_pages_pass_model_validate(self, all_raw_pages):
        errors = []
        for raw in all_raw_pages:
            try:
                page = normalize_page(raw)
                CanonicalPage.model_validate(page.model_dump())
            except Exception as exc:
                errors.append(f"{raw.get('url')}: {exc}")
        assert not errors, "\n".join(errors)

    def test_required_fields_populated(self, all_raw_pages):
        for raw in all_raw_pages:
            page = normalize_page(raw)
            assert page.url, f"url empty for {raw.get('url')}"
            assert page.page_type, f"page_type empty for {raw.get('url')}"
            assert page.crawled_at, f"crawled_at empty for {raw.get('url')}"

    def test_product_data_only_on_product_pages(self, all_raw_pages):
        for raw in all_raw_pages:
            page = normalize_page(raw)
            if page.page_type != "product":
                assert page.product_data is None, (
                    f"product_data should be None on {page.page_type} page: {page.url}"
                )

    def test_source_field_set(self, all_raw_pages):
        for raw in all_raw_pages:
            page = normalize_page(raw)
            assert page.source in ("site", "competitor"), f"unexpected source '{page.source}'"

    def test_competitor_pages_have_domain(self, all_raw_pages):
        competitor_pages = [normalize_page(r) for r in all_raw_pages if r.get("source") == "competitor"]
        for page in competitor_pages:
            assert page.competitor_domain, f"competitor_domain missing for {page.url}"

    def test_word_count_transferred(self, all_raw_pages):
        """word_count must be passed through for thin-content detection."""
        pages_with_wc = [r for r in all_raw_pages if r.get("word_count")]
        assert pages_with_wc, "No pages with word_count in raw data"
        for raw in pages_with_wc:
            page = normalize_page(raw)
            assert page.word_count == raw["word_count"]


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.2 — infer_page_type() Accuracy
# ═══════════════════════════════════════════════════════════════════════════════

class TestInferPageType:

    # ── Ecowell URL patterns ───────────────────────────────────────────────────

    def test_homepage(self):
        assert infer_page_type("https://www.ecowellonline.com/") == "homepage"

    def test_homepage_no_slash(self):
        assert infer_page_type("https://www.ecowellonline.com") == "homepage"

    def test_product_page(self):
        assert infer_page_type("https://www.ecowellonline.com/products/anti-diabetic-powder") == "product"

    def test_blog_page(self):
        assert infer_page_type("https://www.ecowellonline.com/blogs/learn/some-post") == "blog"

    def test_collection_page(self):
        assert infer_page_type("https://www.ecowellonline.com/collections/all") == "collection"

    def test_static_page(self):
        assert infer_page_type("https://www.ecowellonline.com/pages/about") == "page"

    def test_policies_page(self):
        assert infer_page_type("https://www.ecowellonline.com/policies/refund") == "policies"

    # ── Competitor Shopify stores — should now be typed by path ───────────────

    def test_competitor_product_shopify(self):
        """Shopify competitors with /products/ path should be classified as product."""
        assert infer_page_type("https://wellbeingnutrition.com/products/some-product") == "product"

    def test_competitor_homepage(self):
        assert infer_page_type("https://kapiva.in/") == "homepage"

    def test_competitor_non_shopify_path(self):
        """Non-standard paths on non-Shopify competitors → unknown (expected)."""
        assert infer_page_type("https://kapiva.in/blood-sugar/capsules") == "unknown"

    def test_competitor_blog_shopify(self):
        assert infer_page_type("https://wellbeingnutrition.com/blogs/health/some-post") == "blog"


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.3 — FAQ Extraction
# ═══════════════════════════════════════════════════════════════════════════════

class TestFaqExtraction:

    def test_faqpage_schema_extraction(self):
        raw = _minimal_raw({
            "schema_markup": [{
                "@type": "FAQPage",
                "mainEntity": [
                    {"name": "What is Diabevita?", "acceptedAnswer": {"text": "Diabevita is a sugar control powder."}},
                    {"name": "How to use?", "acceptedAnswer": {"text": "Mix one scoop in water and drink before meals."}},
                ],
            }],
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 2
        assert faqs[0].question == "What is Diabevita?"
        assert "sugar control" in faqs[0].answer

    def test_faqpage_schema_early_return(self):
        """FAQPage schema path should not also run the heuristic path."""
        raw = _minimal_raw({
            "schema_markup": [{"@type": "FAQPage", "mainEntity": [
                {"name": "Is it safe?", "acceptedAnswer": {"text": "Yes, completely safe and tested."}}
            ]}],
            "headings": {"h1": [], "h2": [], "h3": [], "h4": ["How do I use this?"], "h5": [], "h6": []},
            "paragraphs": ["A long enough paragraph that should not be picked up since schema path returns early."],
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 1  # only the schema one, not the h4 one

    def test_h4_question_mark_heuristic(self):
        raw = _minimal_raw({
            "schema_markup": [],
            "headings": {"h4": ["Does it contain sugar?"], "h1": [], "h2": [], "h3": [], "h5": [], "h6": []},
            "paragraphs": ["No, Diabevita is completely sugar-free and uses natural sweeteners approved for diabetics."],
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 1
        assert faqs[0].question == "Does it contain sugar?"

    def test_h4_question_word_heuristic(self):
        raw = _minimal_raw({
            "schema_markup": [],
            "headings": {"h4": ["How should I consume this product?"], "h1": [], "h2": [], "h3": [], "h5": [], "h6": []},
            "paragraphs": ["Take one scoop mixed in 200ml of lukewarm water, ideally 30 minutes before a meal."],
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 1

    def test_h4_without_answer_skipped(self):
        raw = _minimal_raw({
            "schema_markup": [],
            "headings": {"h4": ["Is it good?"], "h1": [], "h2": [], "h3": [], "h5": [], "h6": []},
            "paragraphs": ["Yes."],  # too short (< 60 chars)
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 0

    def test_non_question_h4_skipped(self):
        raw = _minimal_raw({
            "schema_markup": [],
            "headings": {"h4": ["Product Benefits"], "h1": [], "h2": [], "h3": [], "h5": [], "h6": []},
            "paragraphs": ["A very long paragraph that definitely meets the sixty character minimum threshold here."],
        })
        faqs = _extract_faqs(raw)
        assert len(faqs) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.4 — Product Data Extraction
# ═══════════════════════════════════════════════════════════════════════════════

class TestProductDataExtraction:

    def test_valid_product_schema(self):
        raw = _minimal_raw({
            "schema_markup": [{
                "@type": "Product",
                "name": "Diabevita",
                "brand": {"name": "Ecowell"},
                "image": ["https://cdn.example.com/diabevita.jpg"],
                "description": "Sugar control powder",
                "offers": [{"price": "499.00", "availability": "https://schema.org/InStock", "url": "https://example.com/diabevita"}],
            }],
        })
        data = _extract_product_data(raw)
        assert data is not None
        assert data.brand == "Ecowell"
        assert data.price_inr == 499.0
        assert data.availability == "InStock"
        assert data.image_url == "https://cdn.example.com/diabevita.jpg"

    def test_price_as_string_converted_to_float(self):
        raw = _minimal_raw({
            "schema_markup": [{"@type": "Product", "offers": [{"price": "1299.00"}]}],
        })
        data = _extract_product_data(raw)
        assert isinstance(data.price_inr, float)
        assert data.price_inr == 1299.0

    def test_multiple_offers_all_variants_captured(self):
        raw = _minimal_raw({
            "schema_markup": [{
                "@type": "Product",
                "offers": [
                    {"price": "499", "availability": "InStock", "url": "https://x.com/v1"},
                    {"price": "899", "availability": "InStock", "url": "https://x.com/v2"},
                ],
            }],
        })
        data = _extract_product_data(raw)
        assert len(data.variants) == 2
        assert data.price_inr == 499.0  # first offer price

    def test_missing_brand_returns_none(self):
        raw = _minimal_raw({
            "schema_markup": [{"@type": "Product", "offers": [{"price": "599"}]}],
        })
        data = _extract_product_data(raw)
        assert data.brand is None

    def test_non_product_page_returns_none(self):
        raw = _minimal_raw({"schema_markup": [{"@type": "WebPage"}]})
        assert _extract_product_data(raw) is None

    def test_no_schema_returns_none(self):
        raw = _minimal_raw({"schema_markup": []})
        assert _extract_product_data(raw) is None


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.5 — Media Deduplication
# ═══════════════════════════════════════════════════════════════════════════════

class TestMediaDeduplication:

    def test_width_param_variants_deduplicated(self):
        raw_media = [
            {"src": "https://cdn.example.com/img.jpg?width=200", "alt_text": "", "type": "image"},
            {"src": "https://cdn.example.com/img.jpg?width=400", "alt_text": "Product image", "type": "image"},
        ]
        result = _deduplicate_media(raw_media)
        assert len(result) == 1
        assert result[0].src == "https://cdn.example.com/img.jpg"

    def test_alt_text_preserved_from_best_variant(self):
        raw_media = [
            {"src": "https://cdn.example.com/img.jpg?width=200", "alt_text": "", "type": "image"},
            {"src": "https://cdn.example.com/img.jpg?width=400", "alt_text": "Best alt text", "type": "image"},
        ]
        result = _deduplicate_media(raw_media)
        assert result[0].alt_text == "Best alt text"
        assert result[0].missing_alt is False

    def test_missing_alt_flagged(self):
        raw_media = [{"src": "https://cdn.example.com/img.jpg", "alt_text": "", "type": "image"}]
        result = _deduplicate_media(raw_media)
        assert result[0].missing_alt is True

    def test_different_images_not_deduplicated(self):
        raw_media = [
            {"src": "https://cdn.example.com/a.jpg", "alt_text": "A", "type": "image"},
            {"src": "https://cdn.example.com/b.jpg", "alt_text": "B", "type": "image"},
        ]
        result = _deduplicate_media(raw_media)
        assert len(result) == 2

    def test_empty_media_returns_empty(self):
        assert _deduplicate_media([]) == []


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.6 — SEO Issue Detection (Screaming Frog parity + better)
# ═══════════════════════════════════════════════════════════════════════════════

class TestSeoIssueDetection:
    """
    QA-2 owns: correct field reading, propagation into CanonicalPage.seo_issues,
    and the new checks the crawler does NOT perform.

    NOTE: SF-parity thresholds (missing_h1, title_too_long, missing_meta_description,
    missing_alt_text, canonical_mismatch) are owned by site_crawler.py and already
    verified in QA-1A (test_crawler_accuracy.py::TestSeoIssueDetection). We only
    test propagation here, not re-derive the thresholds.

    See: docs/plans/QA_14_03_2026/phases/QA-2_normalizer.md §Cross-Reference
    """

    # ── Propagation: issues in raw dict appear in CanonicalPage ───────────────

    def test_issues_propagated_into_canonical_page(self):
        """Normalizer must forward detected issues into CanonicalPage.seo_issues."""
        raw = _minimal_raw({
            "headings": {"h1": [], "h2": [], "h3": [], "h4": [], "h5": [], "h6": []},
            "title": "",
        })
        page = normalize_page(raw)
        assert len(page.seo_issues) > 0, "Expected issues to be propagated"
        assert "missing_h1" in page.seo_issues
        assert "missing_title" in page.seo_issues

    def test_canonical_mismatch_propagated(self):
        raw = _minimal_raw({
            "url": "https://www.ecowellonline.com/products/x",
            "canonical_url": "https://www.ecowellonline.com/products/y",
        })
        page = normalize_page(raw)
        assert "canonical_mismatch" in page.seo_issues

    # ── New checks (not in site_crawler.py — QA-2 owns these) ────────────────

    def test_title_too_short(self):
        raw = _minimal_raw({"title": "Short"})  # 5 chars < 30
        assert "title_too_short" in _detect_seo_issues(raw, "product")

    def test_meta_description_too_long(self):
        raw = _minimal_raw({"meta_description": "M" * 161})
        assert "meta_description_too_long" in _detect_seo_issues(raw, "product")

    def test_meta_description_too_short(self):
        raw = _minimal_raw({"meta_description": "Too short."})  # < 70 chars
        assert "meta_description_too_short" in _detect_seo_issues(raw, "product")

    def test_meta_description_optimal_no_length_issue(self):
        raw = _minimal_raw({"meta_description": "M" * 120})  # in [70, 160]
        issues = _detect_seo_issues(raw, "product")
        assert "meta_description_too_long" not in issues
        assert "meta_description_too_short" not in issues
        assert "missing_meta_description" not in issues

    def test_thin_content_detected(self):
        raw = _minimal_raw({"word_count": 150, "url": "https://www.ecowellonline.com/products/x"})
        assert "thin_content" in _detect_seo_issues(raw, "product")

    def test_homepage_thin_content_not_flagged(self):
        """Homepage with low word count should NOT be flagged — nav pages are expected to be short."""
        raw = _minimal_raw({"word_count": 150, "url": "https://www.ecowellonline.com/"})
        assert "thin_content" not in _detect_seo_issues(raw, "homepage")

    def test_missing_og_image(self):
        raw = _minimal_raw({"og_tags": {}})
        assert "missing_og_image" in _detect_seo_issues(raw, "product")

    def test_og_image_present_no_issue(self):
        raw = _minimal_raw({"og_tags": {"og:image": "https://cdn.example.com/x.jpg"}})
        assert "missing_og_image" not in _detect_seo_issues(raw, "product")

    def test_schema_missing_on_product_page(self):
        raw = _minimal_raw({"schema_markup": [{"@type": "WebPage"}]})
        assert "schema_missing_on_product" in _detect_seo_issues(raw, "product")

    def test_schema_present_on_product_no_issue(self):
        raw = _minimal_raw({"schema_markup": [{"@type": "Product"}]})
        assert "schema_missing_on_product" not in _detect_seo_issues(raw, "product")

    def test_schema_check_only_on_product_pages(self):
        raw = _minimal_raw({"schema_markup": []})
        assert "schema_missing_on_product" not in _detect_seo_issues(raw, "blog")

    def test_clean_page_no_issues(self):
        """A perfect page should have zero SEO issues."""
        raw = _minimal_raw({
            "title": "Premium Diabevita Sugar Control Powder – Ecowell",  # 30–60 chars
            "meta_description": "Shop Diabevita — the clinically studied sugar control powder by Ecowell. Trusted by thousands.",  # 70–160
            "word_count": 600,
            "og_tags": {"og:image": "https://cdn.example.com/img.jpg"},
            "schema_markup": [{"@type": "Product"}],
            "media": [],
            "headings": {"h1": ["Diabevita"], "h2": [], "h3": [], "h4": [], "h5": [], "h6": []},
            "canonical_url": "https://www.ecowellonline.com/products/test",
        })
        issues = _detect_seo_issues(raw, "product")
        assert issues == [], f"Expected no issues, got: {issues}"


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.7 — Navigation Noise Filtering
# ═══════════════════════════════════════════════════════════════════════════════

class TestCleanBullets:

    def test_nav_words_filtered(self):
        result = _clean_bullets(["Home", "Shop All", "Contact Us", "Orders", "FAQs"])
        assert result == []

    def test_too_short_filtered(self):
        result = _clean_bullets(["Hi", "Ok", "  "])
        assert result == []

    def test_legitimate_content_preserved(self):
        bullets = [
            "Controls blood sugar levels naturally",
            "Contains 14 ayurvedic herbs",
            "No added sugar or preservatives",
        ]
        result = _clean_bullets(bullets)
        assert result == bullets

    def test_mixed_noise_and_content(self):
        bullets = ["Home", "Controls blood sugar levels naturally", "Facebook", "No added sugar"]
        result = _clean_bullets(bullets)
        assert "Controls blood sugar levels naturally" in result
        assert "No added sugar" in result
        assert "Home" not in result
        assert "Facebook" not in result

    def test_whitespace_stripped(self):
        result = _clean_bullets(["  Natural ingredients  "])
        assert result == ["Natural ingredients"]


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.8 — Determinism
# ═══════════════════════════════════════════════════════════════════════════════

class TestDeterminism:

    def test_normalize_page_identical_output(self):
        """Same input must produce identical output (excluding structured_at timestamp)."""
        raw = _minimal_raw()
        out1 = normalize_page(raw).model_dump()
        out2 = normalize_page(copy.deepcopy(raw)).model_dump()
        assert out1 == out2

    def test_determinism_with_real_page(self):
        if not AUDIT_STATE_FILE.exists():
            pytest.skip("audit_state.json not available")
        with open(AUDIT_STATE_FILE) as f:
            pages = json.load(f).get("pages", [])
        if not pages:
            pytest.skip("No pages in audit_state.json")
        raw = pages[0]
        out1 = normalize_page(copy.deepcopy(raw)).model_dump()
        out2 = normalize_page(copy.deepcopy(raw)).model_dump()
        assert out1 == out2

    def test_list_order_stable(self):
        """Internal links list order must match input order."""
        raw = _minimal_raw({
            "internal_links": [
                {"anchor_text": "A", "destination_url": "https://example.com/a"},
                {"anchor_text": "B", "destination_url": "https://example.com/b"},
                {"anchor_text": "C", "destination_url": "https://example.com/c"},
            ]
        })
        page = normalize_page(raw)
        urls = [lnk.destination_url for lnk in page.internal_links]
        assert urls == ["https://example.com/a", "https://example.com/b", "https://example.com/c"]


# ═══════════════════════════════════════════════════════════════════════════════
# QA-2.9 — Validator
# ═══════════════════════════════════════════════════════════════════════════════

class TestValidator:

    def test_valid_structured_pages_pass(self):
        if not (MEMORY_DIR / "structured_pages.json").exists():
            pytest.skip("structured_pages.json not generated yet — run normalizer first")
        assert run_validator() is True

    def test_invalid_page_rejected(self, tmp_path):
        bad_file = tmp_path / "structured_pages.json"
        bad_file.write_text(json.dumps({
            "pages": [{"url": "https://example.com", "page_type": "INVALID_TYPE", "crawled_at": "2026-01-01"}]
        }))
        import structuring.validator as vmod
        orig = vmod.INPUT_FILE
        vmod.INPUT_FILE = bad_file
        try:
            result = run_validator()
        finally:
            vmod.INPUT_FILE = orig
        assert result is False

    def test_empty_pages_array_passes(self, tmp_path):
        empty_file = tmp_path / "structured_pages.json"
        empty_file.write_text(json.dumps({"pages": []}))
        import structuring.validator as vmod
        orig = vmod.INPUT_FILE
        vmod.INPUT_FILE = empty_file
        try:
            result = run_validator()
        finally:
            vmod.INPUT_FILE = orig
        assert result is True

    def test_missing_file_returns_false(self, tmp_path):
        import structuring.validator as vmod
        orig = vmod.INPUT_FILE
        vmod.INPUT_FILE = tmp_path / "nonexistent.json"
        try:
            result = run_validator()
        finally:
            vmod.INPUT_FILE = orig
        assert result is False
