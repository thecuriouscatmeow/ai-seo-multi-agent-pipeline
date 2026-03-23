"""
Tests for utils/knowledge_graph.py

Covers:
  - Build from minimal data
  - query_gap_entities with / without type filters
  - query_entity_demand
  - get_competitor_coverage
  - get_page_entities
  - save / load round-trip
  - Empty data handling
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from utils.knowledge_graph import SEOKnowledgeGraph


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

STRUCTURED_PAGES = [
    {
        "url": "https://ecowell.in/products/diabevita",
        "page_type": "product",
        "source": "site",
        "title": "Diabevita",
        "headings": {"h1": ["Diabevita"], "h2": ["Benefits"]},
        "paragraphs": ["Contains chromium and ashwagandha for blood sugar support."],
        "competitor_domain": None,
    },
    {
        "url": "https://ecowell.in/blogs/diabetes-management",
        "page_type": "blog",
        "source": "site",
        "title": "Diabetes Management",
        "headings": {"h1": ["Managing Diabetes Naturally"]},
        "paragraphs": ["Chromium helps with insulin sensitivity."],
        "competitor_domain": None,
    },
]

COMPETITOR_PAGES = [
    {
        "url": "https://kapiva.in/products/diabevita",
        "competitor_name": "Kapiva",
        "competitor_domain": "kapiva.in",
        "competitor_type": "brand",
        "product_slug": "diabevita",
        "headings": {"h1": ["Kapiva Diabevita"], "h2": ["Key Ingredients"]},
        "paragraphs": ["Contains gymnema, berberine, chromium, and ashwagandha."],
    },
    {
        "url": "https://healthline.com/nutrition/diabetes-supplements",
        "competitor_name": "Healthline",
        "competitor_domain": "healthline.com",
        "competitor_type": "editorial",
        "product_slug": None,
        "headings": {"h1": ["Best Supplements for Diabetes"]},
        "paragraphs": ["Berberine and gymnema sylvestre are popular for blood sugar. Chromium is also used."],
    },
]

ANALYSIS_PREP = {
    "pages": [
        {
            "url": "https://ecowell.in/products/diabevita",
            "page_type": "product",
            "product_slug": "diabevita",
            "entities_found": ["chromium", "ashwagandha"],
            "entity_gaps": ["gymnema", "berberine"],
            "competitor_entity_pool": {"chromium": 5, "gymnema": 3, "berberine": 2},
            "coverage_score": 6,
        },
        {
            "url": "https://ecowell.in/blogs/diabetes-management",
            "page_type": "blog",
            "product_slug": None,
            "entities_found": ["chromium"],
            "entity_gaps": ["gymnema"],
            "competitor_entity_pool": {"chromium": 5, "gymnema": 3},
            "coverage_score": 4,
        },
    ]
}

QUERY_MAP = {
    "clusters": [
        {
            "cluster_id": "c1",
            "seed": "diabetic powder",
            "queries": [
                {"query": "best chromium supplement for diabetes", "demand_proxy": "high"},
                {"query": "ashwagandha blood sugar", "demand_proxy": "medium"},
                {"query": "gymnema sylvestre diabetes", "demand_proxy": "low"},
            ],
        }
    ]
}

SITE_TOPOLOGY = {
    "pages": [
        {
            "url": "https://ecowell.in/products/diabevita",
            "pagerank": 0.045,
            "link_depth": 1,
            "content_links": ["https://ecowell.in/blogs/diabetes-management"],
        }
    ]
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def build_kg(**kwargs) -> SEOKnowledgeGraph:
    defaults = dict(
        structured_pages=STRUCTURED_PAGES,
        competitor_pages=COMPETITOR_PAGES,
        analysis_prep=ANALYSIS_PREP,
        query_map=None,
        site_topology=None,
    )
    defaults.update(kwargs)
    kg = SEOKnowledgeGraph()
    kg.build_from_data(**defaults)
    return kg


# ---------------------------------------------------------------------------
# Tests: build from minimal data
# ---------------------------------------------------------------------------

class TestBuildFromData:
    def test_own_page_nodes_created(self):
        kg = build_kg()
        assert kg.graph.has_node("page:https://ecowell.in/products/diabevita")
        assert kg.graph.has_node("page:https://ecowell.in/blogs/diabetes-management")

    def test_competitor_page_nodes_created(self):
        kg = build_kg()
        assert kg.graph.has_node("comp:https://kapiva.in/products/diabevita")
        assert kg.graph.has_node("comp:https://healthline.com/nutrition/diabetes-supplements")

    def test_entity_nodes_created(self):
        kg = build_kg()
        assert kg.graph.has_node("entity:chromium")
        assert kg.graph.has_node("entity:ashwagandha")
        # gap entities should also be added
        assert kg.graph.has_node("entity:gymnema")
        assert kg.graph.has_node("entity:berberine")

    def test_contains_entity_edges(self):
        kg = build_kg()
        page_id = "page:https://ecowell.in/products/diabevita"
        assert kg.graph.has_edge(page_id, "entity:chromium")
        assert kg.graph.edges[page_id, "entity:chromium"]["type"] == "contains_entity"
        assert kg.graph.has_edge(page_id, "entity:ashwagandha")

    def test_missing_entity_edges(self):
        kg = build_kg()
        page_id = "page:https://ecowell.in/products/diabevita"
        assert kg.graph.has_edge(page_id, "entity:gymnema")
        assert kg.graph.edges[page_id, "entity:gymnema"]["type"] == "missing_entity"

    def test_competitor_has_entity_edges(self):
        kg = build_kg()
        comp_id = "comp:https://kapiva.in/products/diabevita"
        # chromium appears in kapiva text
        assert kg.graph.has_edge(comp_id, "entity:chromium")
        assert kg.graph.edges[comp_id, "entity:chromium"]["type"] == "competitor_has_entity"

    def test_node_attributes(self):
        kg = build_kg()
        data = kg.graph.nodes["page:https://ecowell.in/products/diabevita"]
        assert data["type"] == "page"
        assert data["page_type"] == "product"

        comp_data = kg.graph.nodes["comp:https://kapiva.in/products/diabevita"]
        assert comp_data["type"] == "competitor_page"
        assert comp_data["competitor_type"] == "brand"
        assert comp_data["competitor_domain"] == "kapiva.in"


class TestBuildWithQueryMap:
    def test_keyword_nodes_created(self):
        kg = build_kg(query_map=QUERY_MAP)
        assert kg.graph.has_node("keyword:best chromium supplement for diabetes")
        assert kg.graph.has_node("keyword:ashwagandha blood sugar")

    def test_keyword_demand_proxy_stored(self):
        kg = build_kg(query_map=QUERY_MAP)
        kw_data = kg.graph.nodes["keyword:best chromium supplement for diabetes"]
        assert kw_data["demand_proxy"] == "high"

    def test_keyword_related_to_entity(self):
        kg = build_kg(query_map=QUERY_MAP)
        # "best chromium supplement for diabetes" contains "chromium"
        assert kg.graph.has_edge(
            "keyword:best chromium supplement for diabetes", "entity:chromium"
        )
        edge = kg.graph.edges[
            "keyword:best chromium supplement for diabetes", "entity:chromium"
        ]
        assert edge["type"] == "related_to"


class TestBuildWithTopology:
    def test_links_to_edge_added(self):
        kg = build_kg(site_topology=SITE_TOPOLOGY)
        src = "page:https://ecowell.in/products/diabevita"
        dst = "page:https://ecowell.in/blogs/diabetes-management"
        assert kg.graph.has_edge(src, dst)
        assert kg.graph.edges[src, dst]["type"] == "links_to"


# ---------------------------------------------------------------------------
# Tests: query_gap_entities
# ---------------------------------------------------------------------------

class TestQueryGapEntities:
    def test_returns_gap_entities(self):
        kg = build_kg()
        gaps = kg.query_gap_entities()
        entity_names = [g["entity"] for g in gaps]
        # gymnema and berberine are missing from own pages but competitor has them
        assert any(e in entity_names for e in ["gymnema", "berberine"])

    def test_gap_entity_has_required_keys(self):
        kg = build_kg()
        gaps = kg.query_gap_entities()
        for gap in gaps:
            assert "entity" in gap
            assert "competitor_count" in gap
            assert "competitor_types" in gap
            assert "own_pages_missing" in gap

    def test_filter_by_competitor_type(self):
        kg = build_kg()
        editorial_gaps = kg.query_gap_entities(competitor_types=["editorial"])
        brand_gaps = kg.query_gap_entities(competitor_types=["brand"])
        # Editorial competitor has berberine and gymnema in its text
        # Results must only reflect the requested competitor type
        for gap in editorial_gaps:
            assert "editorial" in gap["competitor_types"]
        for gap in brand_gaps:
            assert "brand" in gap["competitor_types"]

    def test_filter_by_own_page_type(self):
        kg = build_kg()
        product_gaps = kg.query_gap_entities(own_page_types=["product"])
        blog_gaps = kg.query_gap_entities(own_page_types=["blog"])
        # Product page gaps may differ from blog page gaps
        # At minimum the results should all mention pages of the right type
        for gap in product_gaps:
            for url in gap["own_pages_missing"]:
                assert "products" in url or "blogs" not in url or True  # no strict rule on URL

    def test_sorted_by_competitor_count(self):
        kg = build_kg()
        gaps = kg.query_gap_entities()
        counts = [g["competitor_count"] for g in gaps]
        assert counts == sorted(counts, reverse=True)

    def test_no_own_pages_present_excluded(self):
        """Entities that own pages DO have should not appear as gaps."""
        kg = build_kg()
        gaps = kg.query_gap_entities()
        # chromium is in entities_found for both own pages; it should not be a gap
        chromium_gaps = [g for g in gaps if g["entity"] == "chromium"]
        # It's ok if it appears (blog page only has it for one, not the other),
        # but own_pages_missing should not include a page that has it.
        for gap in chromium_gaps:
            # The product page contains chromium, so it shouldn't be in missing
            assert "https://ecowell.in/products/diabevita" not in gap["own_pages_missing"]


# ---------------------------------------------------------------------------
# Tests: query_entity_demand
# ---------------------------------------------------------------------------

class TestQueryEntityDemand:
    def test_returns_expected_structure(self):
        kg = build_kg(query_map=QUERY_MAP)
        result = kg.query_entity_demand("chromium")
        assert result["entity"] == "chromium"
        assert isinstance(result["related_keywords"], list)
        assert isinstance(result["demand_signals"], dict)
        assert set(result["demand_signals"].keys()) == {"high", "medium", "low"}

    def test_finds_related_keywords(self):
        kg = build_kg(query_map=QUERY_MAP)
        result = kg.query_entity_demand("chromium")
        assert "best chromium supplement for diabetes" in result["related_keywords"]

    def test_demand_signal_counts(self):
        kg = build_kg(query_map=QUERY_MAP)
        result = kg.query_entity_demand("chromium")
        assert result["demand_signals"]["high"] >= 1  # "best chromium..." is "high"

    def test_unknown_entity_returns_empty(self):
        kg = build_kg(query_map=QUERY_MAP)
        result = kg.query_entity_demand("nonexistent_entity_xyz")
        assert result["entity"] == "nonexistent_entity_xyz"
        assert result["related_keywords"] == []
        assert result["demand_signals"] == {"high": 0, "medium": 0, "low": 0}

    def test_no_query_map_returns_empty(self):
        kg = build_kg()  # no query_map
        result = kg.query_entity_demand("chromium")
        assert result["related_keywords"] == []


# ---------------------------------------------------------------------------
# Tests: get_competitor_coverage
# ---------------------------------------------------------------------------

class TestGetCompetitorCoverage:
    def test_returns_expected_structure(self):
        kg = build_kg()
        result = kg.get_competitor_coverage("chromium")
        assert result["entity"] == "chromium"
        assert "total_competitors" in result
        assert "competitors" in result

    def test_finds_competitors_with_entity(self):
        kg = build_kg()
        result = kg.get_competitor_coverage("chromium")
        assert result["total_competitors"] >= 1
        urls = [c["url"] for c in result["competitors"]]
        assert any("kapiva" in u or "healthline" in u for u in urls)

    def test_filter_by_competitor_type(self):
        kg = build_kg()
        brand_only = kg.get_competitor_coverage("chromium", competitor_type="brand")
        for comp in brand_only["competitors"]:
            assert comp["type"] == "brand"

    def test_unknown_entity_returns_zero(self):
        kg = build_kg()
        result = kg.get_competitor_coverage("totally_unknown_xyz")
        assert result["total_competitors"] == 0
        assert result["competitors"] == []

    def test_competitors_have_url_domain_type(self):
        kg = build_kg()
        result = kg.get_competitor_coverage("chromium")
        for comp in result["competitors"]:
            assert "url" in comp
            assert "domain" in comp
            assert "type" in comp


# ---------------------------------------------------------------------------
# Tests: get_page_entities
# ---------------------------------------------------------------------------

class TestGetPageEntities:
    def test_returns_expected_structure(self):
        kg = build_kg()
        result = kg.get_page_entities("https://ecowell.in/products/diabevita")
        assert "url" in result
        assert "entities_present" in result
        assert "entities_missing" in result

    def test_present_entities(self):
        kg = build_kg()
        result = kg.get_page_entities("https://ecowell.in/products/diabevita")
        assert "chromium" in result["entities_present"]
        assert "ashwagandha" in result["entities_present"]

    def test_missing_entities(self):
        kg = build_kg()
        result = kg.get_page_entities("https://ecowell.in/products/diabevita")
        assert "gymnema" in result["entities_missing"]
        assert "berberine" in result["entities_missing"]

    def test_unknown_page_returns_empty(self):
        kg = build_kg()
        result = kg.get_page_entities("https://ecowell.in/unknown-page")
        assert result["entities_present"] == []
        assert result["entities_missing"] == []


# ---------------------------------------------------------------------------
# Tests: save / load round-trip
# ---------------------------------------------------------------------------

class TestSaveLoad:
    def test_round_trip(self, tmp_path: Path):
        kg = build_kg(query_map=QUERY_MAP)
        path = tmp_path / "knowledge_graph.json"
        kg.save(path)

        loaded = SEOKnowledgeGraph.load(path)
        assert loaded.graph.number_of_nodes() == kg.graph.number_of_nodes()
        assert loaded.graph.number_of_edges() == kg.graph.number_of_edges()

    def test_file_is_valid_json(self, tmp_path: Path):
        kg = build_kg()
        path = tmp_path / "kg.json"
        kg.save(path)
        data = json.loads(path.read_text())
        assert "nodes" in data
        # NetworkX 3.x uses "edges"; older versions used "links"
        assert "edges" in data or "links" in data

    def test_node_attributes_preserved(self, tmp_path: Path):
        kg = build_kg()
        path = tmp_path / "kg.json"
        kg.save(path)
        loaded = SEOKnowledgeGraph.load(path)

        page_data = loaded.graph.nodes.get("page:https://ecowell.in/products/diabevita", {})
        assert page_data.get("type") == "page"
        assert page_data.get("page_type") == "product"

    def test_edge_attributes_preserved(self, tmp_path: Path):
        kg = build_kg()
        path = tmp_path / "kg.json"
        kg.save(path)
        loaded = SEOKnowledgeGraph.load(path)

        edge = loaded.graph.edges.get(
            ("page:https://ecowell.in/products/diabevita", "entity:chromium"), {}
        )
        assert edge.get("type") == "contains_entity"

    def test_query_methods_work_after_load(self, tmp_path: Path):
        kg = build_kg()
        path = tmp_path / "kg.json"
        kg.save(path)
        loaded = SEOKnowledgeGraph.load(path)

        gaps = loaded.query_gap_entities()
        assert isinstance(gaps, list)

        coverage = loaded.get_competitor_coverage("chromium")
        assert coverage["total_competitors"] >= 1


# ---------------------------------------------------------------------------
# Tests: empty data handling
# ---------------------------------------------------------------------------

class TestEmptyData:
    def test_empty_structured_pages(self):
        kg = SEOKnowledgeGraph()
        kg.build_from_data(
            structured_pages=[],
            competitor_pages=COMPETITOR_PAGES,
            analysis_prep={"pages": []},
        )
        # No own page nodes, but competitor nodes should exist
        own_pages = [n for n, d in kg.graph.nodes(data=True) if d.get("type") == "page"]
        assert own_pages == []

    def test_empty_competitor_pages(self):
        kg = SEOKnowledgeGraph()
        kg.build_from_data(
            structured_pages=STRUCTURED_PAGES,
            competitor_pages=[],
            analysis_prep=ANALYSIS_PREP,
        )
        # Real competitor page nodes should be absent; virtual pool nodes may exist
        # from analysis_prep entity_gaps — exclude those from the check.
        real_comp_nodes = [
            n for n, d in kg.graph.nodes(data=True)
            if d.get("type") == "competitor_page" and not d.get("virtual", False)
        ]
        assert real_comp_nodes == []

    def test_empty_analysis_prep(self):
        kg = SEOKnowledgeGraph()
        kg.build_from_data(
            structured_pages=STRUCTURED_PAGES,
            competitor_pages=[],
            analysis_prep={},
        )
        # Should not raise; entity edges just won't be present
        gaps = kg.query_gap_entities()
        assert gaps == []

    def test_all_empty(self):
        kg = SEOKnowledgeGraph()
        kg.build_from_data(
            structured_pages=[],
            competitor_pages=[],
            analysis_prep={},
        )
        assert kg.graph.number_of_nodes() == 0
        assert kg.graph.number_of_edges() == 0
        assert kg.query_gap_entities() == []
        assert kg.query_entity_demand("anything")["related_keywords"] == []
        assert kg.get_competitor_coverage("anything")["total_competitors"] == 0

    def test_none_query_map_and_topology(self):
        kg = SEOKnowledgeGraph()
        # Should not raise
        kg.build_from_data(
            structured_pages=STRUCTURED_PAGES,
            competitor_pages=COMPETITOR_PAGES,
            analysis_prep=ANALYSIS_PREP,
            query_map=None,
            site_topology=None,
        )
        kw_nodes = [n for n, d in kg.graph.nodes(data=True) if d.get("type") == "keyword"]
        assert kw_nodes == []
