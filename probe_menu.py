from playwright.sync_api import sync_playwright
import os

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
URL = "https://partner-app.hungerstation.com/menu-management-v2?activeMenuId=60547"

def show(page, label, marker):
    text = page.inner_text("body")
    open(f"{label}.txt", "w", encoding="utf-8").write(text)
    i = text.find(marker)
    chunk = text[i:] if i >= 0 else text
    print(f"\n=== {label} (from '{marker}', {len(text)} chars total) ===")
    print(chunk[:3500])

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
    print("RESULT:", "error page" if "broken" in body else "page loaded")

    input("\n>>> Products tab: click 'Savings Offers' so its products show, then press Enter... ")
    show(page, "products", "Savings Offers")

    input("\n>>> Options tab: click 'Additions' so its options show, then press Enter... ")
    show(page, "options", "Add an option")

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
