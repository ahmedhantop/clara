from playwright.sync_api import sync_playwright
import os

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
URL = "https://merchant.mykeeta.com/m/web/ad/main#/products"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL)
    page.wait_for_timeout(8000)

    body = page.inner_text("body")
    print("Now at:", page.url)
    print("RESULT:", "looks like an error page" if "broken" in body.lower() else "page loaded")

    input("\n>>> Wait until the products show (click a category if there are several). Then press Enter... ")

    body = page.inner_text("body")
    print("Now at:", page.url)
    print("iframes:", [f.url[:100] for f in page.frames[1:]])
    open("keeta_menu.txt", "w", encoding="utf-8").write(body)
    open("keeta_menu.html", "w", encoding="utf-8").write(page.content())
    page.screenshot(path="keeta_menu.png", full_page=True)
    print(f"\n=== Menu text ({len(body)} chars, first 3500 shown) ===")
    print(body[:3500])

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
