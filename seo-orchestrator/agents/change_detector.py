"""
Competitor Change Detector — Phase 8
====================================
Detects content changes between the current crawl and previous crawl of competitors.
Alerts on new strategy signals: title changes, new headings, removed sections.

Input:
  - .seo-memory/competitor_cache.json
  - .seo-memory/competitor_cache_prev.json
Output:
  - .seo-memory/competitor_changes.json
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from agents.base_agent import BaseAgent


class CompetitorChangeDetector(BaseAgent):
    agent_name = "CompetitorChangeDetector"
    output_filename = "competitor_changes.json"

    def __init__(self, config: dict | None = None) -> None:
        super().__init__(config)

    def load_cache(self, filename: str) -> dict:
        path = self._memory_dir / filename
        if not path.exists():
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def run(self) -> dict:
        self.logger.info("Running Competitor Change Detector...")

        current = self.load_cache("competitor_cache.json")
        previous = self.load_cache("competitor_cache_prev.json")

        if not current or not previous:
            self.logger.info("Missing previous or current cache. No comparison possible.")
            return {"status": "skipped", "reason": "Missing cache files"}

        # Map by URL for easy comparison
        prev_pages = {p["url"]: p for p in previous.get("pages", [])}
        curr_pages = {p["url"]: p for p in current.get("pages", [])}

        all_urls = set(prev_pages.keys()) | set(curr_pages.keys())
        changes_found = []

        for url in all_urls:
            p = prev_pages.get(url)
            c = curr_pages.get(url)

            if not p:
                changes_found.append({
                    "url": url,
                    "change_type": "new_page_discovered",
                    "details": "Page was not present in previous crawl."
                })
                continue
            
            if not c:
                changes_found.append({
                    "url": url,
                    "change_type": "page_removed",
                    "details": "Page is missing from current crawl."
                })
                continue

            # Compare specific fields
            diffs = []
            
            # Title
            if p.get("title") != c.get("title"):
                diffs.append({
                    "field": "title",
                    "old": p.get("title"),
                    "new": c.get("title")
                })

            # Headings (Simple count comparison first, then check additions)
            p_headings = set(p.get("headings", []))
            c_headings = set(c.get("headings", []))
            
            added_h = list(c_headings - p_headings)
            removed_h = list(p_headings - c_headings)
            
            if added_h or removed_h:
                diffs.append({
                    "field": "headings",
                    "added": added_h,
                    "removed": removed_h
                })

            if diffs:
                changes_found.append({
                    "url": url,
                    "competitor": c.get("competitor_name"),
                    "change_type": "content_updated",
                    "diffs": diffs
                })

        result = {
            "agent": self.agent_name,
            "summary": {
                "total_urls_compared": len(all_urls),
                "urls_with_changes": len(changes_found)
            },
            "changes": changes_found
        }

        self.save_output(result)
        self.logger.info(f"✅ Comparison complete. Found {len(changes_found)} changes.")
        return result
