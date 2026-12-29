from collectors.platforms.ninja.config import DEFAULT_ACC, SNAP
"""ninja: core."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.platforms.ninja.config import AR_DIGITS, AUTH_JS, AUTH_URL, BASE, CARD_ID, CARD_JS, CDP_URL, COLS, COOKIE_FILE, DATE_RE, FEES, FEE_NUM, FIXED, HOME_RE, ID_CELL, LANDING, MONEY, MONTH, NAV_ALL_JS, NAV_JS, ORDERS_RE, ORDER_STATUS_RE, POPUP_JS, REFUNDS_RE, REQUIRE_HUB, STORE, TABLE_JS, external_names, nav_links, nav_names, urls


def goto(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(1500)
    dismiss_popups(page)


def dismiss_popups(pg):
    for _ in range(3):
        closed = 0
        for f in pg.frames:
            try:
                closed += f.evaluate(POPUP_JS)
            except Exception:
                pass
        if not closed:
            return
        pg.wait_for_timeout(600)


def texts(pg):
    out = []
    for f in pg.frames:
        try:
            out.append(f.inner_text("body", timeout=3000))
        except Exception:
            pass
    return out


def save_debug(tag, pg, extra=None):
    try:
        body = "\n-----frame-----\n".join(texts(pg))
        if extra is not None:
            body += "\n-----parsed-----\n" + json.dumps(extra, ensure_ascii=False, indent=1)
        open(f"{SNAP}/{tag}.txt", "w", encoding="utf-8").write(body)
        pg.screenshot(path=f"{SNAP}/{tag}.png", full_page=True)
    except Exception:
        pass
    try:                                  # the page's HTML too, to see how its parts are built
        html = pg.content()
        for fr in pg.frames[1:]:
            try: html += "\n<!-----frame----->\n" + fr.content()
            except Exception: pass
        open(f"{SNAP}/{tag}.html", "w", encoding="utf-8").write(html)
    except Exception:
        pass


def to_float(s):
    s = (s or "").translate(AR_DIGITS)
    m = re.search(r"[-+]?\d[\d,]*(\.\d+)?", s)
    return float(m.group(0).replace(",", "")) if m else 0.0


def fees_from_lines(lines):
    """{"fee name": amount} for the FEES labels found in an order's text (amount on the line or the next one)."""
    out = {}
    lines = [l.strip() for l in lines if l and l.strip()]
    for name, rx in FEES.items():
        r = re.compile(rx, re.I)
        for i, l in enumerate(lines):
            m = r.search(l)
            if not m:
                continue
            rest = l[m.end():]
            v = FEE_NUM.search(rest) or (FEE_NUM.fullmatch(lines[i + 1]) if i + 1 < len(lines) else None) \
                or (FEE_NUM.search(lines[i + 1]) if i + 1 < len(lines) and len(lines[i + 1]) < 25 else None)
            if v:
                out[name] = abs(to_float(v.group(0)))
                break
    return out


def on_login_page(pg):
    if AUTH_URL.search(pg.url or "") or LANDING.search(pg.url or ""):
        return True
    for f in pg.frames:
        try:
            if f.evaluate(AUTH_JS):
                return True
        except Exception:
            pass
    return False


def page_ready(pg):
    """Real dashboard content is on screen (not a blank page or a loading spinner)."""
    try:
        return len(pg.inner_text("body", timeout=3000).strip()) > 150
    except Exception:
        return False


def logged_in(pg):
    return not on_login_page(pg) and page_ready(pg)


def wait_for_login(pg, open_portal=True):
    """Never reloads while you are typing your login or OTP."""
    if open_portal:
        goto(pg, BASE)
    # give the portal time to redirect to its login screen (single-page apps do this late)
    end = time.time() + 20
    while time.time() < end and not on_login_page(pg) and not page_ready(pg):
        pg.wait_for_timeout(1000)
    pg.wait_for_timeout(3000)
    if logged_in(pg):
        return
    print("In the Chrome window press Login (and enter the OTP if asked). "
          "The collector waits until the restaurant portal opens - no reloads.")
    ok = 0
    while ok < 4:               # must look logged in for ~12 seconds in a row
        pg.wait_for_timeout(3000)
        ok = ok + 1 if logged_in(pg) else 0
    print("Logged in.")


def save_cookies(ctx):
    try:
        json.dump(ctx.cookies(), open(COOKIE_FILE, "w", encoding="utf-8"))
    except Exception:
        pass


def load_cookies(ctx):
    """Restore the saved login. Session cookies (deleted when Chrome closes) get a 30-day expiry."""
    try:
        cookies = json.load(open(COOKIE_FILE, encoding="utf-8"))
    except Exception:
        return 0
    now = time.time()
    keep = []
    for c in cookies:
        if c.get("expires", -1) in (-1, None) or c["expires"] <= 0:
            c["expires"] = now + MONTH
        if c["expires"] > now:
            keep.append(c)
    try:
        ctx.add_cookies(keep)
    except Exception as e:
        print("could not restore login:", str(e)[:80])
        return 0
    return len(keep)


def nav_items(pg):
    for js in (NAV_JS, NAV_ALL_JS):                      # the sidebar first; any links outside tables if it finds too little
        items, seen = [], set()
        for f in pg.frames:
            try:
                for it in f.evaluate(js):
                    key = (it["text"], it["href"])
                    if key not in seen:
                        seen.add(key); items.append(it)
            except Exception:
                pass
        if len({i["text"] for i in items}) >= 3:
            return items
    return items


def discover(pg):
    """Find the orders / refunds / home pages from the portal's menu."""
    goto(pg, BASE)
    pg.wait_for_timeout(6000)
    items = nav_items(pg)
    json.dump(items, open(f"{SNAP}/nav.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    names = list(dict.fromkeys(i["text"] for i in items))
    nav_names[:] = [n.strip("\u200f ") for n in names]
    nav_links.clear()
    external_names.clear()
    for i in items:
        h = i.get("href") or ""
        n = i["text"].strip("\u200f ")
        if h.startswith("http") and not same_site(h):
            external_names.add(n)            # e.g. "مواد غذائية بالجملة" -> solstores.com: never opened
        elif h.startswith("http") and "#" not in h[-2:] and n not in nav_links:
            nav_links[n] = h
    print("Menu items found:", ", ".join(names) or "(none)")
    for key, rx, ex in (("orders", ORDERS_RE, REFUNDS_RE), ("refunds", REFUNDS_RE, None), ("home", HOME_RE, None)):
        hits = [i for i in items if rx.search(i["text"]) and not (ex and ex.search(i["text"]))]
        if key in FIXED:
            print(f"  {key}: {urls[key]} (fixed)")
            continue
        if not hits:
            print(f"  {key}: no menu item matched")
            continue
        hits.sort(key=lambda i: len(i["text"]))
        text = hits[0]["text"]
        same = [i for i in hits if i["text"] == text]
        if key == "home":
            goto(pg, BASE)
            pg.wait_for_timeout(5000)
            urls[key] = open_item(pg, text, [i.get("href", "") for i in same]) or BASE
            print(f"  home: '{text}' -> {urls[key]}")
            continue
        goto(pg, BASE)
        pg.wait_for_timeout(5000)
        urls[key] = open_item(pg, text, [i.get("href", "") for i in same])
        print(f"  {key}: '{text}' -> {urls[key] or 'could not open (see ' + SNAP + '/nav_fail_' + key + '.png)'}")
        if not urls[key]:
            save_debug("nav_fail_" + key, pg)


def is_home(url):
    u = (url or "").split("?")[0].split("#")[0].rstrip("/")
    return bool(LANDING.search(u + "/")) or u.endswith("/dashboard") or u.endswith("/home")


def body_head(pg):
    try:
        return pg.inner_text("body", timeout=3000)[:3000]
    except Exception:
        return ""


def open_item(pg, text, hrefs):
    """Returns the page URL, 'click:<text>' if the app does not change the URL, or None."""
    before_url, before_txt = pg.url, body_head(pg)
    real = [h for h in hrefs if h.startswith("http") and not h.endswith("#") and not is_home(h) and same_site(h)]
    if real:
        goto(pg, real[0])
        pg.wait_for_timeout(5000)
        return None if on_login_page(pg) else pg.url
    elif not click_menu(pg, text):
        return None
    pg.wait_for_timeout(6000)
    if pg.url.rstrip("/") != before_url.rstrip("/") and not is_home(pg.url):
        return pg.url
    if body_head(pg) != before_txt:
        return "click:" + text          # page changed but the address did not
    return None


def go(pg, key):
    """Open a page found by discover()."""
    target = urls[key]
    if target.startswith("click:"):
        goto(pg, BASE)
        pg.wait_for_timeout(5000)
        click_menu(pg, target[6:])
        pg.wait_for_timeout(5000)
    else:
        goto(pg, target)


def read_tables(pg, wait_ms=20000):
    end = time.time() + wait_ms / 1000
    while True:
        tables = []
        for f in pg.frames:
            try:
                tables += f.evaluate(TABLE_JS)
            except Exception:
                pass
        if tables or time.time() > end:
            return tables
        pg.wait_for_timeout(1000)


def map_columns(heads, fields):
    idx, used = {}, set()
    for field in fields:
        rx = re.compile(COLS[field], re.I)
        for i, h in enumerate(heads):
            if i not in used and rx.search(h or ""):
                idx[field] = i; used.add(i); break
    return idx


def rows_from_tables(tables, fields):
    out, seen = [], set()
    for t in tables:
        heads = t["heads"]
        idx = map_columns(heads, fields)
        for cells in t["rows"]:
            cell = lambda f: cells[idx[f]] if f in idx and idx[f] < len(cells) else ""
            raw_id = cell("id")
            m = ID_CELL.search(raw_id.translate(AR_DIGITS)) if raw_id else None
            if not m:   # no id column found: take the first cell that looks like an order number
                m = next((ID_CELL.search(c.translate(AR_DIGITS)) for c in cells
                          if ID_CELL.fullmatch(c.translate(AR_DIGITS).strip())), None)
            if not m:
                continue
            oid = m.group(1)
            if oid in seen:
                continue
            seen.add(oid)
            row = {"id": oid, "store": STORE, "raw": cells,
                   "columns": dict(zip(heads, cells)) if heads else {}}
            for f in fields:
                if f == "id":
                    continue
                v = cell(f)
                row[f] = to_float(v) if f in ("amount", "refund_amount") else v
            out.append(row)
    return out


def rows_from_cards(pg, fields):
    texts_ = []
    for f in pg.frames:
        try:
            texts_ += f.evaluate(CARD_JS)
        except Exception:
            pass
    out, seen = [], set()
    for t in texts_:
        m = CARD_ID.search(t)
        if not m:
            continue
        oid = m.group(1).translate(AR_DIGITS)
        if oid in seen:
            continue
        seen.add(oid)
        lines = [l.strip() for l in t.splitlines() if l.strip()]
        money = [to_float(a or b) for a, b in MONEY.findall(t)]
        row = {"id": oid, "store": STORE, "raw": lines[:15], "columns": {}}
        for f in fields:
            if f == "id":
                continue
            if f == "status":
                row[f] = next((l for l in lines if len(l) < 30 and ORDER_STATUS_RE.search(l)), "")
            elif f == "amount":
                row[f] = money[0] if money else 0.0
            elif f == "refund_amount":
                row[f] = money[-1] if money else 0.0
            elif f == "when":
                d = DATE_RE.search(t)
                row[f] = d.group(0) if d else ""
            elif f == "reason":
                row[f] = next((l.split(":", 1)[-1].strip() for l in lines
                               if re.search(r"reason|سبب|compensation|تعويض", l, re.I)), "")
            else:
                row[f] = ""
        out.append(row)
    return out


def wait_rows(pg, fields, timeout_ms=40000):
    """Keep reading until rows with an order number appear (the list loads after the page)."""
    try:
        pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    end = time.time() + timeout_ms / 1000
    tables = []
    while True:
        tables = read_tables(pg, 0)
        rows = rows_from_tables(tables, fields) or rows_from_cards(pg, fields)
        if rows:
            pg.wait_for_timeout(1500)            # let the rest of the list finish drawing
            tables = read_tables(pg, 0)
            return rows_from_tables(tables, fields) or rows_from_cards(pg, fields) or rows, tables
        if time.time() > end:
            return [], tables
        pg.wait_for_timeout(1500)


def _load(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}


def _save(path, data):
    try:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print("could not save", path, str(e)[:60])


def site_of(url):
    """jahez.net for restaurant-portal.jahez.net / portal.jahez.net, etc."""
    from urllib.parse import urlparse
    host = (urlparse(url or "").hostname or "").lower()
    return ".".join(host.split(".")[-2:])


def same_site(url):
    """Only the portal's own website is ever opened - never links to other sites (e.g. a wholesale shop)."""
    return bool(url) and site_of(url) == site_of(BASE)


def page_lines(pg):
    lines, seen = [], set()
    for t in texts(pg):
        for l in t.splitlines():
            l = l.strip()
            if l and l not in seen:
                seen.add(l); lines.append(l)
    return lines


def attach_hub_chrome(p):
    if not DEFAULT_ACC:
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

from collectors.platforms.ninja.menu import click_menu
