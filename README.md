# HTML Extractor + XPath Extractor

A two-script pipeline to extract and analyze protected web pages:

1. **`extract_html.py`** — Opens a browser, lets you log in, saves the fully-rendered HTML
2. **`xpath_extractor.py`** — Parses the HTML and outputs XPaths for every visible interactive element

---

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Install browser binaries
```bash
playwright install
```

---

## Step 1 — Extract the HTML

Edit the **CONFIGURATION** block at the top of `extract_html.py`:

```python
TARGET_URL  = "https://example.com/protected-page"
OUTPUT_FILE = "output.html"
BROWSER     = "chrome"   # chrome | edge | safari | firefox
MODE        = "manual"   # manual | profile
LOGIN_URL   = "https://example.com/login"
```

Then run:
```bash
python extract_html.py
```

### Modes

| Mode | Description |
|------|-------------|
| `manual` | Browser opens in private/incognito. You log in, press Enter to continue. |
| `profile` | Reuses your existing browser session — no login needed. |

> ⚠️ Profile mode is not compatible with incognito mode.
> ⚠️ Safari and Firefox do not support profile mode — they fall back to manual.

### Browser Support

| Browser | Manual + Private | Profile Mode |
|---------|:----------------:|:------------:|
| Chrome  | ✅               | ✅           |
| Edge    | ✅               | ✅           |
| Safari  | ✅ (WebKit)      | ❌           |
| Firefox | ✅               | ❌           |

---

## Step 2 — Extract XPaths

```bash
python xpath_extractor.py output.html
```

### Output formats

```bash
# Pretty-printed table in terminal (default)
python xpath_extractor.py output.html

# Save as JSON
python xpath_extractor.py output.html --format json

# Save as CSV
python xpath_extractor.py output.html --format csv

# Custom output path
python xpath_extractor.py output.html --format json --output results.json

# Filter by category
python xpath_extractor.py output.html --filter button,input,link
```

### Elements detected

| Category | Tags / Attributes |
|---|---|
| Button | `<button>`, `<input type="submit">`, `role="button"` |
| Text Input | `<input type="text/email/password/search/…">` |
| Checkbox | `<input type="checkbox">` |
| Radio | `<input type="radio">` |
| Dropdown | `<select>` |
| Textarea | `<textarea>` |
| Link | `<a href="…">` |
| File Upload | `<input type="file">` |
| Slider | `<input type="range">` |
| Date / Color Picker | `<input type="date/color">` |
| Image / Video / Audio | `<img>`, `<video>`, `<audio>` |
| Collapsible | `<details>`, `<summary>` |
| Table | `<table>`, `<th>` |
| ARIA roles | Any element with `role="checkbox/combobox/tab/…"` |
| Custom | Elements with `onclick` or `tabindex` |

### XPath priority

The script tries to generate the most stable XPath possible:

1. `id` → `//*[@id="..."]`
2. `name` → `//input[@name="..."]`
3. Test hooks (`data-testid`, `data-cy`, `data-qa`)
4. `aria-label`
5. `placeholder`
6. Text content → `//button[normalize-space()="Submit"]`
7. Positional fallback → `/html/body/div[2]/form/button[1]`

---

## Full Pipeline Example

```bash
# 1. Extract HTML (you log in manually)
python extract_html.py

# 2. Get all XPaths as JSON
python xpath_extractor.py output.html --format json --output xpaths.json

# 3. Or print filtered to buttons and inputs only
python xpath_extractor.py output.html --filter button,input
```

---

## Requirements

- Python 3.8+
- `playwright` — browser automation
- `lxml` — HTML parsing and XPath generation
