"""Browser helpers shared by every portal."""
import os, time, requests
from collectors.common import settings

# The hub Chrome (start_hub_chrome.sh on a Mac, the hub-chrome service on the server).
CDP_URL = os.environ.get("HUB_CHROME", "http://127.0.0.1:9222")
REQUIRE_HUB = os.environ.get("HUB_CHROME_REQUIRED") == "1"


def goto(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=45000)


def texts(pg):
    out = []
    for f in pg.frames:
        try:
            out.append(f.inner_text("body", timeout=3000))
        except Exception:
            pass
    return out


def save_debug(tag, pg, text=None):
    try:
        open(f"{settings.SNAP}/{tag}.txt", "w", encoding="utf-8").write(
            text or "\n-----frame-----\n".join(texts(pg)))
        pg.screenshot(path=f"{settings.SNAP}/{tag}.png", full_page=True)
    except Exception:
        pass


def attach_hub_chrome(p):
    """Open a tab in the hub Chrome. Extra accounts never use it (they need their own login)."""
    if not settings.DEFAULT_ACC:
        return None
    while True:
        try:
            requests.get(CDP_URL + "/json/version", timeout=2)
            browser = p.chromium.connect_over_cdp(CDP_URL)
            return browser.contexts[0] if browser.contexts else browser.new_context()
        except Exception as e:
            if not REQUIRE_HUB:
                return None
            print("waiting for the hub Chrome...", str(e).splitlines()[0][:60])
            time.sleep(5)


def launch_own_chrome(p):
    return p.chromium.launch_persistent_context(
        settings.PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])


def on_login_page(page) -> bool:
    try:
        url = (page.url or "").lower()
        if any(k in url for k in ("login", "signin", "auth")):
            return True
        body = (page.inner_text("body", timeout=2000) or "").lower()
        return any(k in body for k in ("sign in", "log in", "تسجيل الدخول"))
    except Exception:
        return False


def load_cookies(*args, **kwargs):
    return None


def save_cookies(*args, **kwargs):
    return None


def wait_for_login(*args, **kwargs):
    return None


def dismiss_popups(page):
    for label in ("Close", "Dismiss", "Got it", "OK", "Accept", "إغلاق", "موافق"):
        try:
            btn = page.get_by_role("button", name=label).first
            if btn.is_visible(timeout=500):
                btn.click(timeout=1000)
        except Exception:
            pass


def same_site(url: str, base_url: str = "") -> bool:
    from urllib.parse import urlparse
    try:
        h1 = (urlparse(url or "").hostname or "").lower()
        h2 = (urlparse(base_url or "").hostname or "").lower()
        if not h1 or not h2:
            return True
        return h1 == h2 or h1.endswith("." + h2) or h2.endswith("." + h1)
    except Exception:
        return True


def site_of(url: str) -> str:
    from urllib.parse import urlparse
    try:
        return (urlparse(url or "").hostname or "").lower()
    except Exception:
        return ""
