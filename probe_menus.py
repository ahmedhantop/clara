from playwright.sync_api import sync_playwright
import os

PROFILE = os.path.expanduser("~/chrome-scraper-profile")

def dump(page, label):
    print("\nNow at:", page.url)
    body = page.inner_text("body")
    print("RESULT:", "looks like an error page" if "broken" in body.lower() else "page loaded")
    open(f"{label}.txt", "w", encoding="utf-8").write(body)
    open(f"{label}.html", "w", encoding="utf-8").write(page.content())
    page.screenshot(path=f"{label}.png", full_page=True)
    print(f"=== {label} text ({len(body)} chars, first 3500 shown) ===")
    print(body[:3500])

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    page.goto("https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list")
    input("\n>>> KEETA: in the sidebar open 'Manage my store' > 'Menu' and wait until the products show. Then press Enter... ")
    dump(page, "keeta_menu")

    page.goto("https://restaurant-portal.ananinja.com/restaurants/orders_receiving")
    input("\n>>> NINJA: open the Menu / Products page and wait until the items show. Then press Enter... ")
    dump(page, "ninja_menu")

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
