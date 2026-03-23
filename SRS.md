---

# SEO Intelligence Orchestrator

**Software Requirements Specification (SRS)**

---

# 1. System Overview

## 1.1 Objective

Build an automated **SEO Intelligence Orchestrator** that:

1. Crawls the company website and competitors.
2. Extracts structured technical, content, and link data.
3. Analyzes the data using specialized agents.
4. Produces standardized actionable SEO reports.
5. Detects competitor changes.
6. Generates content and programmatic SEO opportunities.

The system is designed for a **Shopify e-commerce site selling supplements**.

Primary targets include:

* Product pages
* Blog/Learn pages
* Competitor pages

The system prioritizes **decision output** instead of raw analytics.

---

# 2. System Philosophy

The architecture follows a strict principle:

```text
DATA → STRUCTURE → ANALYSIS → SYNTHESIS → ACTION
```

The LLM must **never invent data**.

LLMs operate only on **structured evidence** extracted from crawlers and APIs.

---

# 3. High Level Architecture

The system follows a modular, multi-agent design focused on evidence-based analysis.

**For full technical implementation details, see: [docs/architecture/README.md](./docs/architecture/README.md)**

---

# 4. Technology Stack

Primary language:

```
Python
```

Key tools:

Crawler

```
Crawl4AI
```

Performance audits

```
Lighthouse CLI
```

LLM engines

```
Gemini / Claude
```

SERP data (future)

```
Semrush MCP
SerpAPI
Google Search Console
```

Async orchestration

```
asyncio
```

File based shared memory

```
JSON
```

---

# 5. Directory Architecture

```
/seo-orchestrator
│
├── orchestrator.py
│
├── /agents
│   ├── semantic_agent.py
│   ├── serp_agent.py
│   ├── eat_agent.py
│   ├── psychology_agent.py
│   ├── entity_agent.py
│   ├── funnel_agent.py
│   ├── synthesis_agent.py
│   └── qa_agent.py
│
├── /crawler
│   ├── site_crawler.py
│   ├── competitor_crawler.py
│
├── /.seo-context
│   ├── brand_strategy.md
│   ├── keyword_bank.md
│   ├── audit_template.md
│   ├── content_templates.md
│
├── /.seo-memory
│   ├── audit_state.json
│   ├── site_structure.json
│   ├── tech_metrics.json
│   ├── competitor_cache.json
│   ├── semantic_analysis.json
│   └── synthesis.json
│
├── /reports
│   ├── product_reports
│   ├── competitor_reports
│   └── opportunity_reports
```

---

# 6. Core Workflow

The system runs through sequential phases.

---

# Phase 1 — Crawling Layer

## Objective

Extract factual data from:

* the company site
* competitor sites

## Inputs

```
Target URLs
Competitor URLs
```

## Process

Crawler must extract:

Page content

```
title
meta description
h1-h6
paragraphs
bullet points
tables
```

Page metadata

```
canonical
robots
schema
structured data
```

Internal links

```
anchor text
destination
```

Media

```
images
alt text
```

Technical metrics

```
LCP
CLS
FID
```

## Output

```
audit_state.json
tech_metrics.json
site_structure.json
```

Definition of Done

Crawler successfully produces JSON data without LLM involvement.

---

# Phase 2 — Data Structuring

## Objective

Normalize raw crawl data into standardized templates.

## Input

```
audit_state.json
site_structure.json
```

## Output schema

Example

```
{
  "page_type": "product",
  "url": "...",
  "title": "...",
  "sections": [
     {
       "heading": "...",
       "content": "..."
     }
  ],
  "internal_links": [],
  "schema_types": []
}
```

Definition of Done

All crawled pages follow a consistent schema.

---

# Phase 3 — Analysis Agent Layer

Agents operate **independently with narrow context**.

---

# 3.1 E-E-A-T Agent

Evaluates:

```
expertise signals
trust indicators
scientific references
author credibility
certifications
```

Output

```
eat_analysis.json
```

---

# 3.2 SERP Agent

Analyzes search competition.

Tasks

```
identify competitor pages
compare headings
compare content coverage
detect missing sections
```

Output

```
serp_analysis.json
```

---

# 3.3 Entity Agent

Extracts semantic entities.

Example

```
protein
amino acid
digestion
metabolism
```

Compare entity coverage with competitors.

Output

```
entity_gaps.json
```

---

# 3.4 Customer Psychology Agent

Evaluates:

```
benefit clarity
problem framing
trust signals
CTA placement
readability
```

Output

```
psychology_analysis.json
```

---

# 3.5 Funnel Agent

Evaluates:

```
top-of-funnel content
mid-funnel comparisons
bottom-of-funnel product pages
```

Output

```
funnel_analysis.json
```

---

# Phase 4 — Opportunity Detection

Goal

Identify new content opportunities.

Example

```
missing query clusters
missing ingredient pages
missing comparison pages
```

Output

```
content_opportunities.json
```

---

# Phase 5 — Synthesis Agent

Combines findings from all agents.

Converts analysis into actions.

Example output

```
Action:
Add section "Amino Acid Profile"

Reason:
SERP coverage gap
Entity coverage missing
Trust signal improvement
```

Output

```
synthesis.json
```

Definition of Done

Every recommendation must cite at least one evidence source.

---

# Phase 6 — Report Compiler

Uses a fixed template.

Template example

```
Page
Problem
Evidence
Recommendation
Priority
```

Output

```
/reports/product_reports/*.md
```

---

# Phase 7 — QA Agent

Validates report quality.

Checks

```
unsupported claims
missing data references
contradictions
```

If failure detected

```
re-run synthesis agent
```

Definition of Done

Final report contains only verified data.

---

# 7. Competitor Change Detection

Competitor pages are cached.

```
competitor_cache.json
```

Each crawl compares:

```
previous version
current version
```

If change detected

System triggers:

```
competitive strategy report
```

---

# 8. Programmatic SEO Generator

System identifies missing question clusters.

Example

```
query cluster: plant protein digestion
```

Recommended pages

```
How Plant Protein Digests
Plant vs Whey Digestion
Is Plant Protein Easy on Stomach
```

Content is generated using templates.

Template example

```
What is {ingredient}
Benefits
Mechanism
Research
Usage
FAQ
```

Output

```
content_generation_report.md
```

---

# 9. Trigger Conditions

Reports generated when:

```
site content changes
competitor content changes
new keyword opportunities discovered
manual trigger
```

---

# 10. Performance Requirements

Crawler speed

```
<10 seconds per page
```

Memory

```
JSON storage < 200MB
```

Concurrency

```
support async crawling
```

---

# 11. Future Expansion

Planned modules

```
backlink intelligence
internal link optimization
topic authority mapping
question coverage graph
```

---

# 12. Development Milestones

Stage 1

```
crawler + JSON memory
```

Stage 2

```
data structuring pipeline
```

Stage 3

```
analysis agents
```

Stage 4

```
synthesis agent
```

Stage 5

```
report compiler
```

Stage 6

```
competitor monitoring
```

Stage 7

```
programmatic SEO generator
```

---

# Final System Vision

The system evolves from:

```
SEO audit tool
```

into

```
Search intelligence platform
```

Instead of asking:

```
is this page optimized?
```

The system answers:

```
what territory in the search ecosystem are we missing?
```

And that subtle shift turns SEO from reactive optimization into **strategic expansion of search visibility**.

