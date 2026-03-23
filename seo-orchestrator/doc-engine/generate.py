#!/usr/bin/env python3
"""
doc-engine — generate PDF from structured content.json

Usage:
    python generate.py content.json [--template TEMPLATE] [--out report.pdf]
    python generate.py content.json --html-only --out preview.html

First-time setup:
    pip install -r requirements.txt
    playwright install chromium
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import jsonschema
import markdown
from jinja2 import Environment, FileSystemLoader

HERE = Path(__file__).parent


def footer_to_css_content(text: str) -> str:
    """Convert 'Page {n} of {total}' -> CSS content string with counters.

    Input:  "Page {n} of {total}"
    Output: "Page " counter(page) " of " counter(pages)
    """
    if not text:
        return '""'
    if "{n}" not in text and "{total}" not in text:
        return f'"{text}"'
    parts = text.replace("{n}", "\x00N\x00").replace("{total}", "\x00T\x00").split("\x00")
    tokens = []
    for part in parts:
        if part == "N":
            tokens.append("counter(page)")
        elif part == "T":
            tokens.append("counter(pages)")
        elif part:
            tokens.append(f'"{part}"')
    return " ".join(tokens)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate PDF from content.json")
    parser.add_argument("content_file", help="Path to content.json")
    parser.add_argument("--template", help="Template name (overrides meta.template)")
    parser.add_argument("--out", default="report.pdf", help="Output file path")
    parser.add_argument("--no-validate", action="store_true", help="Skip schema validation")
    parser.add_argument("--html-only", action="store_true", help="Output HTML only, no PDF")
    args = parser.parse_args()

    # ── Load content ──────────────────────────────────────────────────────────
    content_path = Path(args.content_file)
    if not content_path.exists():
        print(f"Error: {content_path} not found", file=sys.stderr)
        sys.exit(1)

    with open(content_path) as f:
        content = json.load(f)

    # ── Resolve template ──────────────────────────────────────────────────────
    template_name = args.template or content.get("meta", {}).get("template")
    if not template_name:
        print(
            "Error: no template specified — use --template or set meta.template in content.json",
            file=sys.stderr,
        )
        sys.exit(1)

    template_dir = HERE / "templates" / template_name
    if not template_dir.exists():
        available = [d.name for d in (HERE / "templates").iterdir() if d.is_dir()]
        print(f"Error: template '{template_name}' not found", file=sys.stderr)
        print(f"  Available: {', '.join(available)}", file=sys.stderr)
        sys.exit(1)

    # ── Schema validation ─────────────────────────────────────────────────────
    schema_path = template_dir / "schema.json"
    if schema_path.exists() and not args.no_validate:
        with open(schema_path) as f:
            schema = json.load(f)
        try:
            jsonschema.validate(instance=content, schema=schema)
        except jsonschema.ValidationError as e:
            path = " > ".join(str(p) for p in e.absolute_path)
            print(f"Schema validation failed: {e.message}", file=sys.stderr)
            if path:
                print(f"  at: {path}", file=sys.stderr)
            sys.exit(1)

    # ── Markdown → HTML ───────────────────────────────────────────────────────
    md = markdown.Markdown(extensions=["extra", "tables", "fenced_code"])
    for section in content.get("sections", []):
        section["_html"] = md.convert(section.get("content", ""))
        md.reset()

    # ── Jinja2 render ─────────────────────────────────────────────────────────
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=False,
    )
    env.filters["footer_css"] = footer_to_css_content
    template = env.get_template("template.html.j2")
    # Inject assets base path so templates can reference doc-engine files via absolute file:// URL
    content["_assets_base"] = str(HERE)

    html_output = template.render(**content)

    # ── HTML-only mode ────────────────────────────────────────────────────────
    if args.html_only:
        out_path = Path(args.out)
        if out_path.suffix.lower() != ".html":
            out_path = out_path.with_suffix(".html")
        out_path.write_text(html_output, encoding="utf-8")
        print(f"HTML written to: {out_path}")
        return

    # ── PDF via Playwright ────────────────────────────────────────────────────
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "Error: playwright not installed.\n"
            "  Run: pip install playwright && playwright install chromium",
            file=sys.stderr,
        )
        sys.exit(1)

    tmp_path = None
    try:
        # Write to temp file so relative paths in the HTML resolve correctly
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", delete=False, encoding="utf-8"
        ) as f:
            f.write(html_output)
            tmp_path = f.name

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            # networkidle waits for Google Fonts to load
            page.goto(f"file://{tmp_path}", wait_until="networkidle")
            # document.fonts.ready waits for font-face parsing
            page.evaluate("() => document.fonts.ready")
            page.pdf(
                path=args.out,
                format="A4",
                print_background=True,       # preserve background colours
                prefer_css_page_size=True,   # honour @page { size: A4 } in CSS
            )
            browser.close()

        print(f"PDF written to: {args.out}")

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


if __name__ == "__main__":
    main()
