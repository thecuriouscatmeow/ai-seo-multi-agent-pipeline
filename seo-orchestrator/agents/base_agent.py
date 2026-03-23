"""
Base Agent — Shared Interface for Analysis Agents
==================================================
All Phase 3 specialist agents inherit from BaseAgent.

Design principles (SRS §2):
  - Agents read structured evidence only (no raw HTML).
  - LLMs never invent data; _llm_analyze() is a stub that returns evidence
    directly until Phase 5 wires in real Gemini/Claude calls.
  - Each agent outputs a single JSON file to .seo-memory/.
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BaseAgent(ABC):
    """Abstract base class for all SEO analysis agents."""

    # Subclasses must declare these
    agent_name: str = "BaseAgent"
    output_filename: str = "base_output.json"

    def __init__(self, config: dict | None = None) -> None:
        self.config = config or {}
        self.logger = logging.getLogger(self.agent_name)

        root = Path(__file__).parent.parent
        self._memory_dir = root / self.config.get("output", {}).get("memory_dir", ".seo-memory")
        self._memory_dir.mkdir(parents=True, exist_ok=True)
        self._context_dir = root / self.config.get("output", {}).get("context_dir", ".seo-context")

    # ── Data I/O ────────────────────────────────────────────────────────────

    def load_structured_pages(self) -> list[dict]:
        """Load Phase 2 output: structured_pages.json."""
        path = self._memory_dir / "structured_pages.json"
        if not path.exists():
            raise FileNotFoundError(
                f"structured_pages.json not found at {path}. "
                "Run Phase 2 first (`python orchestrator.py --phase 2`)."
            )
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Support both list-of-pages or {"pages": [...]} wrapper
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("pages", list(data.values()))
        return []

    def load_competitor_pages(
        self,
        competitor_type: str | None = None,
        product_slug: str | None = None,
    ) -> list[dict]:
        """
        Load competitor pages from competitor_cache.json.

        Args:
            competitor_type: Filter to "brand" or "product" pages only.
                             None returns all pages.
            product_slug:    Filter to pages linked to a specific product slug
                             (e.g. "diabevita"). Only meaningful for product competitors.
                             None returns all pages (subject to competitor_type filter).
        """
        path = self._memory_dir / "competitor_cache.json"
        if not path.exists():
            self.logger.warning(f"competitor_cache.json not found at {path}")
            return []
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        pages: list[dict]
        if isinstance(data, list):
            pages = data
        elif isinstance(data, dict):
            pages = data.get("pages", list(data.values()))
        else:
            return []

        if competitor_type is not None:
            pages = [p for p in pages if p.get("competitor_type") == competitor_type]
        if product_slug is not None:
            pages = [p for p in pages if p.get("product_slug") == product_slug]

        return pages

    def load_competitor_pages_multi(
        self,
        competitor_types: list[str],
        product_slug: str | None = None,
    ) -> list[dict]:
        """
        Load competitor pages matching ANY of the given types.

        Args:
            competitor_types: List of types to include, e.g. ["brand", "editorial"].
            product_slug:    Optional product slug filter (applied after type filter).
        """
        path = self._memory_dir / "competitor_cache.json"
        if not path.exists():
            self.logger.warning(f"competitor_cache.json not found at {path}")
            return []
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        pages: list[dict]
        if isinstance(data, list):
            pages = data
        elif isinstance(data, dict):
            pages = data.get("pages", list(data.values()))
        else:
            return []

        type_set = set(competitor_types)
        pages = [p for p in pages if p.get("competitor_type") in type_set]
        if product_slug is not None:
            pages = [p for p in pages if p.get("product_slug") == product_slug]

        return pages

    def load_analysis_data(self, path) -> dict:
        """Load a JSON analysis file from the given path."""
        from pathlib import Path
        p = Path(path)
        if not p.exists():
            self.logger.warning(f"Analysis data not found at {p}")
            return {}
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)

    def _product_slug_for_url(self, url: str) -> str | None:
        """
        Return the product slug if the URL matches a known product in config,
        else None (homepage, blog, etc. return None).
        """
        for product in self.config.get("site", {}).get("products", []):
            product_url = product.get("url", "")
            if product_url and (product_url in url or url in product_url):
                return product.get("slug")
        return None

    def load_product_context_json(self, product_slug: str, filename: str) -> dict:
        """
        Load a JSON context file from .seo-context/{product_slug}/{filename}.

        Returns an empty dict if the file does not exist, so callers can safely
        treat a missing file as "no product-specific context available".
        """
        path = self._context_dir / product_slug / filename
        if not path.exists():
            self.logger.warning(f"Product context file not found: {path}")
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_output(self, data: Any, filename: str | None = None) -> Path:
        """Write agent output JSON to .seo-memory/."""
        out_path = self._memory_dir / (filename or self.output_filename)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.logger.info(f"✅ Output written → {out_path}")
        return out_path

    # ── LLM Hook (stub) ─────────────────────────────────────────────────────

    def _llm_analyze(self, prompt: str, evidence: dict) -> dict:
        """
        LLM analysis hook — currently returns evidence as-is (deterministic).

        Phase 5 will replace this with a real Gemini/Claude call:
          response = gemini_client.generate(prompt, context=evidence)
          return response.parsed_json

        For now, agents perform heuristic analysis directly on `evidence`.
        """
        return evidence

    # ── Entry Point ─────────────────────────────────────────────────────────

    @abstractmethod
    def run(self) -> dict:
        """
        Execute the agent's analysis.

        Must:
          1. Load structured pages via self.load_structured_pages()
          2. Analyse the data
          3. Save output via self.save_output(result)
          4. Return the result dict

        Returns:
            dict: The full analysis result written to disk.
        """
        ...

    # ── Helpers ─────────────────────────────────────────────────────────────

    @staticmethod
    def _safe_text(page: dict, *keys: str) -> str:
        """Extract nested text from a page dict safely."""
        val = page
        for k in keys:
            if not isinstance(val, dict):
                return ""
            val = val.get(k, "")
        return str(val) if val else ""

    @staticmethod
    def _all_text(page: dict) -> str:
        """Flatten all textual content from a page into a single string."""
        parts: list[str] = []

        def _collect(obj: Any) -> None:
            if isinstance(obj, str):
                parts.append(obj)
            elif isinstance(obj, list):
                for item in obj:
                    _collect(item)
            elif isinstance(obj, dict):
                for v in obj.values():
                    _collect(v)

        for field in ("title", "meta_description", "headings", "sections", "paragraphs", "content"):
            _collect(page.get(field, ""))

        return " ".join(parts)

    @staticmethod
    def _headings(page: dict) -> list[str]:
        """Return flat list of heading strings from a page."""
        raw = page.get("headings", [])
        result: list[str] = []
        
        if isinstance(raw, dict):
            for level, items in raw.items():
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, str):
                            result.append(item)
                        elif isinstance(item, dict):
                            text = item.get("text") or item.get("content") or ""
                            if text:
                                result.append(str(text))
        elif isinstance(raw, list):
            for h in raw:
                if isinstance(h, str):
                    result.append(h)
                elif isinstance(h, dict):
                    text = h.get("text") or h.get("content") or ""
                    if text:
                        result.append(str(text))
        return result
