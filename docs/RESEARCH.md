# Research & Planning Status
Last updated: 2026-03-12

---

## Decisions Made
| Decision | Choice | Rationale | Date | Affects |
|---|---|---|---|---|
| Primary Language | Python | SRS requirement | 2026-03-12 | All phases |
| Crawler | Crawl4AI | Async, headless, fast extraction | 2026-03-12 | Phase 1 |
| Performance Audits | Lighthouse CLI | Industry standard for Core Web Vitals | 2026-03-12 | Phase 1 |
| LLM Engines | Gemini / Claude | Multi-model flexibility | 2026-03-12 | Phases 3–7 |
| Orchestration | asyncio | Native Python async | 2026-03-12 | Phase 1, orchestrator |
| Shared Memory | File-based JSON | No DB overhead; multi-agent readable | 2026-03-12 | All phases |
| Doc Architecture | Centralized `docs/` | Multi-agent parallel development | 2026-03-12 | All agents |
| System Philosophy | LLMs never invent data | Analysis only on structured evidence | 2026-03-12 | All LLM agents |

---

## Research Findings
- **Multi-Agent Sync:** Global files (CHANGELOG, STATUS) can cause merge conflicts if edited concurrently. Use append-only patterns.
- **Crawl4AI:** Supports async crawling, headless browser, structured extraction. Well-suited for Shopify pages.

---

## Open Questions
| # | Question | Blocking | Priority |
|---|---|---|---|
| 1 | Exact target URLs and competitor URLs list | Phase 1, Step 2 | HIGH |
| 2 | Semrush MCP / SerpAPI API keys and access | Phase 3 (SERP Agent) | MED |
| 3 | Google Search Console access credentials | Future expansion | LOW |

---

## Evaluated Options (Rejected Paths)
- **Scrapy:** Rejected because Crawl4AI offers simpler async + LLM-friendly extraction.
- **Database (Postgres/Mongo):** Rejected because JSON file memory is lighter, multi-agent readable, and sufficient for < 200MB.

---

## Next Planning Task
Finalize the list of target URLs and competitor URLs before starting Phase 1 crawling.
