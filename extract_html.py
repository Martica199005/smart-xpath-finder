"""
HTML Extractor with Playwright
Supports: Chrome, Edge, Safari (WebKit), Firefox
Modes: Manual login or existing profile session
"""

from playwright.sync_api import sync_playwright
import os

# ─────────────────────────────────────────────
# CONFIGURATION — edit these before running
# ─────────────────────────────────────────────

TARGET_URL   = "https://www.yves-rocher.ro/?utm_source=google&utm_medium=cpc&utm_campaign=%5BS%5D%20Brand&utm_id=15632344514&gad_source=1&gad_campaignid=15632344514&gbraid=0AAAAADwv9HfyM5_MueDU_j_AAHdqOLY91&gclid=CjwKCAjw1N7NBhAoEiwAcPchp0L4i6rEdIICNrx1LzmhSqYA7uzxlOVVt7ugCNxfhr-QUBwJqm8xXBoCSckQAvD_BwE"   # Page you want to extract
OUTPUT_FILE  = "output.html"                           # Where to save the HTML

# Browser choice: "chrome", "edge", "safari", "firefox"
BROWSER      = "chrome"

# Mode: "manual"  → you log in yourself
#       "profile" → reuse your existing browser session (no login needed)
MODE         = "manual"

LOGIN_URL    = "https://www.yves-rocher.ro/?utm_source=google&utm_medium=cpc&utm_campaign=%5BS%5D%20Brand&utm_id=15632344514&gad_source=1&gad_campaignid=15632344514&gbraid=0AAAAADwv9HfyM5_MueDU_j_AAHdqOLY91&gclid=CjwKCAjw1N7NBhAoEiwAcPchp0L4i6rEdIICNrx1LzmhSqYA7uzxlOVVt7ugCNxfhr-QUBwJqm8xXBoCSckQAvD_BwE"   # Only used in manual mode

# Profile paths (only used in "profile" mode) — update to your actual path
PROFILE_PATHS = {
    "chrome": {
        "win":   os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data"),
        "mac":   os.path.expanduser("~/Library/Application Support/Google/Chrome"),
        "linux": os.path.expanduser("~/.config/google-chrome"),
    },
    "edge": {
        "win":   os.path.expanduser(r"~\AppData\Local\Microsoft\Edge\User Data"),
        "mac":   os.path.expanduser("~/Library/Application Support/Microsoft Edge"),
        "linux": os.path.expanduser("~/.config/microsoft-edge"),
    },
    # Safari/Firefox don't support persistent context in Playwright — use manual mode instead
}

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def get_platform():
    import sys
    if sys.platform.startswith("win"):  return "win"
    if sys.platform.startswith("darwin"): return "mac"
    return "linux"


def get_browser_engine(pw, browser_name: str):
    """Return the Playwright browser type for the chosen browser."""
    mapping = {
        "chrome":  pw.chromium,
        "edge":    pw.chromium,   # Edge uses Chromium engine
        "safari":  pw.webkit,     # WebKit ≈ Safari rendering engine
        "firefox": pw.firefox,
    }
    if browser_name not in mapping:
        raise ValueError(f"Unknown browser: '{browser_name}'. Choose: chrome, edge, safari, firefox")
    return mapping[browser_name]


def launch_kwargs(browser_name: str) -> dict:
    """Extra launch args depending on the browser (private mode, channel, etc.)."""
    kwargs = {
        "headless": False,   # Always visible so you can interact / see what's happening
        "args": [],
    }

    if browser_name == "chrome":
        kwargs["channel"] = "chrome"
        kwargs["args"]    = ["--incognito"]

    elif browser_name == "edge":
        kwargs["channel"] = "msedge"
        kwargs["args"]    = ["--inprivate"]

    elif browser_name == "safari":
        # WebKit has no "private" flag, but each context is isolated by default
        pass

    elif browser_name == "firefox":
        kwargs["firefox_user_prefs"] = {"browser.privatebrowsing.autostart": True}

    return kwargs


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def extract_html():
    platform = get_platform()

    with sync_playwright() as pw:
        engine = get_browser_engine(pw, BROWSER)

        # ── MODE: reuse existing profile ──────────────────────────────────────
        if MODE == "profile":
            if BROWSER not in PROFILE_PATHS:
                print(f"[!] Profile mode is not supported for '{BROWSER}'. Switching to manual mode.")
                return extract_with_manual_login(pw, engine)

            profile_dir = PROFILE_PATHS[BROWSER][platform]
            print(f"[→] Opening {BROWSER} with profile: {profile_dir}")
            print("[→] Private/incognito tabs can't be used with a saved profile — launching normal window.")

            context = engine.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=False,
                channel="chrome" if BROWSER == "chrome" else ("msedge" if BROWSER == "edge" else None),
            )
            page = context.new_page()
            page.goto(TARGET_URL)
            page.wait_for_load_state("load")

        # ── MODE: manual login ─────────────────────────────────────────────────
        else:
            kwargs  = launch_kwargs(BROWSER)
            browser = engine.launch(**kwargs)
            context = browser.new_context()
            page    = context.new_page()

            print(f"[→] Opening {BROWSER} (private mode) at login page …")
            page.goto(LOGIN_URL)

            input("\n[⏸]  Log in manually in the browser window, then press ENTER here to continue …\n")

            print(f"[→] Navigating to target page: {TARGET_URL}")
            page.goto(TARGET_URL)
            page.wait_for_load_state("load")

        # ── EXTRACT ────────────────────────────────────────────────────────────
        html = page.content()
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"\n[✓] HTML saved to: {os.path.abspath(OUTPUT_FILE)}")
        context.close()


def extract_with_manual_login(pw, engine):
    """Fallback: manual login when profile mode isn't available."""
    kwargs  = launch_kwargs(BROWSER)
    browser = engine.launch(**kwargs)
    context = browser.new_context()
    page    = context.new_page()
    page.goto(LOGIN_URL)
    input("\n[⏸]  Log in manually, then press ENTER …\n")
    page.goto(TARGET_URL)
    page.wait_for_load_state("load")
    html = page.content()
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n[✓] HTML saved to: {os.path.abspath(OUTPUT_FILE)}")
    context.close()


if __name__ == "__main__":
    extract_html()
