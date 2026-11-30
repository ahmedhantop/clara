from playwright.sync_api import sync_playwright
import os

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
URL = "https://restaurant-portal.ananinja.com/restaurants/orders_receiving"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL)

    input("\n>>> Log in to Ninja if needed, open the orders page until you see orders (or an error), then press Enter here... ")

    print("Now at:", page.url)
    print("iframes:")
    for f in page.frames[1:]:
        print("  ", f.url[:120])
    for sel in ["table", "tr", "[role=row]", "li", "[class*=order i]", "[class*=row i]", "[class*=card i]"]:
        print(f"{sel}: {page.locator(sel).count()}")

    print("\n=== Visible page text (first 2000 chars) ===")
    print(page.inner_text("body")[:2000])

    page.screenshot(path="ninja.png", full_page=True)
    open("ninja.html", "w", encoding="utf-8").write(page.content())
    print("\nSaved ninja.png and ninja.html")

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
