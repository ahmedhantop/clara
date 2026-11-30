from playwright.sync_api import sync_playwright
import os

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
URL = "https://merchant.mykeeta.com/m/web/app/home"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL)
    page.wait_for_timeout(8000)

    input("\n>>> Wait until the home page is fully loaded, then press Enter... ")

    body = page.inner_text("body")
    print("Now at:", page.url)
    print("RESULT:", "looks like an error page" if "broken" in body.lower() else "page loaded")
    open("keeta_home.txt", "w", encoding="utf-8").write(body)
    page.screenshot(path="keeta_home.png", full_page=True)
    print(f"\n=== Home text ({len(body)} chars, first 3500 shown) ===")
    print(body[:3500])

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
