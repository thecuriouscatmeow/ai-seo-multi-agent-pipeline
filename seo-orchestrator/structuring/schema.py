"""
structuring/schema.py — Canonical Page Schema (Phase 2, Step 5)

Defines Pydantic models for all Ecowell site page types.
These models are the contract consumed by all downstream agents (Phase 3+).
"""

from __future__ import annotations
from typing import Optional
from urllib.parse import urlparse
from pydantic import BaseModel, HttpUrl, field_validator


# ── Sub-models ────────────────────────────────────────────────────────────────

class Heading(BaseModel):
    h1: list[str] = []
    h2: list[str] = []
    h3: list[str] = []
    h4: list[str] = []
    h5: list[str] = []
    h6: list[str] = []


class InternalLink(BaseModel):
    anchor_text: str = ""
    destination_url: str


class MediaItem(BaseModel):
    type: str = "image"
    src: str
    alt_text: str = ""
    missing_alt: bool = False


class FaqItem(BaseModel):
    question: str
    answer: str


class ProductVariant(BaseModel):
    price: float
    currency: str = "INR"
    url: str
    availability: str = "InStock"


class ProductData(BaseModel):
    """Only populated when page_type == 'product'."""
    brand: Optional[str] = None
    price_inr: Optional[float] = None
    availability: Optional[str] = None
    image_url: Optional[str] = None
    schema_description: Optional[str] = None
    variants: list[ProductVariant] = []


# ── Page Types ────────────────────────────────────────────────────────────────

PAGE_TYPES = {
    "product": "/products/",
    "blog": "/blogs/",
    "collection": "/collections/",
    "page": "/pages/",
    "policies": "/policies/",
    "homepage": None,  # detected separately
}


def infer_page_type(url: str) -> str:
    """
    Classify a URL into a canonical page_type string.
    Works for any domain — uses path segments only, not hostname.
    Shopify stores (Ecowell, Wellbeing, OZiva, etc.) share the same path conventions.
    """
    try:
        path = urlparse(url).path or "/"
    except Exception:
        path = "/"
    if path in ("", "/"):
        return "homepage"
    for page_type, prefix in PAGE_TYPES.items():
        if prefix and path.startswith(prefix):
            return page_type
    return "unknown"


# ── Canonical Page Schema ─────────────────────────────────────────────────────

class CanonicalPage(BaseModel):
    """
    Canonical structured representation of any crawled page.
    All analysis agents must consume this shape.
    """
    # Identity
    page_type: str                     # product | blog | collection | page | homepage | unknown
    url: str
    crawled_at: str
    source: str = "site"               # "site" or "competitor"
    competitor_domain: Optional[str] = None   # e.g. "kapiva.in" — None for own site
    competitor_name: Optional[str] = None     # e.g. "Kapiva" — None for own site

    # SEO Core
    title: str = ""
    meta_description: str = ""
    canonical_url: str = ""
    robots: str = ""

    # Content
    headings: Heading = Heading()
    paragraphs: list[str] = []
    faq_items: list[FaqItem] = []
    bullet_points: list[str] = []
    word_count: int = 0                  # total word count for thin-content detection
    reading_ease: float = 0.0            # Flesch Reading Ease score (0–100)

    # Links & Media
    internal_links: list[InternalLink] = []
    external_links: list[str] = []       # external href list (for link analysis)
    media: list[MediaItem] = []

    # Structured Data
    schema_markup: list[dict] = []
    og_tags: dict = {}

    # Auto-detected issues (populated by normalizer)
    seo_issues: list[str] = []

    # Product-specific (None for all other page types)
    product_data: Optional[ProductData] = None

    @field_validator("page_type")
    @classmethod
    def validate_page_type(cls, v: str) -> str:
        valid = {"product", "blog", "collection", "page", "homepage", "policies", "unknown"}
        if v not in valid:
            raise ValueError(f"page_type must be one of {valid}, got '{v}'")
        return v
