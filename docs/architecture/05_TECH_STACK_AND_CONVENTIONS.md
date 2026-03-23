# 05 Tech Stack and Conventions
> Engineering standards and technical choices for the SEO Intelligence Orchestrator.

## Core Technology Stack

| Category | Tool / Library | Reason |
|---|---|---|
| **Language** | Python 3.14+ | Industry standard for AI and data orchestration. |
| **Crawling** | `Crawl4AI` | JS-rendered extraction via Chromium. Exposes `status_code`, `response_headers`, `redirected_url`, `links`. |
| **HTTP fallback / HEAD checks** | `httpx` | Async HTTP client for robots.txt fetch, image size checks, external link status checks. |
| **LLM Gateway** | `LiteLLM` (Gemini / Claude) | Unified interface for multiple LLM providers. |
| **Orchestration** | `asyncio` | High-performance non-blocking I/O for crawling. |
| **Configuration** | `PyYAML` | Human-readable system configuration. |
| **Schema/Validation** | `jsonschema` / Heuristic | Enforcing the Canonical Page Schema. |
| **Memory** | File-based JSON | Token-efficient, debuggable, and git-versionable. |
| **Readability** | Built-in (Flesch formula) | Flesch Reading Ease computed directly from paragraph text — no external library dependency. |

## QA-Only Tools (not part of production pipeline)

| Tool | Purpose | Status |
|---|---|---|
| Screaming Frog SEO Spider (free tier) | Cross-validated crawl4ai output in QA-0. Confirmed parity on title, meta, H1, canonical. Identified JS-render divergences. | **Uninstall after QA-0.** `brew uninstall --cask screaming-frog-seo-spider` or delete from `/Applications/`. |

## Coding Conventions

### 1. Type Hinting
All new code must use Python type hints for improved readability and IDE support.
```python
def load_config() -> dict:
    ...
```

### 2. Path Management
Use `pathlib.Path` instead of `os.path` for cross-platform compatibility and cleaner syntax.

### 3. Agent Pattern
All analysis agents must inherit from `BaseAgent` and implement the `run()` method.
*   **Input**: Read from `.seo-memory/`.
*   **Output**: Write a single JSON file with the agent's name.

### 4. Logging
Use the standard `logging` library with the pre-configured format from `orchestrator.py`. Avoid `print()` for system messages.

## Directory Standards
*   `agents/`: All analysis and strategy agents. Phase 3 (analysis), Phase 4-5 (opportunity/synthesis), Phase 10-14 (strategy intelligence).
*   `crawler/`: Site and competitor extraction scripts.
*   `structuring/`: Data normalization and schema validation.
*   `reporting/`: Report compilers — `compiler.py` (Phase 6, per-page reports) and `compiler_v2.py` (Phase 13, executive reports).
*   `generator/`: Programmatic SEO content generation.
*   `utils/`: Pure utility functions — `extractors.py` (analysis), `scoring.py` (strategy), `serp_service.py` (SERP API), `data_prep.py` (pre-compute), `llm_client.py` (LLM gateway).
*   `.seo-memory/`: Transient JSON state (ignored by git, except for `.gitkeep`).
*   `.seo-context/`: Static strategy and templates.
*   `reports/executive/`: Executive-level strategic reports (Phase 13 output).

## Validation Protocol
Before any phase is considered "Done," it must pass:
1.  **Schema Validation**: Outputs match the expected JSON structure.
2.  **Evidence Check**: All claims must cite a specific data point from the crawl.

---
*Back to: [Architecture Index](./README.md)*
