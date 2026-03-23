"""
Competitor Discovery Agent — Phase 8
=====================================
Automatically identifies new competitors by mining SERPs for keywords derived
from product names and .seo-context keyword files.

Input:
  - config: site.products (slugs + names)
  - .seo-context/{slug}/{slug}_keywords.json   (tier1 / tier2 keyword lists)
  - .seo-context/{slug}/{slug}_keyword_clusters.json  (entity keywords)
Output:
  - .seo-memory/discovered_competitors.json   (legacy format, for backward compat)
  - .seo-memory/competitor_registry.json      (via CompetitorRegistry.save())
"""

from __future__ import annotations

import json
from pathlib import Path
from agents.base_agent import BaseAgent
from utils.serp_service import SERPService
from utils.domain_classifier import classify_competitor
from utils.competitor_registry import CompetitorRegistry
from utils.extractors import extract_entities_from_clusters


class CompetitorDiscoveryAgent(BaseAgent):
    agent_name = "CompetitorDiscoveryAgent"
    output_filename = "discovered_competitors.json"

    # Maximum total seed keywords sent to the SERP API.
    MAX_SEEDS = 15
    # Maximum top-volume keywords to take per product from the keywords.json.
    TOP_KEYWORDS_PER_PRODUCT = 5

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)
        self.serp_service = SERPService()

        # Noise domains — filtered out during SERP mining before threat scoring.
        self.noise_domains = {
            "amazon.com", "wikipedia.org", "reddit.com", "youtube.com", "facebook.com",
            "instagram.com", "pinterest.com", "quora.com", "ebay.com", "walmart.com",
            "target.com",
        }

        # Build ignored set: noise + own site + all known competitor domains so
        # discovery surfaces only genuinely new domains.
        self.ignored_domains: set[str] = self.noise_domains.copy()

        from urllib.parse import urlparse

        site_domain = self.config.get("site", {}).get("base_url", "")
        if site_domain:
            self.ignored_domains.add(urlparse(site_domain).netloc)

        for comp in self.config.get("brand_competitors", []):
            burl = comp.get("base_url", "")
            if burl:
                self.ignored_domains.add(urlparse(burl).netloc)

        for product_group in self.config.get("product_competitors", []):
            for comp in product_group.get("competitors", []):
                burl = comp.get("base_url", "")
                if burl:
                    self.ignored_domains.add(urlparse(burl).netloc)

    # ── Seed extraction ───────────────────────────────────────────────────────

    def _extract_seed_keywords(self) -> list[str]:
        """Build seed keyword list from product config + .seo-context files.

        Strategy (in priority order, deduped, capped at MAX_SEEDS):
          1. Product name + slug as plain-text queries.
          2. Top-volume tier1/tier2 keywords from {slug}_keywords.json.
          3. High-signal entity keywords from {slug}_keyword_clusters.json.
        """
        seeds: list[str] = []
        seen: set[str] = set()

        def _add(kw: str) -> None:
            kw = kw.strip().lower()
            if kw and kw not in seen:
                seen.add(kw)
                seeds.append(kw)

        products = self.config.get("site", {}).get("products", [])

        for product in products:
            slug: str = product.get("slug", "").strip()
            if not slug:
                continue

            # 1. Product slug itself as a seed query.
            _add(slug)

            # 2. Top keywords by volume from {slug}_keywords.json.
            kw_path = self._context_dir / slug / f"{slug}_keywords.json"
            if kw_path.exists():
                try:
                    kw_data = json.loads(kw_path.read_text(encoding="utf-8"))
                except Exception:
                    kw_data = {}

                # Support both {"keywords": [...]} and {"tier1": [...], "tier2": [...]} formats.
                flat_keywords: list[dict] = []

                if "keywords" in kw_data:
                    # Generic format: list with "keyword" + "volume" fields.
                    flat_keywords = kw_data["keywords"]
                else:
                    # Tiered format (diabevita style): tier1 has vol_india, tier2 has vol_india.
                    for tier_key in ("tier1", "tier2"):
                        for entry in kw_data.get(tier_key, []):
                            flat_keywords.append(entry)

                # Sort by volume (support both "volume" and "vol_india" field names).
                def _vol(entry: dict) -> int:
                    return entry.get("volume", 0) or entry.get("vol_india", 0)

                flat_keywords.sort(key=_vol, reverse=True)

                for entry in flat_keywords[: self.TOP_KEYWORDS_PER_PRODUCT]:
                    kw = entry.get("keyword", "")
                    if kw:
                        _add(kw)

            # 3. Entity keywords from {slug}_keyword_clusters.json.
            cluster_path = self._context_dir / slug / f"{slug}_keyword_clusters.json"
            if cluster_path.exists():
                try:
                    cluster_data = json.loads(cluster_path.read_text(encoding="utf-8"))
                    entity_kws = extract_entities_from_clusters(cluster_data)
                    # Add a limited subset to avoid flooding the seed list.
                    for kw in entity_kws[:5]:
                        _add(kw)
                except Exception:
                    pass

            if len(seeds) >= self.MAX_SEEDS:
                break

        return seeds[: self.MAX_SEEDS]

    # ── Main run ──────────────────────────────────────────────────────────────

    async def run(self) -> dict:
        self.logger.info("Running Competitor Discovery Agent...")

        # 1. Build seed keywords from config + .seo-context files.
        seeds = self._extract_seed_keywords()

        if not seeds:
            self.logger.warning("No seed keywords found — check site.products in config.")
            return {"status": "no_keywords_found"}

        self.logger.info(
            f"Searching SERPs for {len(seeds)} seed keywords: {', '.join(seeds)}"
        )

        # 2. Build registry from config so we have known_brand_domains for classification.
        registry = CompetitorRegistry(memory_dir=self._memory_dir)
        registry.load_from_config(self.config)

        # 3. SERP Mining — domain → {score, keywords, top_results}.
        discovery_pool: dict[str, dict] = {}

        for i, keyword in enumerate(seeds):
            self.logger.info(f"  [{i + 1}/{len(seeds)}] Searching: '{keyword}'")
            results = await self.serp_service.search(keyword)

            for rank, res in enumerate(results, 1):
                domain = res["domain"]
                # Normalize: strip www. prefix for consistent matching.
                normalized = domain[4:] if domain.startswith("www.") else domain
                if domain in self.ignored_domains or normalized in self.ignored_domains:
                    continue

                if domain not in discovery_pool:
                    discovery_pool[domain] = {"score": 0.0, "keywords": [], "top_results": []}

                # Reciprocal Rank scoring.
                discovery_pool[domain]["score"] += 1.0 / rank
                discovery_pool[domain]["keywords"].append(keyword)
                if len(discovery_pool[domain]["top_results"]) < 2:
                    discovery_pool[domain]["top_results"].append(res)

        # 4. Finalize & sort.
        sorted_competitors = []
        for domain, data in discovery_pool.items():
            sorted_competitors.append({
                "domain": domain,
                "threat_score": round(data["score"], 3),
                "keyword_overlap_count": len(data["keywords"]),
                "overlapping_keywords": list(set(data["keywords"])),
                "examples": data["top_results"],
            })

        sorted_competitors.sort(key=lambda x: x["threat_score"], reverse=True)

        # 5. Classify top-10 using 4-type classifier with known brand context.
        known_brand_domains = registry.known_brand_domains
        top_discoveries = sorted_competitors[:10]
        for entry in top_discoveries:
            snippets = [ex.get("snippet", "") for ex in entry.get("examples", [])]
            entry["domain_type"] = classify_competitor(
                entry["domain"], snippets, known_brand_domains=known_brand_domains
            )

        # 6. Merge discoveries into registry and persist.
        new_count = registry.merge_discoveries(top_discoveries)
        reg_path = registry.save()
        self.logger.info(
            f"Registry updated: {new_count} new competitors added, saved to {reg_path}"
        )

        # 7. Build result and save legacy discovered_competitors.json.
        result = {
            "agent": self.agent_name,
            "summary": {
                "keywords_searched": len(seeds),
                "new_competitors_found": len(sorted_competitors),
                "registry_new_entries": new_count,
            },
            "top_discoveries": top_discoveries,
        }

        self.save_output(result)
        self.logger.info(
            f"Discovery complete. Found {len(sorted_competitors)} potential competitors."
        )
        return result
