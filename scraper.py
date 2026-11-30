

from playwright.sync_api import sync_playwright
import os, re, time, requests

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
FLASK = "http://127.0.0.1:5001/api/orders"
KEETA_URL = "https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list"
POLL_SECONDS = 30
MAX_NEW_DETAILS = 15          # orders opened per cycle
items_cache = {}              # order id -> {"items": [...], "note": "..."}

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
            "id": oid, "store": "keeta",
            "status": before[-1] if before else "",
            "customer_name": after[gmt + 1] if gmt is not None and gmt + 1 < len(after) else "",
            "amount": float(sar[0].replace(",", "")) if sar else 0.0,
        })
    return rows

def parse_detail(text, oid):
    end = text.find("Total (VAT")
    if end < 0:
        return None
    start = text.rfind(oid, 0, end)
    block = text[start if start >= 0 else 0:end]
    lines = [l.strip() for l in block.splitlines() if l.strip()]
    note = ""
    for k, l in enumerate(lines):
        if l.lower().startswith("customer note") and k + 1 < len(lines):
            note = lines[k + 1]
    items, cur, k = [], None, 0
    while k < len(lines):
        m = re.match(r"^(\d+)\s*x\s*(.*)$", lines[k], re.I)
        if not m:
            if cur and "promo item" in lines[k].lower():
                cur["promo"] = lines[k]
            k += 1
            continue
        qty, name = int(m.group(1)), m.group(2).strip()
        if not name and k + 1 < len(lines):
            k += 1
            name = lines[k]
        price = 0.0
        if k + 1 < len(lines):
            pm = re.search(r"SAR\s*([\d.,]+)", lines[k + 1])
            if pm:
                price = float(pm.group(1).replace(",", ""))
                k += 1
        if price > 0 or cur is None:
            cur = {"qty": qty, "name": name, "price": price, "options": [], "promo": ""}
            items.append(cur)
        else:
            cur["options"].append({"qty": qty, "name": name})
        k += 1
    return {"items": items, "note": note}

def read_details(page, oid):
    try:
        page.get_by_text(oid).first.click(timeout=5000)
        page.wait_for_function("document.body.innerText.includes('Total (VAT')", timeout=8000)
        page.wait_for_timeout(700)
        text = page.inner_text("body")
        data = parse_detail(text, oid)
        if not data or not data["items"]:
            open("keeta_item_debug.txt", "w", encoding="utf-8").write(text)
            print(f"  could not read items for {oid} (saved keeta_item_debug.txt)")
            return None
        return data
    except Exception as e:
        print(f"  order {oid}: {str(e).splitlines()[0]}")
        return None
    finally:
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

def check_keeta(page):
    page.goto(KEETA_URL)
    try:
        page.wait_for_function(r"/\b\d{16}\b/.test(document.body.innerText)", timeout=30000)
    except Exception:
        print("Keeta: no orders visible (empty list or not logged in).")
        return 0
    try:
        check_keeta_home(page)
    except Exception as e:
        print("Keeta home error:", str(e).splitlines()[0])
    page.wait_for_timeout(1500)
    rows = parse_keeta(page.inner_text("body"))
    opened = 0
    for r in rows:
        if r["id"] not in items_cache and opened < MAX_NEW_DETAILS:
            opened += 1
            d = read_details(page, r["id"])
            if d:
                items_cache[r["id"]] = d
        if r["id"] in items_cache:
            r.update(items_cache[r["id"]])
    for r in rows:
        requests.post(FLASK, json=r, timeout=10)
    return len(rows)

def check_keeta_home(page):
    page.goto("https://merchant.mykeeta.com/m/web/app/home")
    page.wait_for_function("document.body.innerText.includes('Est. earnings')", timeout=30000)
    page.wait_for_timeout(1000)
    t = page.inner_text("body")
    def num(label):
        m = re.search(re.escape(label) + r"\s*\n\s*([\d.,]+)\s*(?:\n\s*([-+]?[\d.]+%))?", t)
        return (float(m.group(1).replace(",", "")), m.group(2)) if m else (None, None)
    earn, earn_ch = num("Est. earnings")
    valid, valid_ch = num("Est. valid orders")
    requests.post("http://127.0.0.1:5001/api/overview", timeout=10, json={
        "store": "keeta", "earnings": earn, "earnings_change": earn_ch,
        "valid_orders": valid, "orders_change": valid_ch,
        "open_stores": (num("Open stores")[0] or 0), "busy_stores": (num("Busy stores")[0] or 0),
        "closed_stores": (num("Closed stores")[0] or 0),
    })
    print("Keeta home: earnings", earn, "valid orders", valid)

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
            print(f"[{time.strftime('%H:%M:%S')}] Keeta: synced {n} orders, items read for {len(items_cache)}")
        except Exception as e:
            print("Keeta error:", e)
        time.sleep(POLL_SECONDS)