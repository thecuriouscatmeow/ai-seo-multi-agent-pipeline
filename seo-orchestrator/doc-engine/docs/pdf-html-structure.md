# PDF / HTML Structure Reference

Patterns used in the doc-engine for Playwright → PDF generation via Jinja2-rendered HTML.

---

## @page Rule

```css
@page {
  size: A4;
  margin: 0;
}
```

- `margin: 0` gives full bleed. All margins are handled via the table cell padding and the header/footer cell heights.
- Never add margin to `@page` directly — it conflicts with the table-header/footer-group approach.

---

## Repeating Header and Footer — table-header-group / table-footer-group

Chrome (Playwright) respects CSS table display for repeating elements:

```html
<table class="doc-table">
  <thead class="doc-thead">          <!-- repeats at top of every page -->
    <tr><td class="doc-header-cell">...</td></tr>
  </thead>
  <tbody class="doc-tbody">
    <tr><td class="doc-content-cell">...</td></tr>
  </tbody>
  <tfoot class="doc-tfoot">          <!-- repeats at bottom of every page -->
    <tr><td class="doc-footer-cell">...</td></tr>
  </tfoot>
</table>
```

```css
.doc-table  { display: table; width: 100%; border-collapse: collapse; }
.doc-thead  { display: table-header-group; }
.doc-tfoot  { display: table-footer-group; }
.doc-tbody  { display: table-row-group; }
```

The header/footer cells use fixed heights (e.g., `height: 11mm`, `height: 9mm`) to create consistent margins.

---

## Cover Page — Outside the Table

The cover page div sits **before** the `<table>` in HTML. `break-after: page` forces the table (and its repeating header/footer) to start on page 2:

```html
<div class="cover">
  <!-- cover content -->
</div>
<!-- break-after: page forces table to page 2 -->
<table class="doc-table">...</table>
```

```css
.cover {
  width: 210mm;
  min-height: 297mm;
  break-after: page;
  page-break-after: always;   /* legacy fallback */
}
```

The cover page gets no header or footer because it's outside the table.

---

## Watermark — position: fixed

`position: fixed` in Chromium PDF rendering causes the element to appear on **every page**:

```css
.watermark {
  position: fixed;
  bottom: -2mm;
  right: -2mm;
  width: 58%;
  pointer-events: none;
  z-index: 0;
  opacity: 0.055;
}
.watermark img { width: 100%; display: block; }
```

```html
<div class="watermark" aria-hidden="true">
  <img src="file://{{ _assets_base }}/logo.webp" alt="">
</div>
```

Note: The watermark appears on the cover page too. If cover-only suppression is needed, use a cover-specific overlay.

---

## Background Color Preservation

Chrome strips background colors in print by default. Override with:

```css
*, *::before, *::after {
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
```

This must be applied globally (not just to colored elements) to avoid specificity issues.

---

## Page Break Control

```css
/* Prevent a section from breaking across pages */
.doc-section {
  break-inside: avoid-page;
  page-break-inside: avoid;   /* legacy */
}

/* Force a section to start on a new page */
.doc-section.break-before {
  break-before: page;
  page-break-before: always;  /* legacy */
}

/* Keep section header attached to first paragraph */
.section-header {
  break-after: avoid;
  page-break-after: avoid;    /* legacy */
}
```

In Jinja2 template, apply `break-before` class conditionally:

```jinja
<div class="doc-section{% if section.get('break_before') %} break-before{% endif %}">
```

---

## Footer Page Counter

CSS counters for page numbers in the footer:

```css
.doc-footer-right::after {
  content: "Page " counter(page) " of " counter(pages);
}
```

The `footer_css` Jinja2 filter (defined in `generate.py`) converts `{n}` → `counter(page)` and `{total}` → `counter(pages)`:

```jinja
.doc-footer-right::after {
  content: {{ (footer.right if footer is defined and footer.right is defined else 'Page {n} of {total}') | footer_css }};
}
```

Input: `"Page {n} of {total}"` → Output CSS: `"Page " counter(page) " of " counter(pages)`

---

## Asset Paths — Absolute file:// URLs

`generate.py` writes the HTML to a system temp file (`/tmp/...`). Relative paths to assets (images, etc.) break because the temp file's directory contains no assets.

**Fix:** `generate.py` injects `_assets_base = str(HERE)` into the content dict before rendering (where `HERE = Path(__file__).parent`). Templates reference assets via:

```jinja
<img src="file://{{ _assets_base }}/logo.webp" alt="">
```

This resolves to an absolute `file://` URL pointing to the `doc-engine/` directory where `logo.webp` lives.

---

## Playwright PDF Generation

```python
page.goto(f"file://{tmp_path}", wait_until="networkidle")
page.evaluate("() => document.fonts.ready")   # wait for Google Fonts
page.pdf(
    path=output_path,
    format="A4",
    print_background=True,       # preserves background colors
    prefer_css_page_size=True,   # honours @page { size: A4 } in CSS
)
```

- `wait_until="networkidle"` — waits for Google Fonts CDN to load
- `document.fonts.ready` — waits for `@font-face` parsing to complete
- `print_background=True` — required for all background colors
- `prefer_css_page_size=True` — uses A4 dimensions from `@page` rule

---

## Template Structure Summary

```
doc-engine/
├── generate.py              — entry point
├── logo.webp                — brand watermark asset
├── templates/
│   └── v3-seo-report/
│       ├── schema.json      — JSON Schema for content validation
│       └── template.html.j2 — Jinja2 HTML template
└── examples/
    └── brand_report.json    — content file
```

Execution:
```bash
python3 generate.py examples/brand_report.json --out ../reports/opportunity_reports/brand_report.pdf
```

HTML preview (for debugging):
```bash
python3 generate.py examples/brand_report.json --html-only --out preview.html
```
