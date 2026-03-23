"""
Knowledge Graph — Lightweight NetworkX graph connecting SEO entities.

Provides a queryable layer linking pages, competitor pages, entities, and keywords.
Does NOT replace existing JSON files — it's an overlay for cross-signal queries.
"""
from __future__ import annotations

import json
import networkx as nx
from pathlib import Path
from typing import Any


class SEOKnowledgeGraph:
    """
    Nodes:
      - page:{url}           type="page"
      - comp:{url}           type="competitor_page"  attrs: competitor_type, competitor_domain
      - entity:{name}        type="entity"
      - keyword:{term}       type="keyword"          attrs: demand_proxy

    Edges:
      - page → entity:       type="contains_entity"
      - page → entity:       type="missing_entity"    (gap: competitor has, own page doesn't)
      - comp → entity:       type="competitor_has_entity"
      - page → keyword:      type="ranks_for"
      - page → page:         type="links_to"          (from topology)
      - keyword → entity:    type="related_to"        (keyword contains entity term)
    """

    def __init__(self) -> None:
        self.graph = nx.DiGraph()

    # ── Node ID helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _page_id(url: str) -> str:
        return f"page:{url}"

    @staticmethod
    def _comp_id(url: str) -> str:
        return f"comp:{url}"

    @staticmethod
    def _entity_id(name: str) -> str:
        return f"entity:{name.lower()}"

    @staticmethod
    def _keyword_id(term: str) -> str:
        return f"keyword:{term.lower()}"

    # ── Build ────────────────────────────────────────────────────────────────

    def build_from_data(
        self,
        structured_pages: list[dict],
        competitor_pages: list[dict],
        analysis_prep: dict,
        query_map: dict | None = None,
        site_topology: dict | None = None,
    ) -> "SEOKnowledgeGraph":
        """
        Build the graph from all available data sources.

        Args:
            structured_pages: Ecowell pages from structured_pages.json (source="site" only)
            competitor_pages: All competitor pages from competitor_cache.json
            analysis_prep: Full analysis_prep.json dict
            query_map: Optional query_map.json dict (Phase 10 output)
            site_topology: Optional site_topology.json dict (Phase C output)

        Returns self for chaining.
        """
        # Index analysis_prep pages by URL for fast lookup
        prep_by_url: dict[str, dict] = {}
        for p in (analysis_prep.get("pages") or []):
            url = p.get("url", "")
            if url:
                prep_by_url[url] = p

        # 1. Own page nodes + their entities from analysis_prep
        for page in structured_pages:
            url = page.get("url", "")
            if not url:
                continue
            page_id = self._page_id(url)
            self.graph.add_node(
                page_id,
                type="page",
                page_type=page.get("page_type", ""),
                url=url,
            )

            prep = prep_by_url.get(url, {})

            # contains_entity edges
            for entity in (prep.get("entities_found") or []):
                ent_id = self._entity_id(entity)
                if not self.graph.has_node(ent_id):
                    self.graph.add_node(ent_id, type="entity", name=entity.lower())
                self.graph.add_edge(page_id, ent_id, type="contains_entity")

            # missing_entity edges (gap entities from analysis_prep)
            # Also create a virtual competitor presence node for each gap entity
            # derived from competitor_entity_pool, so query_gap_entities can surface them
            # even when the entity term isn't in the global ENTITY_VOCABULARY.
            competitor_pool = prep.get("competitor_entity_pool") or {}
            for entity in (prep.get("entity_gaps") or []):
                ent_id = self._entity_id(entity)
                if not self.graph.has_node(ent_id):
                    self.graph.add_node(ent_id, type="entity", name=entity.lower())
                self.graph.add_edge(page_id, ent_id, type="missing_entity")
                # Synthesise competitor coverage from the pool count so the entity
                # is queryable via query_gap_entities without needing a live crawl hit.
                pool_count = competitor_pool.get(entity, 0)
                if pool_count > 0:
                    virtual_comp_id = f"comp:__pool__{entity.lower()}"
                    if not self.graph.has_node(virtual_comp_id):
                        self.graph.add_node(
                            virtual_comp_id,
                            type="competitor_page",
                            url=virtual_comp_id,
                            competitor_type="pool",
                            competitor_domain="__pool__",
                            virtual=True,
                            pool_count=pool_count,
                        )
                    self.graph.add_edge(virtual_comp_id, ent_id, type="competitor_has_entity")

        # 2. Competitor page nodes + their entities via extract_entities
        from utils.extractors import extract_entities, ENTITY_VOCABULARY

        for page in competitor_pages:
            url = page.get("url", "")
            if not url:
                continue
            comp_id = self._comp_id(url)
            self.graph.add_node(
                comp_id,
                type="competitor_page",
                url=url,
                competitor_type=page.get("competitor_type", ""),
                competitor_domain=page.get("competitor_domain", ""),
            )

            # Build text from page content
            text = " ".join(page.get("paragraphs") or [])
            headings = page.get("headings", {})
            if isinstance(headings, dict):
                for h_level in headings.values():
                    if isinstance(h_level, list):
                        text += " " + " ".join(h for h in h_level if isinstance(h, str))
            elif isinstance(headings, list):
                for h in headings:
                    if isinstance(h, str):
                        text += " " + h
                    elif isinstance(h, dict):
                        text += " " + h.get("text", "") + " " + h.get("content", "")

            entities = extract_entities(text, ENTITY_VOCABULARY)
            for entity in entities:
                ent_id = self._entity_id(entity)
                if not self.graph.has_node(ent_id):
                    self.graph.add_node(ent_id, type="entity", name=entity.lower())
                self.graph.add_edge(comp_id, ent_id, type="competitor_has_entity")

        # 3. Keyword nodes from query_map (if available)
        if query_map:
            for cluster in (query_map.get("clusters") or []):
                for q in (cluster.get("queries") or []):
                    term = q.get("query", "")
                    if not term:
                        continue
                    kw_id = self._keyword_id(term)
                    if not self.graph.has_node(kw_id):
                        self.graph.add_node(
                            kw_id,
                            type="keyword",
                            term=term.lower(),
                            demand_proxy=q.get("demand_proxy", ""),
                        )
                    # Link keyword → entity if entity term appears in keyword
                    term_lower = term.lower()
                    for node_id, data in list(self.graph.nodes(data=True)):
                        if data.get("type") == "entity":
                            entity_name = data.get("name", "")
                            if entity_name and entity_name in term_lower:
                                self.graph.add_edge(kw_id, node_id, type="related_to")

                    # Link own pages to keyword (ranks_for) — attach to pages that
                    # contain entities related to this cluster's seed
                    seed = cluster.get("seed", "")
                    if seed:
                        for node_id, data in list(self.graph.nodes(data=True)):
                            if data.get("type") == "page":
                                page_url = data.get("url", "")
                                prep = prep_by_url.get(page_url, {})
                                found = [e.lower() for e in (prep.get("entities_found") or [])]
                                if any(e in seed.lower() for e in found):
                                    self.graph.add_edge(node_id, kw_id, type="ranks_for")

        # 4. Link edges from site_topology (if available)
        if site_topology:
            topo_pages = site_topology if isinstance(site_topology, list) else site_topology.get("pages", [])
            # Build a set of known own-page URLs for validation
            own_urls = {p.get("url", "") for p in structured_pages}
            for topo_page in topo_pages:
                src_url = topo_page.get("url", "")
                src_id = self._page_id(src_url)
                if not self.graph.has_node(src_id):
                    continue
                for link in (topo_page.get("content_links") or topo_page.get("outgoing_links") or []):
                    dest_url = link if isinstance(link, str) else link.get("destination_url", "")
                    dest_id = self._page_id(dest_url)
                    if dest_url and self.graph.has_node(dest_id):
                        self.graph.add_edge(src_id, dest_id, type="links_to")

        return self

    # ── Query methods ────────────────────────────────────────────────────────

    def query_gap_entities(
        self,
        competitor_types: list[str] | None = None,
        own_page_types: list[str] | None = None,
    ) -> list[dict]:
        """
        Find entities present in competitor pages but missing from own pages.

        Args:
            competitor_types: Filter competitors (e.g., ["editorial"]). None = all.
            own_page_types: Filter own pages (e.g., ["product"]). None = all.

        Returns list of:
        {
            "entity": str,
            "competitor_count": int,      # how many competitor pages have it
            "competitor_types": list[str], # which types of competitors have it
            "own_pages_missing": list[str] # own page URLs that don't have it
        }
        """
        G = self.graph

        # Collect own pages (optionally filtered by page_type)
        own_page_ids: set[str] = set()
        for node_id, data in G.nodes(data=True):
            if data.get("type") == "page":
                if own_page_types is None or data.get("page_type", "") in own_page_types:
                    own_page_ids.add(node_id)

        # For each entity: find competitor pages that have it + own pages missing it
        results: list[dict] = []
        for ent_id, ent_data in G.nodes(data=True):
            if ent_data.get("type") != "entity":
                continue

            entity_name = ent_data.get("name", ent_id.replace("entity:", ""))

            # Competitor pages with this entity
            comp_sources: list[dict] = []
            for pred_id in G.predecessors(ent_id):
                edge_data = G.edges[pred_id, ent_id]
                if edge_data.get("type") != "competitor_has_entity":
                    continue
                pred_data = G.nodes[pred_id]
                if pred_data.get("type") != "competitor_page":
                    continue
                comp_type = pred_data.get("competitor_type", "")
                if competitor_types is not None and comp_type not in competitor_types:
                    continue
                comp_sources.append({
                    "url": pred_data.get("url", pred_id),
                    "type": comp_type,
                })

            if not comp_sources:
                continue

            # Own pages that are MISSING this entity
            own_pages_missing: list[str] = []
            for page_id in own_page_ids:
                # Page has a contains_entity edge → entity is present
                has_entity = (
                    G.has_edge(page_id, ent_id)
                    and G.edges[page_id, ent_id].get("type") == "contains_entity"
                )
                if not has_entity:
                    own_pages_missing.append(G.nodes[page_id].get("url", page_id))

            if not own_pages_missing:
                continue

            results.append({
                "entity": entity_name,
                "competitor_count": len(comp_sources),
                "competitor_types": sorted({s["type"] for s in comp_sources}),
                "own_pages_missing": own_pages_missing,
            })

        # Sort by competitor_count descending
        results.sort(key=lambda r: r["competitor_count"], reverse=True)
        return results

    def query_entity_demand(self, entity_name: str) -> dict:
        """
        Get keyword demand signals for an entity.

        Returns:
        {
            "entity": str,
            "related_keywords": list[str],
            "demand_signals": {"high": int, "medium": int, "low": int}
        }
        """
        ent_id = self._entity_id(entity_name)
        demand_signals: dict[str, int] = {"high": 0, "medium": 0, "low": 0}
        related_keywords: list[str] = []

        if not self.graph.has_node(ent_id):
            return {
                "entity": entity_name,
                "related_keywords": [],
                "demand_signals": demand_signals,
            }

        # Keywords that have a related_to edge to this entity
        for pred_id in self.graph.predecessors(ent_id):
            edge_data = self.graph.edges[pred_id, ent_id]
            if edge_data.get("type") != "related_to":
                continue
            pred_data = self.graph.nodes[pred_id]
            if pred_data.get("type") != "keyword":
                continue
            term = pred_data.get("term", pred_id.replace("keyword:", ""))
            related_keywords.append(term)
            proxy = pred_data.get("demand_proxy", "").lower()
            if proxy in demand_signals:
                demand_signals[proxy] += 1

        return {
            "entity": entity_name,
            "related_keywords": related_keywords,
            "demand_signals": demand_signals,
        }

    def get_competitor_coverage(
        self, entity_name: str, competitor_type: str | None = None
    ) -> dict:
        """
        Get which competitors cover a specific entity.

        Returns:
        {
            "entity": str,
            "total_competitors": int,
            "competitors": [{"url": str, "domain": str, "type": str}]
        }
        """
        ent_id = self._entity_id(entity_name)
        competitors: list[dict] = []

        if self.graph.has_node(ent_id):
            for pred_id in self.graph.predecessors(ent_id):
                edge_data = self.graph.edges[pred_id, ent_id]
                if edge_data.get("type") != "competitor_has_entity":
                    continue
                pred_data = self.graph.nodes[pred_id]
                if pred_data.get("type") != "competitor_page":
                    continue
                comp_type = pred_data.get("competitor_type", "")
                if competitor_type is not None and comp_type != competitor_type:
                    continue
                competitors.append({
                    "url": pred_data.get("url", pred_id),
                    "domain": pred_data.get("competitor_domain", ""),
                    "type": comp_type,
                })

        return {
            "entity": entity_name,
            "total_competitors": len(competitors),
            "competitors": competitors,
        }

    def get_page_entities(self, page_url: str) -> dict:
        """Get all entities for a page (present + missing)."""
        page_id = self._page_id(page_url)
        present: list[str] = []
        missing: list[str] = []

        if not self.graph.has_node(page_id):
            return {"url": page_url, "entities_present": [], "entities_missing": []}

        for succ_id in self.graph.successors(page_id):
            edge_data = self.graph.edges[page_id, succ_id]
            succ_data = self.graph.nodes[succ_id]
            if succ_data.get("type") != "entity":
                continue
            name = succ_data.get("name", succ_id.replace("entity:", ""))
            edge_type = edge_data.get("type", "")
            if edge_type == "contains_entity":
                present.append(name)
            elif edge_type == "missing_entity":
                missing.append(name)

        return {
            "url": page_url,
            "entities_present": present,
            "entities_missing": missing,
        }

    # ── Persistence ──────────────────────────────────────────────────────────

    def save(self, path: str | Path) -> None:
        """Save graph to JSON via nx.node_link_data()."""
        data = nx.node_link_data(self.graph)
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False))

    @classmethod
    def load(cls, path: str | Path) -> "SEOKnowledgeGraph":
        """Load graph from JSON."""
        kg = cls()
        data = json.loads(Path(path).read_text())
        kg.graph = nx.node_link_graph(data)
        return kg
