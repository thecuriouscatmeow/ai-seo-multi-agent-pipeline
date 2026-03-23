"""
Test PAA enrichment in QueryIntelligenceAgent
=============================================
Covers:
  - build_question_graph(): PAA → parent/children graph structure
  - _fetch_paa_data(): returns {} when SERPER_API_KEY absent (no crash)
  - run(): question_graph in output is a list; empty when no API key

Run:
    python -m pytest agents/tests/test_paa_enrichment.py -v
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agents.query_intelligence_agent import QueryIntelligenceAgent


# ── build_question_graph() ────────────────────────────────────────────────────

class TestBuildQuestionGraph:
    def test_basic_paa_structure(self):
        paa = [{"parent_query": "how to control blood sugar", "questions": ["What foods lower blood sugar?", "Is berberine safe?"]}]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert len(graph) == 1
        assert graph[0]["parent"] == "how to control blood sugar"
        assert "What foods lower blood sugar?" in graph[0]["children"]

    def test_paa_questions_as_dicts_with_question_key(self):
        # SERPService returns paa as {"question": str, "snippet": str} dicts
        paa = [{
            "parent_query": "berberine benefits",
            "questions": [
                {"question": "Does berberine lower HbA1c?", "snippet": "Yes..."},
                {"question": "What is the dose?", "snippet": "500mg..."},
            ]
        }]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert graph[0]["children"] == ["Does berberine lower HbA1c?", "What is the dose?"]

    def test_mixed_str_and_dict_questions(self):
        paa = [{"parent_query": "blood sugar", "questions": ["How to test?", {"question": "When to check?", "snippet": "..."}]}]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert "How to test?" in graph[0]["children"]
        assert "When to check?" in graph[0]["children"]

    def test_empty_parent_skipped(self):
        paa = [{"parent_query": "", "questions": ["Some question?"]}]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert graph == []

    def test_empty_questions_skipped(self):
        paa = [{"parent_query": "test query", "questions": []}]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert graph == []

    def test_empty_input_returns_empty_list(self):
        assert QueryIntelligenceAgent.build_question_graph([]) == []

    def test_multiple_parents_produce_multiple_nodes(self):
        paa = [
            {"parent_query": "query A", "questions": ["Q1?"]},
            {"parent_query": "query B", "questions": ["Q2?", "Q3?"]},
        ]
        graph = QueryIntelligenceAgent.build_question_graph(paa)
        assert len(graph) == 2
        parents = {node["parent"] for node in graph}
        assert "query A" in parents
        assert "query B" in parents


# ── _fetch_paa_data() ─────────────────────────────────────────────────────────

class TestFetchPAAData:
    def _make_agent(self, tmp_path: Path) -> QueryIntelligenceAgent:
        (tmp_path / ".seo-memory").mkdir()
        config = {
            "output": {
                "memory_dir": str(tmp_path / ".seo-memory"),
                "context_dir": str(tmp_path / ".seo-context"),
            },
            "site": {"products": []},
            "query_intelligence": {"query_budget": 5},
        }
        return QueryIntelligenceAgent(config)

    def test_returns_empty_dict_when_no_api_key(self, tmp_path: Path):
        agent = self._make_agent(tmp_path)
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SERPER_API_KEY", None)
            result = agent._fetch_paa_data(["blood sugar control"])
        assert result == {}

    def test_does_not_crash_when_no_api_key(self, tmp_path: Path):
        agent = self._make_agent(tmp_path)
        env = {k: v for k, v in os.environ.items() if k != "SERPER_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            result = agent._fetch_paa_data(["some query"])
        assert isinstance(result, dict)

    def test_respects_budget_cap(self, tmp_path: Path):
        agent = self._make_agent(tmp_path)

        batch_called_with: list = []

        async def mock_batch_search(queries, query_budget=50, max_concurrent=5):
            batch_called_with.extend(queries)
            return [{"paa": [{"question": "Q?", "snippet": ""}]} for _ in queries]

        with patch.dict(os.environ, {"SERPER_API_KEY": "fake-key"}):
            with patch("utils.serp_service.SERPService.batch_search", side_effect=mock_batch_search):
                agent._fetch_paa_data(["q1", "q2", "q3", "q4", "q5", "q6"], budget=3)

        # Only the first 3 queries should have been sent (budget cap)
        assert len(batch_called_with) == 3

    def test_returns_only_queries_with_paa(self, tmp_path: Path):
        agent = self._make_agent(tmp_path)

        async def mock_batch_search(queries, query_budget=50, max_concurrent=5):
            # Return PAA for first query only
            return [
                {"paa": [{"question": "What is berberine?", "snippet": ""}]},
                {"paa": []},  # second query has no PAA
            ]

        with patch.dict(os.environ, {"SERPER_API_KEY": "fake-key"}):
            with patch("utils.serp_service.SERPService.batch_search", side_effect=mock_batch_search):
                result = agent._fetch_paa_data(["berberine", "no-paa-query"])

        assert "berberine" in result
        assert "no-paa-query" not in result


# ── run() — question_graph in output ─────────────────────────────────────────

class TestRunQuestionGraph:
    @pytest.fixture
    def setup_dirs(self, tmp_path: Path):
        mem = tmp_path / ".seo-memory"
        mem.mkdir()
        ctx = tmp_path / ".seo-context" / "diabevita"
        ctx.mkdir(parents=True)

        kw = {"tier1": [{"keyword": "blood sugar control", "vol_india": 1200}]}
        (ctx / "diabevita_keywords.json").write_text(json.dumps(kw))
        (ctx / "diabevita_keyword_clusters.json").write_text("{}")
        return mem

    def _config(self, tmp_path: Path) -> dict:
        return {
            "output": {
                "memory_dir": str(tmp_path / ".seo-memory"),
                "context_dir": str(tmp_path / ".seo-context"),
            },
            "site": {"products": [{"slug": "diabevita"}]},
            "query_intelligence": {"query_budget": 5},
        }

    def test_question_graph_is_list_without_api_key(self, setup_dirs, tmp_path):
        env = {k: v for k, v in os.environ.items() if k != "SERPER_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            agent = QueryIntelligenceAgent(self._config(tmp_path))
            result = agent.run()

        assert isinstance(result["question_graph"], list)

    def test_question_graph_empty_without_api_key(self, setup_dirs, tmp_path):
        env = {k: v for k, v in os.environ.items() if k != "SERPER_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            agent = QueryIntelligenceAgent(self._config(tmp_path))
            result = agent.run()

        assert result["question_graph"] == []

    def test_question_graph_populated_with_mock_paa(self, setup_dirs, tmp_path):
        async def mock_batch_search(queries, query_budget=50, max_concurrent=5):
            return [{"paa": [{"question": "How to lower blood sugar?", "snippet": ""}]} for _ in queries]

        with patch.dict(os.environ, {"SERPER_API_KEY": "fake-key"}):
            with patch("utils.serp_service.SERPService.batch_search", side_effect=mock_batch_search):
                agent = QueryIntelligenceAgent(self._config(tmp_path))
                result = agent.run()

        assert len(result["question_graph"]) > 0
        node = result["question_graph"][0]
        assert "parent" in node
        assert "children" in node
        assert isinstance(node["children"], list)

    def test_question_graph_in_saved_file(self, setup_dirs, tmp_path):
        env = {k: v for k, v in os.environ.items() if k != "SERPER_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            agent = QueryIntelligenceAgent(self._config(tmp_path))
            agent.run()

        data = json.loads((tmp_path / ".seo-memory" / "query_map.json").read_text())
        assert "question_graph" in data
        assert isinstance(data["question_graph"], list)
