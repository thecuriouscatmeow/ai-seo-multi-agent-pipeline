# doc-engine

Portable PDF document generator. Schema-validated JSON → Jinja2 template → Playwright PDF.

## Setup

```bash
# Create and activate a virtual environment (macOS/Linux)
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
playwright install chromium
```

After setup, activate the venv before each use: `source .venv/bin/activate`

## Usage

```bash
# Generate PDF (with venv active)
python3 generate.py examples/minimal-example.json --out report.pdf

# Preview as HTML first (faster iteration)
python generate.py examples/minimal-example.json --html-only --out preview.html

# Override template
python generate.py content.json --template v1-minimal --out report.pdf

# Skip schema validation
python generate.py content.json --no-validate --out report.pdf
```

## Templates

| Template | Purpose |
|---|---|
| `v1-minimal` | Clean professional: reports, briefs, summaries |
| `v2-astrology` | Vedic astrology readings, parchment/terracotta design |

## Content JSON structure

```json
{
  "meta": {
    "title": "Document Title",
    "subtitle": "Optional subtitle",
    "subject": "Client / Project / Person",
    "date": "2026-03-10",
    "template": "v1-minimal"
  },
  "header": { "left": "Header left text", "right": "Header right text" },
  "footer": { "left": "Footer left", "center": "Center text", "right": "Page {n} of {total}" },
  "sections": [
    {
      "title": "Section Title",
      "subtitle": "Optional subtitle",
      "content": "Markdown string",
      "break_before": false
    }
  ]
}
```

Use `"break_before": true` to force a page break before that section.

Footer `right` field supports `{n}` (current page) and `{total}` (total pages).

## Adding a new template

```
templates/
  v3-mytemplate/
    schema.json        ← JSON Schema; meta.template must have const: "v3-mytemplate"
    template.html.j2   ← Jinja2 template; use {{ section._html | safe }} for markdown content
```

The `footer_css` Jinja2 filter is available in all templates to convert `{n}/{total}` tokens to CSS counter expressions.

## Workflow

```
LLM generates content.json
         ↓
python generate.py content.json --template v1-minimal --out report.pdf
         ↓
         PDF
```

The LLM only touches content. Template design and PDF rendering are fully automated.
