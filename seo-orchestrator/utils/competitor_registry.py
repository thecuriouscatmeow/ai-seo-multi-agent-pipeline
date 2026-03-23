"""
Competitor Registry — Central source of truth for all competitor metadata.
=========================================================================
Merges config-defined competitors (brand_competitors, product_competitors)
with dynamically discovered competitors (CompetitorDiscoveryAgent output).

Persists to .seo-memory/competitor_registry.json.

Design:
  - Keyed by domain (normalized, no www.)
  - Each entry: {name, domain, base_url, competitor_type, product_slugs,
                  target_urls, source, threat_score, overlapping_keywords}
  - A competitor may appear in both brand and product config (e.g. Kapiva):
    types are stored as a list; product_slugs and target_urls are unioned.

Usage:
    registry = CompetitorRegistry()
    registry.load_from_config(config)

    # After discovery agent runs:
    with open(".seo-memory/discovered_competitors.json") as f:
        disc = json.load(f)
    registry.merge_discoveries(disc.get("top_discoveries", []))

    registry.save()
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _normalize_domain(url_or_domain: str) -> str:
    """Return lowercase root+TLD domain from a URL or bare domain string.

    Examples:
        "https://www.kapiva.in/some/path" → "kapiva.in"
        "www.kapiva.in"                   → "kapiva.in"
        "kapiva.in"                       → "kapiva.in"
    """
    s = url_or_domain.strip()
    if not s:
        return ""
    # If it looks like a URL, parse it
    if "://" in s:
        netloc = urlparse(s).netloc
    else:
        netloc = s
    # Strip www. prefix
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc.lower()


def _root_label(domain: str) -> str:
    """Return the first label of a domain (e.g. 'kapiva' from 'kapiva.in')."""
    return domain.split(".")[0] if domain else ""


# ---------------------------------------------------------------------------
# CompetitorRegistry
# ---------------------------------------------------------------------------

class CompetitorRegistry:
    """Central registry for all competitors — config-defined + discovered.

    Internal storage is a dict keyed by normalized domain.
    Each value is a competitor dict with keys:
        name               : str   — display name (may be empty for discovered-only)
        domain             : str   — normalized domain (e.g. "kapiva.in")
        base_url           : str   — canonical base URL
        competitor_types   : list  — subset of ["brand","product","seo","editorial"]
        product_slugs      : list  — product slugs this competitor is linked to
        target_urls        : list  — specific pages to crawl / analyse
        source             : str   — "config" | "discovered" | "both"
        threat_score       : float | None
        overlapping_keywords : list
        examples           : list  — SERP example URLs from discovery (for editorial/seo)
    """

    REGISTRY_FILENAME = "competitor_registry.json"
    NOISE_TYPES = {"noise"}

    def __init__(self, memory_dir: "Path | str" = ".seo-memory") -> None:
        self._memory_dir = Path(memory_dir)
        self._competitors: dict[str, dict] = {}  # domain → competitor dict

    # -----------------------------------------------------------------------
    # Loading from config
    # -----------------------------------------------------------------------

    def load_from_config(self, config: dict) -> "CompetitorRegistry":
        """Parse brand_competitors and product_competitors from a config dict.

        - brand_competitors  → type "brand"
        - product_competitors → type "product", linked to the product_slug
        - A competitor appearing in both sections is merged: competitor_types
          becomes ["brand", "product"] and product_slugs / target_urls are
          combined (union, order-preserved).

        Returns self to allow chaining.
        """
        # ── Brand competitors ─────────────────────────────────────────────
        for entry in config.get("brand_competitors", []):
            domain = _normalize_domain(entry.get("base_url", ""))
            if not domain:
                continue
            self._upsert(
                domain=domain,
                name=entry.get("name", ""),
                base_url=entry.get("base_url", ""),
                competitor_type="brand",
                product_slug=None,
                target_urls=entry.get("target_urls", []),
                source="config",
            )

        # ── Product competitors ───────────────────────────────────────────
        for product_group in config.get("product_competitors", []):
            product_slug = product_group.get("product_slug", "")
            for entry in product_group.get("competitors", []):
                domain = _normalize_domain(entry.get("base_url", ""))
                if not domain:
                    continue
                self._upsert(
                    domain=domain,
                    name=entry.get("name", ""),
                    base_url=entry.get("base_url", ""),
                    competitor_type="product",
                    product_slug=product_slug,
                    target_urls=entry.get("target_urls", []),
                    source="config",
                )

        return self

    # -----------------------------------------------------------------------
    # Merging discoveries
    # -----------------------------------------------------------------------

    def merge_discoveries(self, discoveries: "list[dict]") -> int:
        """Merge discovered competitors from CompetitorDiscoveryAgent output.

        Each discovery dict is expected to have:
            domain              : str
            domain_type         : str   ("brand"|"product"|"seo"|"editorial"|"noise")
            threat_score        : float
            overlapping_keywords: list[str]
            examples            : list[dict]  — SERP result objects

        Rules:
          - Skip entries with domain_type == "noise" (or absent domain).
          - If domain already in registry (config-defined): update threat_score
            and overlapping_keywords; do NOT change competitor_types.
          - If new domain: add with type from discovery.

        Returns count of *newly* added competitors (excludes updates).
        """
        new_count = 0
        for disc in discoveries:
            domain = _normalize_domain(disc.get("domain", ""))
            if not domain:
                continue

            domain_type = disc.get("domain_type", "seo")
            if domain_type in self.NOISE_TYPES:
                continue

            threat_score = disc.get("threat_score")
            keywords = disc.get("overlapping_keywords", [])
            examples = disc.get("examples", [])

            if domain in self._competitors:
                # Update metadata but preserve config-assigned type
                comp = self._competitors[domain]
                comp["threat_score"] = threat_score
                # Union keywords
                existing_kw = set(comp.get("overlapping_keywords", []))
                comp["overlapping_keywords"] = list(existing_kw | set(keywords))
                # Track examples for crawl targets
                if examples and not comp.get("examples"):
                    comp["examples"] = examples
                # Upgrade source if it was config-only
                if comp["source"] == "config":
                    comp["source"] = "both"
            else:
                # New competitor from discovery
                self._competitors[domain] = {
                    "name": disc.get("name", ""),
                    "domain": domain,
                    "base_url": f"https://{domain}",
                    "competitor_types": [domain_type],
                    "product_slugs": [],
                    "target_urls": [],
                    "source": "discovered",
                    "threat_score": threat_score,
                    "overlapping_keywords": keywords,
                    "examples": examples,
                }
                new_count += 1

        return new_count

    # -----------------------------------------------------------------------
    # Querying
    # -----------------------------------------------------------------------

    def get_competitors(
        self,
        competitor_type: "Optional[str]" = None,
        product_slug: "Optional[str]" = None,
    ) -> "list[dict]":
        """Return competitors filtered by type and/or product_slug.

        Args:
            competitor_type: "brand" | "product" | "seo" | "editorial" | None (all)
            product_slug:    filter to competitors linked to this slug; None = all

        Returns list of competitor dicts (copies, not references).
        """
        results = []
        for comp in self._competitors.values():
            if competitor_type is not None:
                if competitor_type not in comp.get("competitor_types", []):
                    continue
            if product_slug is not None:
                if product_slug not in comp.get("product_slugs", []):
                    continue
            results.append(dict(comp))  # shallow copy
        return results

    def get_crawl_targets(
        self, competitor_type: "Optional[str]" = None
    ) -> "list[dict]":
        """Return URL targets grouped by competitor, for use by crawlers.

        Each item in the returned list:
            {
                name            : str,
                domain          : str,
                competitor_types: list[str],
                product_slugs   : list[str],
                urls            : list[str],
            }

        For brand/product competitors:   urls = target_urls from config.
        For editorial/seo (discovered):  urls = SERP example URLs from discovery.

        Competitors with no URLs are included with an empty urls list so callers
        can decide whether to skip them.
        """
        targets = []
        comps = self.get_competitors(competitor_type=competitor_type)
        for comp in comps:
            urls: list[str] = list(comp.get("target_urls", []))

            # For discovery-sourced competitors, pull SERP example URLs
            if not urls:
                for ex in comp.get("examples", []):
                    url = ex.get("url") or ex.get("link") or ""
                    if url:
                        urls.append(url)

            targets.append({
                "name": comp.get("name", ""),
                "domain": comp["domain"],
                "competitor_types": comp.get("competitor_types", []),
                "product_slugs": comp.get("product_slugs", []),
                "urls": urls,
            })
        return targets

    # -----------------------------------------------------------------------
    # Persistence
    # -----------------------------------------------------------------------

    def save(self, path: "Optional[Path | str]" = None) -> Path:
        """Persist the registry to a JSON file.

        Default path: <memory_dir>/competitor_registry.json
        """
        out_path = Path(path) if path else self._memory_dir / self.REGISTRY_FILENAME
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "competitors": list(self._competitors.values()),
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        return out_path

    @classmethod
    def load(cls, path: "Path | str") -> "CompetitorRegistry":
        """Load a registry from a JSON file produced by save().

        Returns a new CompetitorRegistry instance populated from the file.
        """
        file_path = Path(path)
        with open(file_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        # Derive memory_dir as the directory containing the registry file
        registry = cls(memory_dir=file_path.parent)

        competitors: list[dict]
        if isinstance(payload, list):
            # Legacy format: bare list
            competitors = payload
        elif isinstance(payload, dict):
            competitors = payload.get("competitors", [])
        else:
            competitors = []

        for comp in competitors:
            domain = comp.get("domain", "")
            if domain:
                registry._competitors[domain] = comp

        return registry

    # -----------------------------------------------------------------------
    # Convenience properties
    # -----------------------------------------------------------------------

    @property
    def known_brand_domains(self) -> "set[str]":
        """Return the set of root domain labels (e.g. {'kapiva', 'oziva'}) for
        all competitors that have 'brand' in their competitor_types.

        Suitable for passing directly to classify_competitor(known_brand_domains=...).
        """
        roots: set[str] = set()
        for comp in self._competitors.values():
            if "brand" in comp.get("competitor_types", []):
                roots.add(_root_label(comp["domain"]))
        return roots

    def __len__(self) -> int:
        return len(self._competitors)

    def __repr__(self) -> str:
        return f"CompetitorRegistry({len(self)} competitors)"

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _upsert(
        self,
        domain: str,
        name: str,
        base_url: str,
        competitor_type: str,
        product_slug: "Optional[str]",
        target_urls: "list[str]",
        source: str,
    ) -> None:
        """Insert or merge a competitor entry.

        If the domain already exists, the new type is added (if not present),
        the product_slug is appended (if not present), and target_urls are
        unioned (preserving order).
        """
        if domain not in self._competitors:
            self._competitors[domain] = {
                "name": name,
                "domain": domain,
                "base_url": base_url,
                "competitor_types": [competitor_type],
                "product_slugs": [product_slug] if product_slug else [],
                "target_urls": list(target_urls),
                "source": source,
                "threat_score": None,
                "overlapping_keywords": [],
                "examples": [],
            }
        else:
            comp = self._competitors[domain]

            # Update name if we have a better one
            if name and not comp["name"]:
                comp["name"] = name

            # Union competitor_types
            if competitor_type not in comp["competitor_types"]:
                comp["competitor_types"].append(competitor_type)

            # Union product_slugs
            if product_slug and product_slug not in comp["product_slugs"]:
                comp["product_slugs"].append(product_slug)

            # Union target_urls (preserve order, no duplicates)
            existing_urls = set(comp["target_urls"])
            for u in target_urls:
                if u not in existing_urls:
                    comp["target_urls"].append(u)
                    existing_urls.add(u)
