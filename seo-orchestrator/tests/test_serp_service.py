"""
test_serp_service.py — QA-1B SERP Service Tests (Serper.dev)
=============================================================
Covers: Task 1B.3

All unit tests mock httpx and do NOT require a live API key.
The live integration test is marked skip — remove the decorator once SERPER_API_KEY is set in .env.
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.serp_service import SERPService, SERPER_URL


# ── Task 1B.3: Missing credentials ───────────────────────────────────────────

class TestSERPServiceMissingCredentials:
    """SERP service must fail gracefully when SERPER_API_KEY is absent."""

    @pytest.mark.asyncio
    async def test_missing_key_returns_empty_list(self):
        # Patch env to prevent the real key (loaded by load_dotenv at import) from leaking in
        with patch.dict("os.environ", {"SERPER_API_KEY": ""}):
            svc = SERPService(api_key=None)
            result = await svc.search("blood sugar supplement")
        assert result == [], f"Expected [] with no credentials, got {result}"

    @pytest.mark.asyncio
    async def test_missing_key_logs_error(self, caplog):
        import logging
        # Patch env to ensure no key leaks in from .env
        with patch.dict("os.environ", {"SERPER_API_KEY": ""}):
            svc = SERPService(api_key=None)
            with caplog.at_level(logging.ERROR, logger="serp_service"):
                await svc.search("test query")
        assert any(
            "SERPER_API_KEY" in record.message or "credentials" in record.message.lower()
            for record in caplog.records
        ), "Missing key must log an error mentioning SERPER_API_KEY or credentials"


# ── Task 1B.3: Request format ─────────────────────────────────────────────────

class TestSERPServiceRequestFormat:
    """Serper API requires POST with JSON body and X-API-KEY header."""

    @pytest.mark.asyncio
    async def test_uses_post_request(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"organic": []}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        svc = SERPService(api_key="test_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            await svc.search("blood sugar")

        mock_client.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_posts_to_correct_url(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"organic": []}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        svc = SERPService(api_key="test_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            await svc.search("blood sugar")

        url_called = mock_client.post.call_args[0][0]
        assert url_called == SERPER_URL, f"Expected POST to {SERPER_URL}, got {url_called}"

    @pytest.mark.asyncio
    async def test_api_key_sent_in_header(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"organic": []}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        svc = SERPService(api_key="my_serper_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            await svc.search("test query")

        call_kwargs = mock_client.post.call_args[1]
        headers = call_kwargs.get("headers", {})
        assert headers.get("X-API-KEY") == "my_serper_key", (
            f"X-API-KEY header must be the api key, got: {headers}"
        )

    @pytest.mark.asyncio
    async def test_query_sent_in_json_body(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"organic": []}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        svc = SERPService(api_key="test_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            await svc.search("blood sugar supplement india")

        call_kwargs = mock_client.post.call_args[1]
        body = call_kwargs.get("json", {})
        assert body.get("q") == "blood sugar supplement india"


# ── Task 1B.3: Result structure ───────────────────────────────────────────────

class TestSERPServiceResultStructure:
    """Verify result format when Serper returns organic results."""

    def _make_mock_client(self, organic_items: list[dict]) -> AsyncMock:
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"organic": organic_items}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)
        return mock_client

    @pytest.mark.asyncio
    async def test_result_has_required_keys(self):
        items = [{"title": "Kapiva Product", "link": "https://kapiva.in/product", "snippet": "A great supplement"}]
        mock_client = self._make_mock_client(items)

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("blood sugar")

        assert len(results) == 1
        for key in ("title", "url", "snippet", "domain"):
            assert key in results[0], f"Result missing required key '{key}'"

    @pytest.mark.asyncio
    async def test_url_maps_from_link_field(self):
        link = "https://wellbeingnutrition.com/products/diabetes-care-slow"
        items = [{"title": "Diabetes Care", "link": link, "snippet": "snippet"}]
        mock_client = self._make_mock_client(items)

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("diabetes care")

        assert results[0]["url"] == link

    @pytest.mark.asyncio
    async def test_domain_extracted_from_link(self):
        items = [{"title": "Page", "link": "https://kapiva.in/blood-sugar/product", "snippet": "..."}]
        mock_client = self._make_mock_client(items)

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("blood sugar")

        assert results[0]["domain"] == "kapiva.in"

    @pytest.mark.asyncio
    async def test_empty_organic_returns_empty_list(self):
        mock_client = self._make_mock_client([])

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("test query")

        assert results == []

    @pytest.mark.asyncio
    async def test_missing_organic_key_returns_empty_list(self):
        """Response without 'organic' key (e.g. only knowledgeGraph) must not crash."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"knowledgeGraph": {"title": "Something"}}
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("test query")

        assert results == []

    @pytest.mark.asyncio
    async def test_multiple_results_all_returned(self):
        items = [
            {"title": f"Result {i}", "link": f"https://site{i}.com/page", "snippet": f"snippet {i}"}
            for i in range(5)
        ]
        mock_client = self._make_mock_client(items)

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            results = await svc.search("test query", num_results=5)

        assert len(results) == 5


# ── Task 1B.3: Error handling ─────────────────────────────────────────────────

class TestSERPServiceErrorHandling:
    """SERP service must return [] and not raise on API errors."""

    @pytest.mark.asyncio
    async def test_http_error_returns_empty_list(self):
        import httpx
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        error_response = MagicMock()
        error_response.status_code = 401
        error_response.text = "Unauthorized"
        mock_client.post = AsyncMock(
            side_effect=httpx.HTTPStatusError("401", request=MagicMock(), response=error_response)
        )

        svc = SERPService(api_key="bad_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search("test query")

        assert result == []

    @pytest.mark.asyncio
    async def test_network_timeout_returns_empty_list(self):
        import httpx
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=httpx.TimeoutException("timed out"))

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search("test query")

        assert result == []

    @pytest.mark.asyncio
    async def test_unexpected_exception_returns_empty_list(self):
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=RuntimeError("unexpected"))

        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search("test query")

        assert result == []


# ── Task 1B.3: _extract_domain edge cases ─────────────────────────────────────

class TestExtractDomain:
    def setup_method(self):
        self.svc = SERPService(api_key="fake")

    def test_none_url_returns_unknown(self):
        assert self.svc._extract_domain(None) == "unknown"

    def test_empty_string_returns_empty_netloc(self):
        result = self.svc._extract_domain("")
        assert isinstance(result, str)

    def test_valid_url_returns_domain(self):
        assert self.svc._extract_domain("https://kapiva.in/product/page") == "kapiva.in"

    def test_url_with_subdomain(self):
        assert self.svc._extract_domain("https://www.ecowellonline.com/") == "www.ecowellonline.com"

    def test_url_with_path_only_does_not_crash(self):
        result = self.svc._extract_domain("/relative/path")
        assert isinstance(result, str)

    def test_url_no_scheme_does_not_crash(self):
        result = self.svc._extract_domain("kapiva.in/product")
        assert isinstance(result, str)


# ── Task 1B.6: Query budget ───────────────────────────────────────────────────

class TestSERPQueryBudget:
    """Products in config.yaml drive SERP query count — must stay within budget."""

    def test_product_count_within_reasonable_budget(self):
        import yaml
        config_path = Path(__file__).parent.parent / "config.yaml"
        with open(config_path) as f:
            config = yaml.safe_load(f)
        products = config.get("site", {}).get("products", [])
        assert len(products) <= 20, (
            f"Too many products ({len(products)}) — check Serper plan quota before running."
        )


# ── search_enriched tests ────────────────────────────────────────────────────

class TestSearchEnriched:
    """Verify search_enriched parses PAA, related searches, and organic results."""

    def _make_mock_client(self, response_data: dict) -> AsyncMock:
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = response_data
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)
        return mock_client

    @pytest.mark.asyncio
    async def test_search_enriched_parses_paa(self):
        data = {
            "organic": [],
            "peopleAlsoAsk": [
                {"question": "What is shilajit?", "snippet": "A natural substance"},
                {"question": "Is shilajit safe?", "snippet": "Generally yes"},
            ],
        }
        mock_client = self._make_mock_client(data)
        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search_enriched("shilajit benefits")

        assert len(result["paa"]) == 2
        assert result["paa"][0]["question"] == "What is shilajit?"
        assert result["paa"][1]["snippet"] == "Generally yes"

    @pytest.mark.asyncio
    async def test_search_enriched_parses_related(self):
        data = {
            "organic": [],
            "relatedSearches": [
                {"query": "shilajit side effects"},
                {"query": "shilajit dosage"},
            ],
        }
        mock_client = self._make_mock_client(data)
        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search_enriched("shilajit")

        assert len(result["related_searches"]) == 2
        assert result["related_searches"][0]["query"] == "shilajit side effects"

    @pytest.mark.asyncio
    async def test_search_enriched_missing_fields(self):
        """Response without PAA or related searches returns empty lists."""
        data = {"organic": [{"title": "Page", "link": "https://example.com", "snippet": "..."}]}
        mock_client = self._make_mock_client(data)
        svc = SERPService(api_key="fake_key")
        with patch("utils.serp_service.httpx.AsyncClient", return_value=mock_client):
            result = await svc.search_enriched("test")

        assert result["paa"] == []
        assert result["related_searches"] == []
        assert len(result["organic"]) == 1


# ── batch_search tests ──────────────────────────────────────────────────────

class TestBatchSearch:
    """Verify batch_search respects budget and concurrency."""

    @pytest.mark.asyncio
    async def test_batch_search_respects_budget(self):
        """10 queries with budget=3 should only make 3 API calls."""
        queries = [f"query_{i}" for i in range(10)]
        svc = SERPService(api_key="fake_key")

        call_count = 0
        original_search = svc.search_enriched

        async def mock_search(q, num_results=10):
            nonlocal call_count
            call_count += 1
            return {"organic": [], "paa": [], "related_searches": []}

        svc.search_enriched = mock_search
        results = await svc.batch_search(queries, query_budget=3)

        assert call_count == 3
        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_batch_search_concurrency(self):
        """Verify semaphore pattern — max_concurrent limits parallel calls."""
        queries = [f"query_{i}" for i in range(5)]
        svc = SERPService(api_key="fake_key")

        import asyncio
        max_concurrent_seen = 0
        current_concurrent = 0
        lock = asyncio.Lock()

        async def mock_search(q, num_results=10):
            nonlocal max_concurrent_seen, current_concurrent
            async with lock:
                current_concurrent += 1
                if current_concurrent > max_concurrent_seen:
                    max_concurrent_seen = current_concurrent
            await asyncio.sleep(0.01)  # simulate work
            async with lock:
                current_concurrent -= 1
            return {"organic": [], "paa": [], "related_searches": []}

        svc.search_enriched = mock_search
        await svc.batch_search(queries, max_concurrent=2, query_budget=50)

        assert max_concurrent_seen <= 2


@pytest.mark.asyncio
async def test_live_serp_returns_valid_results():
    """
    Task 1B.3: With a valid SERPER_API_KEY, search() returns real organic results.
    Remove the @pytest.mark.skip decorator once key is configured in .env.
    """
    svc = SERPService()
    results = await svc.search("blood sugar supplement india", num_results=5)

    assert isinstance(results, list), "Live SERP must return a list"
    assert len(results) > 0, "Live SERP must return at least one organic result"

    for i, item in enumerate(results):
        for key in ("title", "url", "snippet", "domain"):
            assert key in item, f"Result[{i}] missing key '{key}'"
        assert item["url"].startswith("http"), f"Result[{i}] url must be valid: {item['url']}"
        assert item["domain"], f"Result[{i}] domain must be non-empty"
        assert item["title"], f"Result[{i}] title must be non-empty"
