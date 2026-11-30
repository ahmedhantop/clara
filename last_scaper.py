from playwright.sync_api import sync_playwright
import os, re, time, requests

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
FLASK = "http://127.0.0.1:5001/api/orders"
KEETA_URL = "https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list"
POLL_SECONDS = 30

def parse_keeta(text):
    parts = re.split(r"\b(\d{16})\b", text)
    rows, seen = [], set()
    for i in range(1, len(parts), 2):
        oid = parts[i]
        if oid in seen:
            continue
        seen.add(oid)
        before = [l.strip() for l in parts[i-1].splitlines() if l.strip()]
        after = [l.strip() for l in parts[i+1].splitlines() if l.strip()]
        sar = re.findall(r"SAR\s*([\d.,]+)", parts[i+1])
        gmt = next((k for k, l in enumerate(after) if "GMT" in l), None)
        rows.append({
            "id": oid,
            "store": "keeta",
            "status": before[-1] if before else "",
            "customer_name": after[gmt + 1] if gmt is not None and gmt + 1 < len(after) else "",
            "amount": float(sar[0].replace(",", "")) if sar else 0.0,
        })
    return rows

def check_keeta(page):
    page.goto(KEETA_URL)
    try:
        page.wait_for_function(r"/\b\d{16}\b/.test(document.body.innerText)", timeout=30000)
    except Exception:
        print("Keeta: no orders visible (empty list or not logged in).")
        return 0
    rows = parse_keeta(page.inner_text("body"))
    for r in rows:
        requests.post(FLASK, json=r, timeout=10)
    return len(rows)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    print("Scraper running. Keep this Chrome window open. Ctrl+C to stop.")

    while True:
        try:
            n = check_keeta(page)
            print(f"[{time.strftime('%H:%M:%S')}] Keeta: synced {n} orders")
        except Exception as e:
            print("Keeta error:", e)
        time.sleep(POLL_SECONDS)
