"""
Site Topology — NetworkX-powered content link graph.

Filters out navigation links (present on >80% of pages) and computes
PageRank, orphan detection, link depth, and content silos.
"""
import networkx as nx
from collections import defaultdict, deque
from datetime import datetime, timezone
from urllib.parse import urlparse


def build_site_topology(pages: list[dict], config: dict) -> dict:
    """
    Build site topology from crawled pages.

    Args:
        pages: List of crawled page dicts (from audit_state.json or crawl_site output)
        config: Config dict with site.products, site.base_url

    Returns:
        Topology dict matching the schema
    """
    nav_links = _identify_nav_links(pages, threshold=0.8)
    G = _build_content_graph(pages, nav_links)
    return _compute_metrics(G, pages, config, nav_links)


def _identify_nav_links(pages: list[dict], threshold: float = 0.8) -> set[str]:
    """
    Identify navigation links — URLs that appear as internal link destinations
    on more than `threshold` fraction of pages.

    Returns set of destination URLs considered navigation.
    """
    if not pages:
        return set()

    total_pages = len(pages)
    dest_page_count: dict[str, int] = defaultdict(int)

    for page in pages:
        # Collect unique destinations per page to count distinct pages linking to each dest
        page_dests = {lk["destination_url"] for lk in page.get("internal_links", [])}
        for dest in page_dests:
            dest_page_count[dest] += 1

    cutoff = threshold * total_pages
    nav_links = {dest for dest, count in dest_page_count.items() if count > cutoff}
    return nav_links


def _build_content_graph(pages: list[dict], nav_links: set[str]) -> nx.DiGraph:
    """
    Build a directed graph of content-only internal links.
    Excludes links TO nav_link destinations.
    Nodes = page URLs, edges = content links.
    """
    G = nx.DiGraph()

    # Add all crawled pages as nodes first
    for page in pages:
        G.add_node(page["url"])

    # Add content edges (exclude nav link destinations)
    for page in pages:
        src = page["url"]
        for link in page.get("internal_links", []):
            dest = link["destination_url"]
            if dest not in nav_links and dest != src:
                G.add_edge(src, dest)

    return G


def _infer_page_type(url: str) -> str:
    """
    Classify a URL into a canonical page_type string.
    Mirrors infer_page_type from schema.py.
    """
    try:
        path = urlparse(url).path or "/"
    except Exception:
        path = "/"
    if path in ("", "/"):
        return "homepage"
    if path.startswith("/products/"):
        return "product"
    if path.startswith("/blogs/"):
        return "blog"
    if path.startswith("/collections/"):
        return "collection"
    if path.startswith("/pages/"):
        return "page"
    if path.startswith("/policies/"):
        return "policies"
    return "unknown"


def _get_silo_name(url: str) -> str:
    """
    Extract silo name from URL — the first path segment after the domain.
    e.g. https://example.com/products/foo → "products"
    """
    try:
        path = urlparse(url).path or "/"
        segments = [s for s in path.split("/") if s]
        return segments[0] if segments else "root"
    except Exception:
        return "unknown"


def _pagerank_iterative(
    G: nx.DiGraph, alpha: float = 0.85, max_iter: int = 100, tol: float = 1e-6,
) -> dict[str, float]:
    """Pure-Python iterative PageRank (no numpy/scipy dependency)."""
    nodes = list(G.nodes())
    n = len(nodes)
    if n == 0:
        return {}

    rank = {node: 1.0 / n for node in nodes}
    out_degree = {node: G.out_degree(node) for node in nodes}

    for _ in range(max_iter):
        new_rank: dict[str, float] = {}
        # Dangling node mass: nodes with no outgoing edges
        dangling_sum = sum(rank[node] for node in nodes if out_degree[node] == 0)

        for node in nodes:
            incoming = sum(rank[pred] / out_degree[pred] for pred in G.predecessors(node))
            new_rank[node] = (1 - alpha) / n + alpha * (incoming + dangling_sum / n)

        # Check convergence
        diff = sum(abs(new_rank[node] - rank[node]) for node in nodes)
        rank = new_rank
        if diff < tol:
            break

    return rank


def _compute_metrics(G: nx.DiGraph, pages: list[dict], config: dict, nav_links: set[str]) -> dict:
    """
    Compute topology metrics:
    - PageRank per page
    - Orphaned pages (0 incoming content links, excluding homepage)
    - Link depth from homepage (BFS)
    - Content silos (weakly connected components)
    - Collection-to-product mapping
    """
    base_url = config.get("site", {}).get("base_url", "")
    # Normalise homepage URL: strip trailing slash for comparison
    homepage = base_url.rstrip("/")

    # ── PageRank ─────────────────────────────────────────────────────────────
    n = G.number_of_nodes()
    if G.number_of_edges() > 0:
        pagerank = _pagerank_iterative(G)
    else:
        # No edges — uniform distribution
        pagerank = {node: 1.0 / n for node in G.nodes()} if n > 0 else {}

    # ── Link depth (BFS from homepage) ───────────────────────────────────────
    link_depth: dict[str, int] = {}
    homepage_node = None

    # Find the homepage node — try exact match first, then trailing-slash variant
    if homepage in G:
        homepage_node = homepage
    elif homepage + "/" in G:
        homepage_node = homepage + "/"

    if homepage_node is not None:
        # BFS
        queue = deque([(homepage_node, 0)])
        visited = {homepage_node}
        while queue:
            node, depth = queue.popleft()
            link_depth[node] = depth
            for successor in G.successors(node):
                if successor not in visited:
                    visited.add(successor)
                    queue.append((successor, depth + 1))

    # Pages not reachable from homepage get depth = -1 (unreachable)
    for node in G.nodes():
        if node not in link_depth:
            link_depth[node] = -1

    # ── Silos (weakly connected components, labelled by first URL's segment) ──
    undirected = G.to_undirected()
    raw_components = list(nx.weakly_connected_components(G))
    silos = [sorted(component) for component in raw_components if len(component) > 1]

    # ── Orphans ──────────────────────────────────────────────────────────────
    homepage_urls = {homepage, homepage + "/"}
    orphaned_pages = [
        node for node in G.nodes()
        if G.in_degree(node) == 0 and node not in homepage_urls
    ]

    # ── Collection → Product mapping ─────────────────────────────────────────
    collection_product_map: dict[str, list[str]] = {}
    for page in pages:
        url = page["url"]
        parsed = urlparse(url)
        if "/collections/" not in parsed.path:
            continue
        # Collect all product links from this collection page
        products = []
        for link in page.get("internal_links", []):
            dest = link["destination_url"]
            if "/products/" in urlparse(dest).path:
                products.append(dest)
        if products:
            # Key is the path portion for readability
            key = parsed.path.lstrip("/")
            collection_product_map[key] = sorted(set(products))

    # ── Count total content links ─────────────────────────────────────────────
    total_content_links = G.number_of_edges()

    # Count total nav links across all pages (sum of occurrences, not unique URLs)
    total_nav_link_occurrences = 0
    for page in pages:
        for link in page.get("internal_links", []):
            if link["destination_url"] in nav_links:
                total_nav_link_occurrences += 1

    # ── Build page-level records ──────────────────────────────────────────────
    page_records = []
    for node in G.nodes():
        in_deg = G.in_degree(node)
        out_deg = G.out_degree(node)
        is_orphan = in_deg == 0 and node not in homepage_urls
        page_records.append({
            "url": node,
            "page_type": _infer_page_type(node),
            "pagerank": round(pagerank.get(node, 0.0), 6),
            "link_depth": link_depth.get(node, -1),
            "incoming_content_links": in_deg,
            "outgoing_content_links": out_deg,
            "is_orphan": is_orphan,
            "silo": _get_silo_name(node),
        })

    # Sort by pagerank descending for readability
    page_records.sort(key=lambda p: p["pagerank"], reverse=True)

    return {
        "computed_at": datetime.now(timezone.utc).isoformat(),
        "total_pages": len(page_records),
        "nav_links_identified": len(nav_links),
        "content_links_identified": total_content_links,
        "pages": page_records,
        "orphaned_pages": sorted(orphaned_pages),
        "silos": silos,
        "collection_product_map": collection_product_map,
    }
