"""
XPath Extractor
---------------
Parses an HTML file and outputs XPaths for every visible, interactive
UI component a user can interact with or see on the page.

Usage:
    python xpath_extractor.py output.html
    python xpath_extractor.py output.html --format json
    python xpath_extractor.py output.html --format csv
    python xpath_extractor.py output.html --filter buttons,inputs
"""

import sys
import json
import csv
import argparse
from pathlib import Path
from lxml import etree, html as lxml_html


# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────

# Set this variable to the path of your HTML file to use it directly (leave as None to use CLI argument)
HTML_FILE_PATH = r"/Users/martadellagatta/Desktop/html_extractor/output.html" # e.g. "output.html"
OUTPUT_FORMAT = "json"  # or "csv" or "text"
FILTER_CATEGORIES = None  # e.g. "button,input,link" or None

# HTML tags considered interactive / visible
INTERACTIVE_TAGS = {
    "button", "input", "select", "textarea", "a",
    "label", "option", "datalist", "output",
    "details", "summary", "dialog",
    "video", "audio", "img",
    "meter", "progress",
    "table", "th",
}

# ARIA roles that make any element interactive
INTERACTIVE_ROLES = {
    "button", "checkbox", "combobox", "link", "listbox",
    "menuitem", "menuitemcheckbox", "menuitemradio", "option",
    "radio", "searchbox", "slider", "spinbutton", "switch",
    "tab", "tabpanel", "textbox", "treeitem", "grid",
    "gridcell", "columnheader", "rowheader", "tooltip",
    "alertdialog", "dialog",
}

# Group labels for output reporting
CATEGORY_MAP = {
    "button":   "Button",
    "input":    "Input",
    "select":   "Dropdown",
    "textarea": "Textarea",
    "a":        "Link",
    "label":    "Label",
    "option":   "Option",
    "img":      "Image",
    "video":    "Video",
    "audio":    "Audio",
    "table":    "Table",
    "details":  "Collapsible",
    "summary":  "Collapsible",
    "dialog":   "Dialog",
    "meter":    "Meter",
    "progress": "Progress",
}

# ─────────────────────────────────────────────
# XPATH GENERATION
# ─────────────────────────────────────────────

def build_smart_xpath(tree, element) -> str:
    """
    Try to build a human-readable XPath using stable attributes.
    Falls back to the positional XPath from lxml if nothing unique is found.
    """
    tag = element.tag

    # 1. by id (most stable)
    el_id = element.get("id", "").strip()
    if el_id:
        return f'//*[@id="{el_id}"]'

    # 2. by name attribute
    name = element.get("name", "").strip()
    if name:
        xpath = f'//{tag}[@name="{name}"]'
        if len(tree.xpath(xpath)) == 1:
            return xpath

    # 3. by data-testid / data-cy / data-qa (common test hooks)
    for attr in ("data-testid", "data-cy", "data-qa", "data-id", "data-automation"):
        val = element.get(attr, "").strip()
        if val:
            return f'//{tag}[@{attr}="{val}"]'

    # 4. by aria-label
    aria_label = element.get("aria-label", "").strip()
    if aria_label:
        xpath = f'//{tag}[@aria-label="{aria_label}"]'
        if len(tree.xpath(xpath)) == 1:
            return xpath

    # 5. by placeholder
    placeholder = element.get("placeholder", "").strip()
    if placeholder:
        xpath = f'//{tag}[@placeholder="{placeholder}"]'
        if len(tree.xpath(xpath)) == 1:
            return xpath

    # 6. by text content (for buttons/links)
    if tag in ("button", "a", "label", "summary"):
        text = (element.text_content() or "").strip()[:60]
        if text:
            xpath = f'//{tag}[normalize-space()="{text}"]'
            if len(tree.xpath(xpath)) == 1:
                return xpath

    # 7. by type + value (submit buttons etc.)
    el_type = element.get("type", "").strip()
    el_value = element.get("value", "").strip()
    if el_type and el_value:
        xpath = f'//{tag}[@type="{el_type}" and @value="{el_value}"]'
        if len(tree.xpath(xpath)) == 1:
            return xpath

    # 8. positional fallback (always unique)
    return tree.getpath(element)


def get_element_description(element) -> str:
    """Build a short human-readable description of the element."""
    tag  = element.tag
    desc_parts = []

    el_type  = element.get("type", "")
    el_id    = element.get("id", "")
    name     = element.get("name", "")
    label    = element.get("aria-label", "") or element.get("placeholder", "")
    text     = (element.text_content() or "").strip()[:80]
    src      = element.get("src", "")
    href     = element.get("href", "")
    role     = element.get("role", "")

    if el_type:  desc_parts.append(f"type={el_type}")
    if el_id:    desc_parts.append(f"id={el_id}")
    if name:     desc_parts.append(f"name={name}")
    if label:    desc_parts.append(f'label="{label}"')
    if text and tag in ("button", "a", "label", "summary", "th"):
        desc_parts.append(f'text="{text}"')
    if href and tag == "a":
        desc_parts.append(f"href={href[:60]}")
    if src and tag in ("img", "video", "audio"):
        desc_parts.append(f"src={src[:60]}")
    if role:
        desc_parts.append(f"role={role}")

    return ", ".join(desc_parts) if desc_parts else "(no attributes)"


def get_category(element) -> str:
    tag  = element.tag
    role = element.get("role", "")

    if role in INTERACTIVE_ROLES:
        return f"ARIA:{role.capitalize()}"

    if tag == "input":
        input_type = element.get("type", "text").lower()
        type_labels = {
            "checkbox": "Checkbox",
            "radio":    "Radio",
            "submit":   "Submit Button",
            "reset":    "Reset Button",
            "file":     "File Upload",
            "range":    "Slider",
            "color":    "Color Picker",
            "date":     "Date Picker",
            "time":     "Time Picker",
            "hidden":   "Hidden Input",
            "search":   "Search Input",
            "email":    "Email Input",
            "password": "Password Input",
            "number":   "Number Input",
            "tel":      "Phone Input",
            "url":      "URL Input",
        }
        return type_labels.get(input_type, "Text Input")

    return CATEGORY_MAP.get(tag, tag.capitalize())


# ─────────────────────────────────────────────
# FILTERING (hidden elements)
# ─────────────────────────────────────────────

def is_likely_visible(element) -> bool:
    """Best-effort check — static HTML can't run CSS, so we use heuristics."""
    # Hidden inputs
    if element.tag == "input" and element.get("type", "").lower() == "hidden":
        return False

    # aria-hidden
    if element.get("aria-hidden", "").lower() == "true":
        return False

    # inline display:none or visibility:hidden
    style = element.get("style", "").lower().replace(" ", "")
    if "display:none" in style or "visibility:hidden" in style:
        return False

    # hidden attribute
    if element.get("hidden") is not None:
        return False

    return True


# ─────────────────────────────────────────────
# MAIN EXTRACTOR
# ─────────────────────────────────────────────

def extract_xpaths(html_path: str, filter_categories: list = None) -> list:
    content = Path(html_path).read_text(encoding="utf-8", errors="replace")
    doc  = lxml_html.fromstring(content)
    tree = doc.getroottree()

    results = []
    seen_xpaths = set()

    # Collect all matching elements
    for element in doc.iter():
        if not isinstance(element.tag, str):  # skip comments, PIs
            continue

        tag  = element.tag.lower()
        role = (element.get("role") or "").lower()

        is_interactive_tag  = tag in INTERACTIVE_TAGS
        is_interactive_role = role in INTERACTIVE_ROLES
        has_onclick         = element.get("onclick") is not None
        has_tabindex        = element.get("tabindex") not in (None, "-1")

        if not (is_interactive_tag or is_interactive_role or has_onclick or has_tabindex):
            continue

        if not is_likely_visible(element):
            continue

        category = get_category(element)

        # Apply category filter if set
        if filter_categories:
            if not any(f.lower() in category.lower() for f in filter_categories):
                continue

        xpath = build_smart_xpath(tree, element)

        if xpath in seen_xpaths:
            continue
        seen_xpaths.add(xpath)

        results.append({
            "category":    category,
            "tag":         tag,
            "xpath":       xpath,
            "description": get_element_description(element),
        })

    return results


# ─────────────────────────────────────────────
# OUTPUT FORMATTERS
# ─────────────────────────────────────────────

def print_text(results: list):
    if not results:
        print("No interactive elements found.")
        return

    # Group by category
    grouped = {}
    for r in results:
        grouped.setdefault(r["category"], []).append(r)

    total = 0
    for category, items in sorted(grouped.items()):
        print(f"\n{'─'*60}")
        print(f"  {category.upper()}  ({len(items)} found)")
        print(f"{'─'*60}")
        for i, item in enumerate(items, 1):
            print(f"  [{i:>3}] {item['xpath']}")
            print(f"        {item['description']}")
        total += len(items)

    print(f"\n{'═'*60}")
    print(f"  TOTAL: {total} interactive elements across {len(grouped)} categories")
    print(f"{'═'*60}\n")


def save_json(results: list, output_path: str):
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"[✓] JSON saved to: {output_path}")


def save_csv(results: list, output_path: str):
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["category", "tag", "xpath", "description"])
        writer.writeheader()
        writer.writerows(results)
    print(f"[✓] CSV saved to: {output_path}")


# ─────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────

def main():

    if HTML_FILE_PATH:
        html_file = HTML_FILE_PATH
        output_format = OUTPUT_FORMAT or "text"
        output_path = None
        filter_arg = FILTER_CATEGORIES
    else:
        parser = argparse.ArgumentParser(
            description="Extract XPaths of all visible interactive elements from an HTML file."
        )
        parser.add_argument(
            "html_file",
            help="Path to the HTML file (e.g. output.html)"
        )
        parser.add_argument(
            "--format",
            choices=["text", "json", "csv"],
            default="text",
            help="Output format (default: text)"
        )
        parser.add_argument(
            "--output",
            default=None,
            help="Output file path (for json/csv). Defaults to <html_file>.json or .csv"
        )
        parser.add_argument(
            "--filter",
            default=None,
            help="Comma-separated category filter, e.g. --filter button,input,link"
        )
        args = parser.parse_args()
        html_file = args.html_file
        output_format = args.format
        output_path = args.output
        filter_arg = args.filter

    if not Path(html_file).exists():
        print(f"[✗] File not found: {html_file}")
        sys.exit(1)

    filter_list = [f.strip() for f in filter_arg.split(",")] if filter_arg else None

    print(f"[→] Parsing: {html_file}")
    results = extract_xpaths(html_file, filter_list)

    if output_format == "text":
        print_text(results)

    elif output_format == "json":
        out = output_path or Path(html_file).stem + "_xpaths.json"
        save_json(results, out)

    elif output_format == "csv":
        out = output_path or Path(html_file).stem + "_xpaths.csv"
        save_csv(results, out)


if __name__ == "__main__":
    main()
