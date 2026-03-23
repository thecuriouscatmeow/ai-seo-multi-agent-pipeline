#!/usr/bin/env python3
"""
competitor_crawler.py — Competitor Site Crawler
================================================
Same extraction logic as site_crawler.py but scoped to competitor URLs.
Tags each result with source="competitor", competitor_domain, and
competitor_type (one of: "brand" | "product" | "seo" | "editorial").

Source of truth for crawl targets is CompetitorRegistry.  Config-defined
brand/product competitors are loaded first, then any persisted discovery
results are merged in before crawling begins.

Writes output to .seo-memory/competitor_cache.json.

Usage (standalone):
    python -m crawler.competitor_crawler --url https://competitor.com/product
    python -m crawler.competitor_crawler --config config.yaml
    python -m crawler.competitor_crawler --config config.yaml --dry-run
"""

import asyncio
import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import yaml

from crawler.site_crawler import crawl_page, MEMORY_DIR
from utils.competitor_registry import CompetitorRegistry

logger = logging.getLogger("competitor_crawler")

ROOT = Path(__file__).parent.parent


# ── Cache I/O ─────────────────────────────────────────────────────────────────

def _write_competitor_cache(pages: list[dict]) -> None:
    """Write competitor pages to .seo-memory/competitor_cache.json, snapshotting old version."""
    path = MEMORY_DIR / "competitor_cache.json"
    prev_path = MEMORY_DIR / "competitor_cache_prev.json"

    if path.exists():
        try:
            import shutil
            shutil.copy2(path, prev_path)
            logger.info(f"  Snapshotted previous cache to {prev_path.name}")
        except Exception as e:
            logger.warning(f"  Failed to snapshot previous cache: {str(e)}")

    output = {
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(pages),
        "pages": pages,
    }
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    logger.info(f"  Wrote {path} ({len(pages)} competitor pages)")


def _append_competitor_cache(memory_dir: Path, new_pages: list[dict]) -> None:
    """Append new pages to competitor_cache.json, deduplicating by URL."""
    path = memory_dir / "competitor_cache.json"
    existing_pages: list[dict] = []
    if path.exists():
        try:
            data = json.loads(path.read_text())
            existing_pages = data.get("pages", [])
        except Exception:
            pass

    seen_urls: set[str] = {p.get("url", "") for p in existing_pages}
    for page in new_pages:
        if page.get("url", "") not in seen_urls:
            existing_pages.append(page)
            seen_urls.add(page.get("url", ""))

    output = {
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(existing_pages),
        "pages": existing_pages,
    }
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    logger.info(
        f"  Appended {len(new_pages)} pages to {path.name} ({len(existing_pages)} total)"
    )


# ── Core crawl logic ──────────────────────────────────────────────────────────

async def crawl_competitors(config: dict) -> list[dict]:
    """Crawl all competitors from CompetitorRegistry.

    Steps:
      1. Build registry from config (brand + product competitors).
      2. Try to load persisted registry (from a previous discovery run) and merge.
      3. Try to load discovered_competitors.json and merge new discoveries.
      4. Save the updated registry.
      5. Crawl all targets returned by registry.get_crawl_targets().
         - brand/product: crawl config-defined target_urls.
         - editorial/seo:  crawl only the SERP-ranking example URLs (not whole domains).
      6. Write competitor_cache.json.

    Each crawled page is tagged with:
      - competitor_name     : str
      - competitor_domain   : str
      - competitor_types    : list[str]  — all types for this domain
      - competitor_type     : str        — primary type (first in competitor_types)
      - product_slugs       : list[str]
      - product_slug        : str | None — first product slug (backward compat)

    Returns all crawled pages.
    """
    memory_dir = Path(config.get("memory_dir", str(MEMORY_DIR)))

    # 1. Build registry from config.
    registry = CompetitorRegistry(memory_dir=memory_dir)
    registry.load_from_config(config)

    # 2. Try to merge from a persisted registry file.
    reg_path = memory_dir / CompetitorRegistry.REGISTRY_FILENAME
    if reg_path.exists():
        try:
            persisted = CompetitorRegistry.load(reg_path)
            for comp in persisted.get_competitors():
                registry.merge_discoveries([{
                    "domain": comp["domain"],
                    "domain_type": comp["competitor_types"][0] if comp.get("competitor_types") else "seo",
                    "threat_score": comp.get("threat_score"),
                    "overlapping_keywords": comp.get("overlapping_keywords", []),
                    "examples": comp.get("examples", []),
                }])
        except Exception as e:
            logger.warning(f"  Could not load persisted registry: {e}")

    # 3. Merge from discovered_competitors.json (legacy discovery output).
    discovered_path = memory_dir / "discovered_competitors.json"
    if discovered_path.exists():
        try:
            disc_data = json.loads(discovered_path.read_text())
            new_count = registry.merge_discoveries(disc_data.get("top_discoveries", []))
            if new_count:
                logger.info(f"  Merged {new_count} new competitors from discovered_competitors.json")
        except Exception as e:
            logger.warning(f"  Could not load discovered_competitors.json: {e}")

    # 4. Persist the merged registry.
    registry.save()

    # 5. Crawl all targets.
    max_concurrent = config.get("crawler", {}).get("max_concurrent_pages", 5)
    semaphore = asyncio.Semaphore(max_concurrent)
    all_pages: list[dict] = []

    async def _fetch(url: str, target: dict) -> "dict | None":
        async with semaphore:
            page = await crawl_page(url, config, source="competitor")
            if page:
                page["competitor_name"] = target["name"]
                page["competitor_domain"] = target["domain"]
                page["competitor_types"] = target["competitor_types"]
                # Primary type for simple consumers.
                page["competitor_type"] = (
                    target["competitor_types"][0] if target["competitor_types"] else "seo"
                )
                page["product_slugs"] = target["product_slugs"]
                # Scalar backward-compat alias.
                page["product_slug"] = (
                    target["product_slugs"][0] if target["product_slugs"] else None
                )
            return page

    targets = registry.get_crawl_targets()
    for target in targets:
        urls = target.get("urls", [])
        types = target.get("competitor_types", [])
        name = target.get("name") or target.get("domain", "unknown")

        if not urls:
            logger.info(f"  Skipping '{name}' — no URLs available")
            continue

        # For editorial/seo discovered competitors: cap at 3 SERP example URLs.
        is_discovered_only = all(t in ("editorial", "seo") for t in types)
        if is_discovered_only:
            urls = urls[:3]

        logger.info(
            f"  Crawling {'/'.join(types)} competitor: {name} ({len(urls)} URL(s))"
        )
        results = await asyncio.gather(*[_fetch(u, target) for u in urls])
        pages = [r for r in results if r is not None]
        logger.info(f"    {len(pages)}/{len(urls)} pages crawled for {name}")
        all_pages.extend(pages)

    _write_competitor_cache(all_pages)
    return all_pages


# ── Backward-compat editorial crawl ──────────────────────────────────────────

async def crawl_editorial_competitors(config: dict) -> None:
    """Crawl editorial/seo domains from the registry or discovered_competitors.json.

    Kept for backward compatibility.  Internally reads the persisted registry
    (or falls back to discovered_competitors.json) and crawls only the SERP
    example URLs for editorial and seo-type competitors.
    """
    memory_dir = Path(config.get("memory_dir", str(MEMORY_DIR)))

    # Try to load from registry first.
    reg_path = memory_dir / CompetitorRegistry.REGISTRY_FILENAME
    editorial_entries: list[dict] = []

    if reg_path.exists():
        try:
            registry = CompetitorRegistry.load(reg_path)
            for comp in registry.get_competitors():
                types = comp.get("competitor_types", [])
                if any(t in ("editorial", "seo") for t in types):
                    editorial_entries.append(comp)
        except Exception as e:
            logger.warning(f"  Could not load registry for editorial crawl: {e}")

    # Fallback to discovered_competitors.json.
    if not editorial_entries:
        discovered_path = memory_dir / "discovered_competitors.json"
        if not discovered_path.exists():
            return
        data = json.loads(discovered_path.read_text())
        editorial_entries = [
            e for e in data.get("top_discoveries", [])
            if e.get("domain_type") in ("editorial", "seo", "healthcare")
        ]

    if not editorial_entries:
        logger.info("  No editorial/seo competitors found to crawl.")
        return

    max_concurrent = config.get("crawler", {}).get("max_concurrent_pages", 5)
    semaphore = asyncio.Semaphore(max_concurrent)

    async def _fetch_editorial(url: str, domain: str, comp_types: list[str]) -> "dict | None":
        async with semaphore:
            page = await crawl_page(url, config, source="competitor")
            if page:
                page["competitor_name"] = domain
                page["competitor_domain"] = domain
                page["competitor_types"] = comp_types
                page["competitor_type"] = comp_types[0] if comp_types else "editorial"
                page["product_slugs"] = []
                page["product_slug"] = None
            return page

    fetch_tasks = []
    for entry in editorial_entries:
        domain = entry.get("domain", "")
        # Support both registry format (competitor_types list) and legacy (domain_type str).
        comp_types = entry.get("competitor_types") or [entry.get("domain_type", "editorial")]
        examples = entry.get("examples", [])
        for example in examples[:3]:
            url = example.get("url") or example.get("link") or ""
            if url:
                fetch_tasks.append(_fetch_editorial(url, domain, comp_types))

    if not fetch_tasks:
        return

    results = await asyncio.gather(*fetch_tasks)
    all_pages = [p for p in results if p is not None]

    if all_pages:
        logger.info(f"  Crawled {len(all_pages)} editorial/seo pages")
        _append_competitor_cache(memory_dir, all_pages)


# ── CLI Entry Point ───────────────────────────────────────────────────────────

async def _cli_main(args: argparse.Namespace) -> None:
    cfg_path = Path(args.config) if args.config else ROOT / "config.yaml"
    with open(cfg_path) as f:
        config = yaml.safe_load(f)

    if args.url:
        # Single URL mode (for testing): treat as a brand competitor.
        domain = urlparse(args.url).netloc
        config.setdefault("brand_competitors", []).append(
            {"name": domain, "base_url": args.url, "target_urls": [args.url]}
        )

    brand_comps = config.get("brand_competitors", [])
    product_groups = config.get("product_competitors", [])

    if not brand_comps and not product_groups:
        logger.error(
            "No competitors found. Populate config.yaml → brand_competitors / product_competitors."
        )
        return

    if args.dry_run:
        # Build registry and print targets without crawling.
        memory_dir = Path(config.get("memory_dir", str(MEMORY_DIR)))
        registry = CompetitorRegistry(memory_dir=memory_dir)
        registry.load_from_config(config)

        # Try to merge persisted discoveries.
        discovered_path = memory_dir / "discovered_competitors.json"
        if discovered_path.exists():
            try:
                disc_data = json.loads(discovered_path.read_text())
                registry.merge_discoveries(disc_data.get("top_discoveries", []))
            except Exception:
                pass

        for target in registry.get_crawl_targets():
            types_str = "/".join(target["competitor_types"])
            slugs_str = ",".join(target["product_slugs"]) or "—"
            logger.info(
                f"[DRY RUN] {types_str} competitor '{target['name']}' "
                f"(slugs={slugs_str}): {target['urls']}"
            )
        return

    await crawl_competitors(config)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="Ecowell Competitor Crawler")
    parser.add_argument("--url", type=str, help="Crawl a single competitor URL")
    parser.add_argument("--config", type=str, help="Path to config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Print URLs without crawling")
    args = parser.parse_args()

    asyncio.run(_cli_main(args))
