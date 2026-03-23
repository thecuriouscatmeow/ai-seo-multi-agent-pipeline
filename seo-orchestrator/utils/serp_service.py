"""
SERP Service — Phase 8
======================
Handles external Search Engine Results Page (SERP) retrieval via Serper.dev.
Serper proxies real-time Google results with a single API key.

Requires:
  - SERPER_API_KEY
"""

from __future__ import annotations

import asyncio
import os
import logging
import httpx
from urllib.parse import urlparse
from typing import Any
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("serp_service")

SERPER_URL = "https://google.serper.dev/search"


class SERPService:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("SERPER_API_KEY")

    async def search(self, query: str, num_results: int = 10) -> list[dict[str, Any]]:
        """
        Fetch top N organic results for a query via Serper.
        Returns a list of dicts: {"title": str, "url": str, "snippet": str, "domain": str}
        """
        if not self.api_key:
            logger.error("Missing SERPER_API_KEY. Check .env")
            return []

        payload = {
            "q": query,
            "num": num_results,
        }
        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(SERPER_URL, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()

                results = []
                for item in data.get("organic", []):
                    url = item.get("link")
                    results.append({
                        "title": item.get("title"),
                        "url": url,
                        "snippet": item.get("snippet"),
                        "domain": self._extract_domain(url),
                    })
                return results

        except httpx.HTTPStatusError as e:
            logger.error(f"Serper API error: {e.response.status_code} - {e.response.text}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error in SERP service: {str(e)}")
            return []

    async def search_enriched(self, query: str, num_results: int = 10) -> dict:
        """
        Enriched search: returns organic results + People Also Ask + related searches.

        Returns: {"organic": [...], "paa": [...], "related_searches": [...]}
        """
        if not self.api_key:
            logger.error("Missing SERPER_API_KEY. Check .env")
            return {"organic": [], "paa": [], "related_searches": []}

        payload = {"q": query, "num": num_results}
        headers = {"X-API-KEY": self.api_key, "Content-Type": "application/json"}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(SERPER_URL, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()

                organic = []
                for item in data.get("organic", []):
                    url = item.get("link")
                    organic.append({
                        "title": item.get("title"),
                        "url": url,
                        "snippet": item.get("snippet"),
                        "domain": self._extract_domain(url),
                    })

                paa = [
                    {"question": item.get("question", ""), "snippet": item.get("snippet", "")}
                    for item in data.get("peopleAlsoAsk", [])
                ]

                related = [
                    {"query": item.get("query", "")}
                    for item in data.get("relatedSearches", [])
                ]

                return {"organic": organic, "paa": paa, "related_searches": related}

        except httpx.HTTPStatusError as e:
            logger.error(f"Serper API error: {e.response.status_code} - {e.response.text}")
            return {"organic": [], "paa": [], "related_searches": []}
        except Exception as e:
            logger.error(f"Unexpected error in SERP service: {str(e)}")
            return {"organic": [], "paa": [], "related_searches": []}

    async def batch_search(
        self,
        queries: list[str],
        max_concurrent: int = 5,
        query_budget: int = 50,
    ) -> list[dict]:
        """
        Batch enriched search with concurrency limit and budget cap.

        Returns a list of enriched result dicts (one per query, up to budget).
        """
        capped = queries[:query_budget]
        logger.info(f"Batch search: {len(capped)}/{query_budget} queries (budget)")

        semaphore = asyncio.Semaphore(max_concurrent)
        results: list[dict] = []

        async def _search_one(q: str) -> dict:
            async with semaphore:
                return await self.search_enriched(q)

        tasks = [_search_one(q) for q in capped]
        results = await asyncio.gather(*tasks)

        logger.info(f"Used {len(capped)}/{query_budget} queries")
        return list(results)

    def _extract_domain(self, url: str | None) -> str:
        if not url:
            return "unknown"
        return urlparse(url).netloc
