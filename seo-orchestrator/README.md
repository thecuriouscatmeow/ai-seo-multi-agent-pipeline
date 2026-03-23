# SEO Intelligence Orchestrator (Phase 1–14)

An automated SEO analysis, strategic intelligence, and content generation pipeline for Ecowell.
Converts raw web data into evidence-backed SEO reports, strategic playbooks, and programmatic content drafts.

## 🚀 Capabilities

- **Phase 1–2:** Automated crawling (Crawl4AI) and data normalization.
- **Phase 3:** Specialist Agents (E-E-A-T, SERP, Entity, Psychology, Funnel).
- **Phase 4:** Content Opportunity Detection (ingredient gaps vs. competitors).
- **Phase 5:** Synthesis & Evidence Citation (merges all agent findings).
- **Phase 10:** Query Intelligence (query universe, intent classification, topic clustering).
- **Phase 11:** Market Intelligence (site scorecard, traffic value, growth stage, competitive positioning).
- **Phase 12:** Strategy Engine (impact/effort scoring, quadrant classification, strategic options).
- **Phase 13:** Executive Reports (state, opportunity, and strategy reports).
- **Phase 14:** Execution Playbook (sprint-based tasks with effort estimates and owner assignments).
- **Phase 6:** Automated Reporting (per-page Markdown reports).
- **Phase 7:** QA Auditor (verifies all claims against source data, including Phase 10-14 outputs).
- **Phase 8:** Competitor Discovery (SERP mining) and Change Detection.
- **Phase 9:** Programmatic SEO Generator (topic clustering and drafting).

## 🛠 Setup

### 1. Install Dependencies
```bash
cd seo-orchestrator
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Credentials
Copy `.env.example` to `.env` and add:
- `GEMINI_API_KEY`: For LLM-powered summaries and drafts.
- `GOOGLE_SEARCH_API_KEY` & `CX`: For live competitor discovery.

### 3. Configure Targets
Edit `config.yaml` to update your site URLs and competitor base URLs.

## 🚦 Usage

### Run the Full Pipeline
```bash
python orchestrator.py
```

### Run Specific Phases
```bash
python orchestrator.py --phase 1   # Crawling
python orchestrator.py --phase 3   # Specialist Analysis
python orchestrator.py --phase 10  # Query Intelligence
python orchestrator.py --phase 11  # Market Intelligence
python orchestrator.py --phase 12  # Strategy Engine
python orchestrator.py --phase 13  # Executive Reports
python orchestrator.py --phase 14  # Execution Playbook
python orchestrator.py --phase 6   # Generate Markdown Reports
python orchestrator.py --phase 8   # Discover New Competitors
python orchestrator.py --phase 9   # Generate Content Drafts
```

### Strategy Intelligence Options
```bash
# Override query budget for Phase 10
python orchestrator.py --phase 10 --query-budget 30

# Override strategy recommendation for Phase 12
python orchestrator.py --phase 12 --strategy-option strategic_growth
```

### Full Pipeline Order
The full pipeline runs in this order: `1 → 2 → 3 → 4 → 5 → 10 → 11 → 12 → 13 → 14 → 6 → 7 → 8 → 9`

### Run the Crawler Standalone
```bash
# Crawl all site URLs from config (standard — fast)
python -m crawler.site_crawler --config config.yaml

# Crawl a single URL
python -m crawler.site_crawler --url https://www.ecowellonline.com/products/anti-diabetic-powder-diabevita-sugar-control

# Full technical audit — enables image size + external link status checks (slower)
python -m crawler.site_crawler --config config.yaml --check-images --check-external

# Dry run — list URLs without crawling
python -m crawler.site_crawler --config config.yaml --dry-run
```

### Crawler Audit Depth

The crawler matches Screaming Frog's full technical SEO issue surface:

| Check | Default | Flag to enable |
|---|---|---|
| HTTP status codes, redirects | ✅ always | — |
| Security headers (CSP, X-Frame, Referrer-Policy) | ✅ always | — |
| Security: HTTP URLs, protocol-relative resources | ✅ always | — |
| Unsafe cross-origin links (`target=_blank` no noopener) | ✅ always | — |
| External link tracking + high outlink count | ✅ always | — |
| Canonical: self-referencing vs. canonicalised | ✅ always | — |
| Robots.txt blocking (per-domain, cached) | ✅ always | — |
| H1/H2: missing, duplicate, non-sequential, over-length | ✅ always | — |
| Title, meta description: missing, over-length | ✅ always | — |
| Images: missing alt attribute/text, alt over 100 chars | ✅ always | — |
| Images: missing size attributes (width/height) | ✅ always | — |
| URL analysis: length, params, underscores, uppercase | ✅ always | — |
| Readability (Flesch Reading Ease score) | ✅ always | — |
| **Images: file size > 100KB** | off | `--check-images` or `check_image_sizes: true` in config |
| **External links: 4xx / no-response status** | off | `--check-external` or `check_external_links: true` in config |

The two opt-in checks issue additional HTTP HEAD requests and add 2–8s per page.
Enable them for deep audit runs; leave off for fast iterative crawls.

## 📂 Output Locations

- **`.seo-memory/`**: JSON data snapshots (synthesis, audit state, strategy, playbook).
- **`reports/product_reports/`**: Detailed SEO reports for every analyzed page.
- **`reports/opportunity_reports/`**: Strategy, site-wide gaps, and content drafts.
- **`reports/competitor_reports/`**: Competitive landscape and change logs.
- **`reports/executive/`**: Executive-level strategic reports (state, opportunity, strategy).

## 🛡 System Philosophy

- **Data-First:** Agents only operate on structured evidence (no LLM hallucination).
- **Verifiable:** Every recommendation must cite at least one source (agent output).
- **Autonomous:** Handles multi-agent coordination and QA re-runs automatically.

## 🧪 Test Suite

```bash
source venv/bin/activate

# All tests
python -m pytest tests/ agents/tests/ -v

# Strategy intelligence tests only
python -m pytest tests/test_scoring.py agents/tests/test_phase10_query_intelligence.py agents/tests/test_phase11_market_intelligence.py agents/tests/test_phase12_strategy.py agents/tests/test_phase13_reporting_v2.py agents/tests/test_phase14_playbook.py -v
```

---
*Created for Ecowell SEO Strategy — March 2026*
