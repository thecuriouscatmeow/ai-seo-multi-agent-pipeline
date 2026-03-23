# Phase 2 — Data Structuring Pipeline
Plan: v2 | Steps: 5–7 | Status: ✅ Complete (2026-03-13)

## Tasks
- [x] **Step 5** — Define canonical page schema (product, blog, collection page types)
- [x] **Step 6** — Build normalizer pipeline to transform raw crawl JSON → standardized schema
- [x] **Step 7** — Validate all crawled pages conform to the canonical schema

## Key Files
- `structuring/normalizer.py` (or equivalent module)
- `.seo-memory/audit_state.json` (input)
- `.seo-memory/site_structure.json` (input)

## Output Schema Example
```json
{
  "page_type": "product",
  "url": "...",
  "title": "...",
  "sections": [{"heading": "...", "content": "..."}],
  "internal_links": [],
  "schema_types": []
}
```

## Definition of Done
All crawled pages follow a consistent, validated schema.
