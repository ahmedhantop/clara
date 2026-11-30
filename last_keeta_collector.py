
import os, re, time, requests
from playwright.sync_api import sync_playwright

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
FLASK = "http://127.0.0.1:5001"
HOME = "https://merchant.mykeeta.com/m/web/app/home"
ORDERS = "https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list"
POLL = 30
SECTION_EVERY = 900
MAX_NEW_DETAILS = 6
MAX_TRIES = 3
SECTIONS = ["Performance", "TOP programme", "Financials", "Reviews", "Reports",
            "Store status", "Settings", "Menu", "Traffic boost", "My promotions", "Refund orders"]
PERF_TABS = ["Business", "Customers", "Promotions", "Services", "Items"]
PERIODS = ["Today", "Yesterday", "Last 7 days", "Last 30 days"]
items_cache, tries, click_pref = {}, {}, [None]
os.makedirs("keeta_snapshots", exist_ok=True)

def post(path, data):
    try:
        requests.post(FLASK + path, json=data, timeout=10)
    except Exception as e:
        print("Flask post failed:", str(e)[:80])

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
        open(f"keeta_snapshots/{tag}.txt", "w", encoding="utf-8").write(
            text or "\n-----frame-----\n".join(texts(pg)))
        pg.screenshot(path=f"keeta_snapshots/{tag}.png", full_page=True)
    except Exception:
        pass

# ---------- text helpers ----------
def clean_lines(t):
    i = t.find("Academy")
    if i >= 0:
        j = t.find("Notifications", i)
        if j >= 0:
            t = t[j + len("Notifications"):]
    for end in ("Privacy Policy", "Was this course helpful"):
        k = t.find(end)
        if k >= 0:
            t = t[:k]
    return [l.strip() for l in t.splitlines()
            if l.strip() and not re.match(r"^\d+(/\d+)? stores?$", l.strip())]

def merged_lines(pg):
    lines, seen = [], set()
    for t in texts(pg):
        for l in clean_lines(t):
            if l not in seen:
                seen.add(l); lines.append(l)
    return lines

def best_lines(pg):
    """Lines of the single frame with the most content (keeps repeated values like 0.00)."""
    best = []
    for t in texts(pg):
        ls = clean_lines(t)
        if len(ls) > len(best):
            best = ls
    return best

NUM = re.compile(r"^(SAR\s*)?[-+]?[\d.,]+\s*%?$")
PCT = re.compile(r"^[-+]?\d+(\.\d+)?%$")

def metrics(lines):
    out = []
    for i in range(len(lines) - 1):
        a, b = lines[i], lines[i + 1]
        if NUM.match(a) or not NUM.match(b) or len(a) > 60 or not re.search(r"[A-Za-z]", a):
            continue
        chg = lines[i + 2] if i + 2 < len(lines) and PCT.match(lines[i + 2]) and not PCT.match(b) else ""
        out.append({"label": a, "value": b, "change": chg})
    return out

def click_anywhere(pg, text, timeout=2500):
    for f in pg.frames:
        try:
            f.get_by_text(text, exact=True).first.click(timeout=timeout)
            return True
        except Exception:
            continue
    return False

# ---------- orders ----------
def parse_orders(text):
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
            "when": after[gmt] if gmt is not None else "",
            "amount": float(sar[0].replace(",", "")) if sar else 0.0,
            "earnings": float(sar[1].replace(",", "")) if len(sar) > 1 else 0.0,
        })
    return rows

TOTAL_RE = re.compile(r"Total\s*\(VAT", re.I)
DETAIL_RE = re.compile(r"Total\s*\(VAT|^\s*\d+\s*x\b", re.I | re.M)

def parse_detail(text, oid):
    m = TOTAL_RE.search(text)
    if not m:
        return None
    start = text.rfind(oid, 0, m.start())
    lines = [l.strip() for l in text[start if start >= 0 else 0:m.start()].splitlines() if l.strip()]
    note = ""
    for k, l in enumerate(lines):
        if l.lower().startswith("customer note") and k + 1 < len(lines):
            note = lines[k + 1]
    items, cur, k = [], None, 0
    while k < len(lines):
        mm = re.match(r"^(\d+)\s*x\s*(.*)$", lines[k], re.I)
        if not mm:
            if cur and "promo item" in lines[k].lower():
                cur["promo"] = lines[k]
            k += 1
            continue
        qty, name = int(mm.group(1)), mm.group(2).strip()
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

def find_detail(ctx):
    for pg in ctx.pages:
        for t in texts(pg):
            if DETAIL_RE.search(t):
                return pg, t
    return None, None

def strategies(page, oid):
    row = page.locator("tr", has_text=oid).first
    return {
        "status_cell": lambda: row.locator("td").nth(0).click(timeout=3000),
        "store_cell": lambda: row.locator("td").nth(2).click(timeout=3000),
        "id_text": lambda: page.get_by_text(oid).first.click(timeout=3000),
        "short_id": lambda: page.get_by_text("#" + oid[-4:]).first.click(timeout=3000),
        "row": lambda: row.click(timeout=3000),
    }

def cleanup(ctx, page, before):
    for pg in ctx.pages[before:]:
        try: pg.close()
        except Exception: pass
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
    except Exception:
        pass

def read_details(page, oid):
    ctx = page.context
    before = len(ctx.pages)
    todo = list(strategies(page, oid).items())
    if click_pref[0]:
        todo.sort(key=lambda kv: kv[0] != click_pref[0])
    for name, act in todo:
        try:
            act()
        except Exception:
            continue
        for _ in range(8):
            page.wait_for_timeout(400)
            pg, t = find_detail(ctx)
            if t:
                data = parse_detail(t, oid)
                if data and data["items"]:
                    click_pref[0] = name
                    print(f"  items read for {oid[-4:]} (click: {name})")
                    cleanup(ctx, page, before)
                    return data
                save_debug("detail_parse_fail", pg, t)
                cleanup(ctx, page, before)
                return None
        cleanup(ctx, page, before)
    return None

def collect_orders(page):
    goto(page, ORDERS)
    try:
        page.wait_for_function(r"/\b\d{16}\b/.test(document.body.innerText)", timeout=30000)
    except Exception:
        return 0
    page.wait_for_timeout(1500)
    rows = parse_orders(page.inner_text("body"))
    opened = fails = 0
    for r in rows:
        oid = r["id"]
        if oid not in items_cache and tries.get(oid, 0) < MAX_TRIES and opened < MAX_NEW_DETAILS and fails < 2:
            opened += 1
            tries[oid] = tries.get(oid, 0) + 1
            d = read_details(page, oid)
            if d:
                items_cache[oid] = d
                fails = 0
            else:
                fails += 1
                print(f"  could not open details for {oid}")
                if fails == 2:
                    save_debug("detail_fail", page)
        if oid in items_cache:
            r.update(items_cache[oid])
        post("/api/orders", r)
    return len(rows)

# ---------- home ----------
def collect_home(page):
    goto(page, HOME)
    page.wait_for_function("document.body.innerText.includes('Est. earnings')", timeout=30000)
    page.wait_for_timeout(1000)
    t = page.inner_text("body")
    def num(label):
        m = re.search(re.escape(label) + r"\s*\n\s*([\d.,]+)\s*(?:\n\s*([-+]?[\d.]+%))?", t)
        return (float(m.group(1).replace(",", "")), m.group(2)) if m else (None, None)
    e, ec = num("Est. earnings"); v, vc = num("Est. valid orders")
    post("/api/overview", {"store": "keeta", "earnings": e, "earnings_change": ec,
        "valid_orders": v, "orders_change": vc, "open_stores": num("Open stores")[0] or 0,
        "busy_stores": num("Busy stores")[0] or 0, "closed_stores": num("Closed stores")[0] or 0})

# ---------- sidebar sections ----------
def open_section(page, label):
    ctx = page.context
    for start in (HOME, ORDERS):
        goto(page, start)
        page.wait_for_timeout(3000)
        before = len(ctx.pages)
        try:
            page.get_by_text(label, exact=True).first.click(timeout=4000)
        except Exception:
            continue
        page.wait_for_timeout(7000)
        if len(ctx.pages) > before:
            return ctx.pages[-1], True
        return page, False
    return None, False

# ---------- performance: every tab x every period ----------
def parse_item_table(text):
    toks = [t.strip() for t in text.replace("\t", "\n").splitlines() if t.strip()]
    if "Average price" not in toks:
        return []
    i = toks.index("Average price") + 1
    while i < len(toks) and toks[i] in ("Value", "Change"):
        i += 1
    keys = ["stores", "exposure", "exposure_chg", "conv", "conv_chg", "cart", "cart_chg",
            "volume", "volume_chg", "avg_price", "price_chg"]
    rows = []
    while i + 11 < len(toks) and toks[i] != "Store list":
        vals = toks[i + 1:i + 12]
        if not (vals[0].isdigit() and vals[1].replace(",", "").isdigit()):
            break
        row = {"name": toks[i]}
        row.update(dict(zip(keys, vals)))
        rows.append(row)
        i += 12
    return rows

def read_item_rows(pg):
    def grab():
        for t in texts(pg):
            if "Brand item" in t:
                return parse_item_table(t)
        return []
    rows = grab()
    if click_anywhere(pg, "2"):
        pg.wait_for_timeout(1500)
        have = {r["name"] for r in rows}
        rows += [r for r in grab() if r["name"] not in have]
        click_anywhere(pg, "1")
    return rows

def collect_performance(page):
    pg, popup = open_section(page, "Performance")
    if pg is None:
        print("  performance: not found in sidebar")
        return
    data = {}
    for tab in PERF_TABS:
        if not click_anywhere(pg, tab):
            print(f"  performance tab '{tab}': not found")
            continue
        pg.wait_for_timeout(2000)
        data[tab] = {}
        for period in PERIODS:
            if not click_anywhere(pg, period):
                continue
            pg.wait_for_timeout(2500)
            lines = best_lines(pg)
            entry = {"metrics": metrics(lines), "lines": lines[:200]}
            if tab == "Items":
                entry["table"] = read_item_rows(pg)
            data[tab][period] = entry
        if not data[tab]:
            lines = best_lines(pg)
            data[tab]["Current"] = {"metrics": metrics(lines), "lines": lines[:200]}
        n = sum(len(v["metrics"]) for v in data[tab].values())
        print(f"  performance '{tab}': {len(data[tab])} periods, {n} metrics")
    save_debug("performance_last", pg)
    post("/api/keeta/performance", {"updated": time.strftime("%H:%M:%S"), "data": data})
    if popup:
        pg.close()

# ---------- menu: every category ----------
def parse_categories(lines):
    if "Categories" not in lines:
        return []
    out = []
    for l in lines[lines.index("Categories") + 1:]:
        if l.startswith("Make "):
            break
        if not NUM.match(l) and l not in out:
            out.append(l)
    return out

def parse_items(lines):
    start = 0
    for i, l in enumerate(lines):
        if l.endswith("Action"):
            start = i + 1
            break
    end = len(lines)
    for i in range(start, len(lines)):
        if lines[i] in ("Filter", "Reset", "Close") or lines[i].startswith("Copy menu"):
            end = i
            break
    items, cur, skip = [], None, False
    for l in lines[start:end]:
        low = l.lower()
        m = re.match(r"^(\d+)%\s*off$", low)
        if m:
            if cur: cur["discount"] = int(m.group(1))
            continue
        if low == "in progress":
            skip = True
            continue
        if NUM.match(l):
            if skip:
                skip = False
                continue
            v = float(re.sub(r"[^\d.]", "", l) or 0)
            if cur is not None:
                if cur["price"] is None: cur["price"] = v
                elif cur["original"] is None: cur["original"] = v
            continue
        if low == "recommended":
            if cur: cur["tag"] = "Recommended"
            continue
        if low in ("sar", "edit"):
            continue
        cur = {"name": l, "price": None, "original": None, "discount": None, "tag": ""}
        items.append(cur)
    return [i for i in items if i["price"] is not None]

def collect_menu(page):
    pg, popup = open_section(page, "Menu")
    if pg is None:
        print("  menu: not found in sidebar")
        return
    f = None
    for fr in pg.frames:
        try:
            if "Make available" in fr.inner_text("body", timeout=3000):
                f = fr
                break
        except Exception:
            pass
    if f is None:
        save_debug("menu_fail", pg)
        print("  menu: item list not found (saved keeta_snapshots/menu_fail.png/.txt)")
        return
    ml = merged_lines(pg)
    branch = ml[0] if ml else ""
    cats = parse_categories(clean_lines(f.inner_text("body")))
    items = []
    for c in cats:
        try:
            f.get_by_text(c, exact=True).first.click(timeout=4000)
            pg.wait_for_timeout(1500)
        except Exception as e:
            print(f"  menu category '{c}': {str(e).splitlines()[0]}")
            continue
        got = parse_items(clean_lines(f.inner_text("body")))
        try:
            vals = f.locator('[role="switch"]').evaluate_all("els => els.map(e => e.getAttribute('aria-checked'))")
            if len(vals) == len(got) and all(v in ("true", "false") for v in vals):
                for it, v in zip(got, vals):
                    it["available"] = (v == "true")
        except Exception:
            pass
        for it in got:
            it["category"] = c
            it["branch"] = branch
        items += got
        print(f"  menu '{c}': {len(got)} items")
    save_debug("menu_last", pg)
    post("/api/menu", {"store": "keeta", "items": items})
    if popup:
        pg.close()

def collect_sections(page):
    for label in SECTIONS:
        try:
            pg, popup = open_section(page, label)
            if pg is None:
                print(f"  '{label}': not found in sidebar")
                continue
            slug = re.sub(r"\W+", "_", label.lower())
            lines = merged_lines(pg)
            save_debug(slug, pg)
            post("/api/keeta/sections", {"name": label, "url": pg.url, "updated": time.strftime("%H:%M:%S"),
                                         "metrics": metrics(lines), "lines": lines[:400]})
            print(f"  '{label}': {len(lines)} lines, {len(metrics(lines))} metrics")
            if popup:
                pg.close()
        except Exception as e:
            print(f"  '{label}' error:", str(e).splitlines()[0])
    for fn in (collect_performance, collect_menu):
        try:
            fn(page)
        except Exception as e:
            print(f"  {fn.__name__} error:", str(e).splitlines()[0])

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    print("Keeta collector running. Keep this Chrome open. Ctrl+C to stop.")
    last_sections, fails = 0, 0
    while True:
        try:
            n = collect_orders(page)
            fails = 0
            print(f"[{time.strftime('%H:%M:%S')}] orders: {n}, items read: {len(items_cache)}")
        except Exception as e:
            fails += 1
            print("orders error:", str(e).splitlines()[0])
        try:
            collect_home(page)
        except Exception as e:
            print("home error:", str(e).splitlines()[0])
        if fails >= 3:
            print("3 failures in a row - opening a fresh tab")
            try:
                new = ctx.new_page(); page.close(); page = new
            except Exception as e:
                print(str(e)[:80])
            fails = 0
        if time.time() - last_sections > SECTION_EVERY:
            print("Collecting sidebar sections...")
            collect_sections(page)
            last_sections = time.time()
        time.sleep(POLL)
