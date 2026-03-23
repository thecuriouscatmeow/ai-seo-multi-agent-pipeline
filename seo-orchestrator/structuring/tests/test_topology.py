"""
Tests for structuring/topology.py

Covers:
- Nav link identification with various thresholds
- Content graph excludes nav links
- PageRank computation
- Orphan detection (homepage not orphan, disconnected page is orphan)
- Link depth (BFS from homepage)
- Silo detection
- Collection-to-product mapping
- Edge cases: single page, no internal links, all links are nav
"""
import pytest
import networkx as nx

from structuring.topology import (
    build_site_topology,
    _identify_nav_links,
    _build_content_graph,
    _compute_metrics,
    _infer_page_type,
    _get_silo_name,
)


# ── Fixtures ─────────────────────────────────────────────────────────────────

BASE_URL = "https://www.example.com"

HOME = "https://www.example.com/"
PRODUCT_A = "https://www.example.com/products/alpha"
PRODUCT_B = "https://www.example.com/products/beta"
COLLECTION = "https://www.example.com/collections/all"
BLOG_POST = "https://www.example.com/blogs/news/post-1"
ABOUT = "https://www.example.com/pages/about"

NAV_TARGETS = [HOME, COLLECTION, ABOUT]  # appear on every page


def _make_pages(specs: list[dict]) -> list[dict]:
    """Build minimal page dicts from specs."""
    pages = []
    for spec in specs:
        pages.append({
            "url": spec["url"],
            "internal_links": [
                {"anchor_text": t, "destination_url": d}
                for t, d in spec.get("links", [])
            ],
        })
    return pages


def _make_config(base_url: str = BASE_URL) -> dict:
    return {"site": {"base_url": base_url}}


def _full_pages() -> list[dict]:
    """
    7-page site:
      - Home links to Product A, Product B, Collection
      - Product A links to Product B (cross-link)
      - Product B links to Product A (cross-link)
      - Collection links to Product A, Product B
      - Blog post has no non-nav links (potential orphan)
      - About has no non-nav links (potential orphan)
      - All pages share nav links to Home, Collection, About
    """
    nav = [(d, d) for d in NAV_TARGETS]
    return _make_pages([
        {"url": HOME,        "links": nav + [("", PRODUCT_A), ("", PRODUCT_B), ("", COLLECTION)]},
        {"url": PRODUCT_A,   "links": nav + [("", PRODUCT_B)]},
        {"url": PRODUCT_B,   "links": nav + [("", PRODUCT_A)]},
        {"url": COLLECTION,  "links": nav + [("", PRODUCT_A), ("", PRODUCT_B)]},
        {"url": BLOG_POST,   "links": nav},
        {"url": ABOUT,       "links": nav},
    ])


# ── Nav link identification ───────────────────────────────────────────────────

class TestIdentifyNavLinks:
    def test_high_frequency_urls_detected(self):
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.8)
        # NAV_TARGETS appear on all 6 pages → should all be identified as nav
        for url in NAV_TARGETS:
            assert url in nav, f"{url} should be a nav link"

    def test_low_frequency_urls_not_nav(self):
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.8)
        # PRODUCT_A appears only on 4/6 pages (Home, ProdB, Collection, About) — actually let's verify
        # Home → ProdA, ProdB → ProdA, Collection → ProdA: 3 pages link to ProdA
        # 3/6 = 0.5 < 0.8 → not a nav link
        assert PRODUCT_A not in nav
        assert PRODUCT_B not in nav
        assert BLOG_POST not in nav

    def test_threshold_zero_catches_all_linked(self):
        """threshold=0 → every destination is nav."""
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.0)
        all_dests = {
            lk["destination_url"]
            for p in pages
            for lk in p.get("internal_links", [])
        }
        assert nav == all_dests

    def test_threshold_one_catches_nothing(self):
        """threshold=1.0 → links must appear on >100% of pages (impossible)."""
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=1.0)
        assert nav == set()

    def test_empty_pages(self):
        assert _identify_nav_links([], threshold=0.8) == set()

    def test_no_links(self):
        pages = _make_pages([{"url": HOME}, {"url": PRODUCT_A}])
        assert _identify_nav_links(pages, threshold=0.8) == set()

    def test_exact_threshold_boundary(self):
        """A link on exactly threshold% of pages is NOT included (must be strictly >)."""
        # 5 pages, threshold=0.8 → need count > 4, i.e. count >= 5
        pages = _make_pages([
            {"url": f"https://example.com/p{i}", "links": [("", PRODUCT_A)]}
            for i in range(4)
        ] + [{"url": "https://example.com/p4"}])  # p4 does NOT link to PRODUCT_A
        # 4/5 = 0.8 exactly — should NOT be nav (strict >)
        nav = _identify_nav_links(pages, threshold=0.8)
        assert PRODUCT_A not in nav

    def test_deduplicates_per_page(self):
        """Multiple links to same dest on one page count as one vote."""
        pages = _make_pages([
            {
                "url": HOME,
                "links": [("nav", PRODUCT_A), ("footer", PRODUCT_A), ("body", PRODUCT_A)]
            },
            {"url": PRODUCT_B},  # does not link to PRODUCT_A
        ])
        # 1/2 = 0.5 pages → not nav at threshold=0.8
        nav = _identify_nav_links(pages, threshold=0.8)
        assert PRODUCT_A not in nav


# ── Content graph construction ────────────────────────────────────────────────

class TestBuildContentGraph:
    def test_all_pages_are_nodes(self):
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.8)
        G = _build_content_graph(pages, nav)
        for page in pages:
            assert page["url"] in G.nodes()

    def test_nav_links_excluded_as_edges(self):
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.8)
        G = _build_content_graph(pages, nav)
        # No edge should point to a nav link destination
        for _, dest in G.edges():
            assert dest not in nav

    def test_content_links_included(self):
        pages = _full_pages()
        nav = _identify_nav_links(pages, threshold=0.8)
        G = _build_content_graph(pages, nav)
        # Home → Product A should be a content edge
        assert G.has_edge(HOME, PRODUCT_A)
        assert G.has_edge(HOME, PRODUCT_B)
        # Products cross-link
        assert G.has_edge(PRODUCT_A, PRODUCT_B)
        assert G.has_edge(PRODUCT_B, PRODUCT_A)

    def test_no_self_loops(self):
        pages = _make_pages([
            {"url": HOME, "links": [("self", HOME)]}
        ])
        G = _build_content_graph(pages, set())
        assert not G.has_edge(HOME, HOME)

    def test_empty_pages(self):
        G = _build_content_graph([], set())
        assert G.number_of_nodes() == 0
        assert G.number_of_edges() == 0

    def test_all_nav_leaves_no_edges(self):
        pages = _make_pages([
            {"url": HOME, "links": [("nav", PRODUCT_A), ("nav", ABOUT)]},
            {"url": PRODUCT_A, "links": [("nav", HOME), ("nav", ABOUT)]},
            {"url": ABOUT, "links": [("nav", HOME), ("nav", PRODUCT_A)]},
        ])
        nav = _identify_nav_links(pages, threshold=0.5)
        G = _build_content_graph(pages, nav)
        assert G.number_of_edges() == 0
        assert G.number_of_nodes() == 3

    def test_directed_graph(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},  # does NOT link back
        ])
        G = _build_content_graph(pages, set())
        assert G.has_edge(HOME, PRODUCT_A)
        assert not G.has_edge(PRODUCT_A, HOME)


# ── PageRank ──────────────────────────────────────────────────────────────────

class TestPageRank:
    def test_pagerank_sums_to_one(self):
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        total = sum(p["pagerank"] for p in result["pages"])
        assert abs(total - 1.0) < 1e-4

    def test_uniform_pagerank_no_edges(self):
        pages = _make_pages([
            {"url": HOME},
            {"url": PRODUCT_A},
            {"url": PRODUCT_B},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        ranks = [p["pagerank"] for p in result["pages"]]
        # All should be approximately equal
        assert max(ranks) - min(ranks) < 1e-6

    def test_well_linked_page_higher_pagerank(self):
        """A page with more incoming content links should have higher PageRank."""
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        by_url = {p["url"]: p["pagerank"] for p in result["pages"]}
        # PRODUCT_A is linked from Home, ProdB, Collection (3 sources)
        # BLOG_POST has 0 incoming content links
        assert by_url[PRODUCT_A] > by_url[BLOG_POST]


# ── Orphan detection ──────────────────────────────────────────────────────────

class TestOrphanDetection:
    def test_homepage_never_orphan(self):
        pages = _make_pages([{"url": HOME}])
        config = _make_config()
        result = build_site_topology(pages, config)
        home_rec = next(p for p in result["pages"] if p["url"] == HOME)
        assert home_rec["is_orphan"] is False
        assert HOME not in result["orphaned_pages"]

    def test_homepage_without_slash_never_orphan(self):
        """Homepage identified even if stored without trailing slash."""
        home_no_slash = "https://www.example.com"
        pages = _make_pages([
            {"url": home_no_slash},
            {"url": PRODUCT_A},
        ])
        config = {"site": {"base_url": "https://www.example.com"}}
        result = build_site_topology(pages, config)
        home_rec = next(p for p in result["pages"] if p["url"] == home_no_slash)
        assert home_rec["is_orphan"] is False

    def test_disconnected_page_is_orphan(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},
            {"url": BLOG_POST},  # nothing links to blog
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        blog_rec = next(p for p in result["pages"] if p["url"] == BLOG_POST)
        assert blog_rec["is_orphan"] is True
        assert BLOG_POST in result["orphaned_pages"]

    def test_linked_page_not_orphan(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        prod_rec = next(p for p in result["pages"] if p["url"] == PRODUCT_A)
        assert prod_rec["is_orphan"] is False
        assert PRODUCT_A not in result["orphaned_pages"]

    def test_full_site_orphans(self):
        """Blog and About have no incoming content links in _full_pages."""
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        orphans = set(result["orphaned_pages"])
        assert BLOG_POST in orphans
        # About is also orphaned (only nav links point there)
        # Check About page record
        about_rec = next((p for p in result["pages"] if p["url"] == ABOUT), None)
        if about_rec:
            assert about_rec["is_orphan"] is True


# ── Link depth ────────────────────────────────────────────────────────────────

class TestLinkDepth:
    def test_homepage_depth_zero(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        home_rec = next(p for p in result["pages"] if p["url"] == HOME)
        assert home_rec["link_depth"] == 0

    def test_direct_link_depth_one(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        prod_rec = next(p for p in result["pages"] if p["url"] == PRODUCT_A)
        assert prod_rec["link_depth"] == 1

    def test_two_hop_depth(self):
        deep = "https://www.example.com/pages/deep"
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A, "links": [("", deep)]},
            {"url": deep},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        deep_rec = next(p for p in result["pages"] if p["url"] == deep)
        assert deep_rec["link_depth"] == 2

    def test_unreachable_page_depth_minus_one(self):
        pages = _make_pages([
            {"url": HOME},
            {"url": PRODUCT_A},  # not linked from anywhere
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        prod_rec = next(p for p in result["pages"] if p["url"] == PRODUCT_A)
        assert prod_rec["link_depth"] == -1

    def test_depth_when_no_homepage_in_graph(self):
        """If config homepage is not in crawled pages, all non-home depths are -1."""
        pages = _make_pages([
            {"url": PRODUCT_A, "links": [("", PRODUCT_B)]},
            {"url": PRODUCT_B},
        ])
        config = _make_config(BASE_URL)  # HOME not in pages
        result = build_site_topology(pages, config)
        for rec in result["pages"]:
            assert rec["link_depth"] == -1


# ── Silo detection ────────────────────────────────────────────────────────────

class TestSiloDetection:
    def test_silo_name_products(self):
        assert _get_silo_name(PRODUCT_A) == "products"

    def test_silo_name_collections(self):
        assert _get_silo_name(COLLECTION) == "collections"

    def test_silo_name_blogs(self):
        assert _get_silo_name(BLOG_POST) == "blogs"

    def test_silo_name_homepage(self):
        # homepage path is "/" → no segments
        assert _get_silo_name(HOME) == "root"

    def test_silos_grouping(self):
        """Weakly connected components form silos (components with >1 node)."""
        # Two isolated clusters
        cluster1_a = "https://www.example.com/products/c1a"
        cluster1_b = "https://www.example.com/products/c1b"
        cluster2_a = "https://www.example.com/blogs/c2a"
        cluster2_b = "https://www.example.com/blogs/c2b"
        isolated = "https://www.example.com/pages/isolated"

        pages = _make_pages([
            {"url": cluster1_a, "links": [("", cluster1_b)]},
            {"url": cluster1_b, "links": [("", cluster1_a)]},
            {"url": cluster2_a, "links": [("", cluster2_b)]},
            {"url": cluster2_b},
            {"url": isolated},  # completely isolated
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        # Should have exactly 2 silos (isolated node excluded from silos)
        assert len(result["silos"]) == 2
        silo_sets = [set(s) for s in result["silos"]]
        assert {cluster1_a, cluster1_b} in silo_sets
        assert {cluster2_a, cluster2_b} in silo_sets

    def test_page_silo_field(self):
        pages = _make_pages([{"url": PRODUCT_A}])
        config = _make_config()
        result = build_site_topology(pages, config)
        rec = result["pages"][0]
        assert rec["silo"] == "products"


# ── Collection → Product mapping ─────────────────────────────────────────────

class TestCollectionProductMap:
    def test_basic_mapping(self):
        pages = _make_pages([
            {
                "url": COLLECTION,
                "links": [
                    ("", PRODUCT_A),
                    ("", PRODUCT_B),
                    ("", ABOUT),   # non-product link — should be excluded
                ]
            },
            {"url": PRODUCT_A},
            {"url": PRODUCT_B},
            {"url": ABOUT},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        cmap = result["collection_product_map"]
        assert "collections/all" in cmap
        assert PRODUCT_A in cmap["collections/all"]
        assert PRODUCT_B in cmap["collections/all"]
        assert ABOUT not in cmap["collections/all"]

    def test_no_collections_empty_map(self):
        pages = _make_pages([
            {"url": HOME, "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_A},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        assert result["collection_product_map"] == {}

    def test_collection_no_product_links_excluded(self):
        pages = _make_pages([
            {"url": COLLECTION, "links": [("", ABOUT)]},
            {"url": ABOUT},
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        # Collection links to non-product page only → not in map
        assert result["collection_product_map"] == {}

    def test_deduplicates_products(self):
        """Multiple links to same product from collection deduplicate."""
        pages = _make_pages([
            {
                "url": COLLECTION,
                "links": [("", PRODUCT_A), ("banner", PRODUCT_A), ("", PRODUCT_B)],
            },
        ])
        config = _make_config()
        result = build_site_topology(pages, config)
        cmap = result["collection_product_map"]
        assert "collections/all" in cmap
        assert cmap["collections/all"].count(PRODUCT_A) == 1


# ── Page type inference ───────────────────────────────────────────────────────

class TestInferPageType:
    def test_homepage(self):
        assert _infer_page_type("https://example.com/") == "homepage"
        assert _infer_page_type("https://example.com") == "homepage"

    def test_product(self):
        assert _infer_page_type(PRODUCT_A) == "product"

    def test_blog(self):
        assert _infer_page_type(BLOG_POST) == "blog"

    def test_collection(self):
        assert _infer_page_type(COLLECTION) == "collection"

    def test_page(self):
        assert _infer_page_type(ABOUT) == "page"

    def test_policies(self):
        assert _infer_page_type("https://example.com/policies/privacy") == "policies"

    def test_unknown(self):
        assert _infer_page_type("https://example.com/something/random") == "unknown"


# ── Output schema fields ──────────────────────────────────────────────────────

class TestOutputSchema:
    def test_required_top_level_keys(self):
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        required = {
            "computed_at", "total_pages", "nav_links_identified",
            "content_links_identified", "pages", "orphaned_pages",
            "silos", "collection_product_map"
        }
        assert required.issubset(result.keys())

    def test_required_page_keys(self):
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        required = {
            "url", "page_type", "pagerank", "link_depth",
            "incoming_content_links", "outgoing_content_links",
            "is_orphan", "silo"
        }
        for page in result["pages"]:
            assert required.issubset(page.keys()), f"Missing keys in {page['url']}"

    def test_total_pages_count(self):
        pages = _full_pages()
        config = _make_config()
        result = build_site_topology(pages, config)
        assert result["total_pages"] == len(pages)

    def test_computed_at_is_iso(self):
        pages = _make_pages([{"url": HOME}])
        config = _make_config()
        result = build_site_topology(pages, config)
        # Should not raise
        from datetime import datetime
        datetime.fromisoformat(result["computed_at"])


# ── Edge cases ────────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_single_page_no_links(self):
        pages = _make_pages([{"url": HOME}])
        config = _make_config()
        result = build_site_topology(pages, config)
        assert result["total_pages"] == 1
        assert result["nav_links_identified"] == 0
        assert result["content_links_identified"] == 0
        assert result["orphaned_pages"] == []

    def test_two_pages_no_links(self):
        pages = _make_pages([{"url": HOME}, {"url": PRODUCT_A}])
        config = _make_config()
        result = build_site_topology(pages, config)
        assert result["total_pages"] == 2
        # Product A has no incoming links and is not homepage → orphan
        assert PRODUCT_A in result["orphaned_pages"]

    def test_all_links_are_nav(self):
        """When all links are filtered as nav, no content edges exist."""
        # 3 pages each linking to the same target → 3/3 = 100% → nav
        pages = _make_pages([
            {"url": HOME,       "links": [("", PRODUCT_A)]},
            {"url": PRODUCT_B,  "links": [("", PRODUCT_A)]},
            {"url": ABOUT,      "links": [("", PRODUCT_A)]},
        ])
        nav = _identify_nav_links(pages, threshold=0.8)
        assert PRODUCT_A in nav
        G = _build_content_graph(pages, nav)
        assert G.number_of_edges() == 0

    def test_no_pages(self):
        result = build_site_topology([], _make_config())
        assert result["total_pages"] == 0
        assert result["nav_links_identified"] == 0
        assert result["pages"] == []
        assert result["orphaned_pages"] == []
        assert result["silos"] == []
