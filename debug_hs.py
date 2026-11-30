from playwright.sync_api import sync_playwright
import datetime, os

today = datetime.date.today().isoformat()
URL = f"https://partner-app.hungerstation.com/orders?from={today}&to={today}"
PROFILE = os.path.expanduser("~/chrome-scraper-profile")

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        PROFILE,
        channel="chrome",
        headless=False,
        args=["--no-first-run", "--no-default-browser-check"],
    )
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(URL)

    input("\n>>> Log in to HungerStation in the Chrome window, wait until you see your orders list, then press Enter here... ")

    page.goto(URL)
    page.wait_for_timeout(5000)

    print("URL now:", page.url)
    print("Title:", page.title())
    print("tr count:", page.locator("tr").count())
    for i, text in enumerate(page.locator("tr").all_inner_texts()[:5]):
        print(f"--- row {i} ---")
        print(text)

    page.screenshot(path="hs.png", full_page=True)
    open("hs.html", "w", encoding="utf-8").write(page.content())
    print("Saved hs.png and hs.html")
    context.close()
