# SEO Context Template

Copy this entire folder, rename it to your product slug (e.g. `myproduct`), then rename each file by replacing `{slug}` with that slug.

## File checklist

| File | Rename to | Consumed by |
|---|---|---|
| `{slug}_keywords.json` | `myproduct_keywords.json` | SERPAgent, OpportunityDetector, FunnelAgent, QueryIntelligenceAgent, MarketIntelligenceAgent |
| `{slug}_keyword_clusters.json` | `myproduct_keyword_clusters.json` | EntityAgent, QueryIntelligenceAgent |
| `{slug}_competitor_profiles.json` | `myproduct_competitor_profiles.json` | SERPAgent, CompetitorDiscoveryAgent, MarketIntelligenceAgent |
| `{slug}_content_map.json` | `myproduct_content_map.json` | FunnelAgent, ProgrammaticGenerator |
| `{slug}_faq_prompts.json` | `myproduct_faq_prompts.json` | PsychologyAgent, EEATAgent, ProgrammaticGenerator |
| `{slug}_compliance.json` | `myproduct_compliance.json` | EEATAgent, PsychologyAgent, ALL content agents |
| `{slug}_ad_groups.json` | `myproduct_ad_groups.json` | ProgrammaticGenerator |
| `{slug}_priority_matrix.json` | `myproduct_priority_matrix.json` | SynthesisAgent, OpportunityDetector |

## Key field notes

- `vol_india` — primary demand signal used by QueryIntelligenceAgent and MarketIntelligenceAgent. Do not rename this key.
- `vol` — used inside `long_tail_clusters.*.examples` items. Do not rename.
- `keyword` — the keyword string key inside tier1/tier2 objects. Do not rename.
- `kw` — the keyword string key inside long_tail_clusters examples. Do not rename.
- Tier1 = highest volume/commercial intent. Tier2 = mid-tier. Tier3 = long-tail informational.
- All `keywords` arrays inside `keyword_clusters.json` are recursively extracted by the EntityAgent vocabulary builder — keep them as flat string arrays on each node.
- `product_slug` in `_meta` must exactly match the slug used in `config.yaml` under `site.products[].slug`.
