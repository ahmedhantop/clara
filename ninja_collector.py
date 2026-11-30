import os, re, json, time, requests
from playwright.sync_api import sync_playwright

# Separate Chrome profile, so this can run at the same time as keeta_collector.py
PROFILE = os.path.expanduser("~/chrome-ninja-profile")
FLASK = "http://127.0.0.1:5001"
# the logged-in portal (the public site at ananinja.com/ and /en/ is only a landing page)
BASE = "https://restaurant-portal.ananinja.com/restaurants/orders_receiving"
ORDERS_URL = "https://restaurant-portal.ananinja.com/restaurants/orders"
LANDING = re.compile(r"ananinja\.com/?((en|ar)/?)?(\?.*)?$", re.I)
STORE = "ninja"
POLL = 30
REFUND_EVERY = 300          # refunds checked every 5 min (right after orders)
SNAP = "ninja_snapshots"
os.makedirs(SNAP, exist_ok=True)

# menu names to look for (English + Arabic); the first run prints every menu item it finds
ORDERS_RE = re.compile(r"\border(s| history)?\b|الطلبات|سجل الطلبات|طلبات", re.I)
REFUNDS_RE = re.compile(r"refund|return|استرجاع|استرداد|مرتجع|المرتجعات|تعويض", re.I)
HOME_RE = re.compile(r"^(home|dashboard|overview)$|الرئيسية|لوحة التحكم|نظرة عامة", re.I)

urls = {"home": None, "orders": ORDERS_URL, "refunds": None}
FIXED = {"orders"}          # pages with a known address: never guessed from the menu
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")

def post(path, data):
    try:
        r = requests.post(FLASK + path, json=data, timeout=10)
        if r.status_code >= 400:
            print(f"Flask {path} -> {r.status_code}")
    except Exception as e:
        print("Flask post failed:", str(e)[:80])

def goto(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(1500)
    dismiss_popups(page)

# Welcome / notice pop-ups cover the page and swallow every click (Ninja: "Welcome to Ninja").
# Only "close" controls inside a pop-up are clicked - never "Get Started" or anything that acts.
POPUP_JS = r"""() => {
  const CLOSE = /^(close|dismiss|got it|later|not now|skip|no thanks|×|✕|x|إغلاق|اغلاق|لاحقاً|لاحقا|تخطي)$/i;   // never OK / Yes / Confirm
  const boxes = [...document.querySelectorAll('[role="dialog"], [role="alertdialog"], [aria-modal="true"], .modal, [class*="modal" i], [class*="popup" i], [class*="dialog" i], [class*="toast" i], [class*="notice" i], [class*="alert" i]')]
    .filter(b => b.offsetParent !== null || getComputedStyle(b).position === 'fixed');
  let n = 0;
  for (const b of boxes) {
    const btns = [...b.querySelectorAll('button, [role="button"], a, span, i, svg')].filter(e => {
      if (e.offsetParent === null && getComputedStyle(e).position !== 'fixed') return false;
      const t = (e.innerText || e.getAttribute('aria-label') || e.getAttribute('title') || '').trim();
      const cls = String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className || '');
      return CLOSE.test(t) || /close|dismiss/i.test(e.getAttribute('aria-label') || '') || /(^|[-_ ])close([-_ ]|$)|btn-close/i.test(cls);
    });
    const btn = btns.find(e => /^(close|إغلاق|اغلاق)$/i.test((e.innerText || '').trim())) || btns[0];
    if (btn) { (btn.closest('button, [role="button"], a') || btn).click(); n++; }
  }
  return n;
}"""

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

# ---------- login ----------
# URL words that mean "you are on a login / OTP screen"
AUTH_URL = re.compile(r"login|log-in|signin|sign-in|/auth|otp|verify|verification|sso|password|تسجيل", re.I)
# inputs that only exist on login / OTP screens
AUTH_JS = r"""() => !!document.querySelector(
  'input[type="password"], input[autocomplete="one-time-code"], input[type="tel"], input[type="email"],' +
  'input[name*="otp" i], input[id*="otp" i], input[name*="code" i], input[placeholder*="code" i],' +
  'input[name*="phone" i], input[name*="mobile" i], input[maxlength="1"]')"""


# ---------- fees shown on an order (summed into cards on Home) ----------
EPAY = r"رسوم\s*الدفع\s*ال[اإ]?لكترون[يى]|online\s*payment\s*fee|e-?payment\s*fee|payment\s*processing\s*fee"
FEES = {"الرسوم الثابتة": r"الرسوم\s*الثابتة|fixed\s*fee", "رسوم ال OLP": r"رسوم\s*(ال)?\s*OLP|OLP\s*fee", "العمولة": r"عمولة|commission"}
FEE_NUM = re.compile(r"[-+]?\s*(?:SAR|SR|ر\.?\s?س|﷼)?\s*([\d٠-٩][\d٠-٩.,٫٬]*)")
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

# ---------- keep the login between runs ----------
COOKIE_FILE = os.path.join(SNAP, "cookies.json")
MONTH = 30 * 24 * 3600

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

# ---------- navigation ----------
NAV_JS = r"""() => [...document.querySelectorAll('nav a[href], aside a[href], [role="navigation"] a[href], [class*="sidebar" i] a[href], ' +
                                                 '[role="menuitem"], nav li, aside li, [class*="menu"] li')]
  .filter(e => !e.closest('table, [role="table"], [role="grid"], main [class*="card" i]'))   // never links inside lists of orders
  .map(e => ({text: (e.innerText || '').trim().split('\n')[0].trim(), href: e.href || ''}))
  .filter(x => x.text && x.text.length < 40 && !/^#?\s*\d{4,}$/.test(x.text))"""

NAV_ALL_JS = r"""() => [...document.querySelectorAll('a[href]')]
  .filter(e => !e.closest('table, [role="table"], [role="grid"]'))
  .map(e => ({text: (e.innerText || '').trim().split('\n')[0].trim(), href: e.href || ''}))
  .filter(x => x.text && x.text.length < 40 && !/^#?\s*\d{4,}$/.test(x.text))"""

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

def click_menu(pg, text):
    """Click the VISIBLE menu entry with this text (portals often keep hidden copies)."""
    dismiss_popups(pg)
    for f in pg.frames:
        for loc in (f.get_by_role("link", name=text, exact=True),
                    f.get_by_role("menuitem", name=text, exact=True),
                    f.get_by_text(text, exact=True)):
            try:
                n = loc.count()
            except Exception:
                continue
            for i in range(n):
                el = loc.nth(i)
                try:
                    if el.is_visible():
                        el.click(timeout=4000)
                        return True
                except Exception:
                    continue
    # last resort: fire a click on a hidden copy (works for most single-page-app links)
    for f in pg.frames:
        try:
            loc = f.get_by_text(text, exact=True)
            if loc.count():
                loc.first.dispatch_event("click")
                return True
        except Exception:
            continue
    return False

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

# ---------- tables ----------
TABLE_JS = r"""() => {
  const out = [];
  const txt = e => (e.innerText || '').trim().replace(/\s*\n\s*/g, ' | ');
  document.querySelectorAll('table').forEach(t => {
    let heads = [...t.querySelectorAll('thead th, thead td')].map(txt);
    let rows = [...t.querySelectorAll('tbody tr')].map(r => [...r.querySelectorAll('td')].map(txt));
    if (!heads.length && rows.length) heads = [...t.querySelectorAll('tr:first-child th')].map(txt);
    rows = rows.filter(r => r.length > 1);
    if (rows.length) out.push({heads, rows});
  });
  document.querySelectorAll('[role="table"], [role="grid"]').forEach(t => {
    const heads = [...t.querySelectorAll('[role="columnheader"]')].map(txt);
    const rows = [...t.querySelectorAll('[role="row"]')]
      .map(r => [...r.querySelectorAll('[role="cell"], [role="gridcell"]')].map(txt))
      .filter(r => r.length > 1);
    if (rows.length) out.push({heads, rows});
  });
  return out;
}"""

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

COLS = {
    "id":            r"order\s*(id|no|number|#)|^#$|^id$|رقم\s*الطلب|^رقم$|^الطلب$|^الطلب\s*#?$",
    "status":        r"status|state|الحالة|حالة",
    "refund_amount": r"refund|compensat|المسترد|الاسترداد|الاسترجاع|التعويض",
    "amount":        r"total|amount|price|value|subtotal|المبلغ|الإجمالي|الاجمالي|المجموع|القيمة|السعر",
    "when":          r"date|time|created|placed|التاريخ|الوقت|وقت",
    "customer_name": r"customer|client|العميل|اسم",
    "reason":        r"reason|السبب|سبب",
    "restaurant":    r"restaurant|brand|vendor|^store$|store\s*name|المطعم|المتجر|العلامة",
    "branch":        r"branch|location|outlet|الفرع|فرع",
}

def map_columns(heads, fields):
    idx, used = {}, set()
    for field in fields:
        rx = re.compile(COLS[field], re.I)
        for i, h in enumerate(heads):
            if i not in used and rx.search(h or ""):
                idx[field] = i; used.add(i); break
    return idx

ID_CELL = re.compile(r"#?\s*([A-Za-z]{0,4}-?\d{4,})")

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

# orders shown as cards / list items instead of a table
CARD_JS = r"""() => {
  const ID = /(?:#|order\s*(?:no\.?|number|id)?\s*[:#]?|رقم\s*الطلب\s*[:#]?)\s*([0-9٠-٩]{4,})/gi;
  const ids = t => new Set([...(t || '').matchAll(ID)].map(m => m[1]));
  const out = [];
  for (const e of document.querySelectorAll('body *')) {
    if (!e.offsetParent && e.tagName !== 'BODY') continue;          // hidden
    const t = e.innerText || '';
    if (t.length > 1500 || ids(t).size !== 1) continue;
    const p = e.parentElement;
    if (p && p !== document.body && ids(p.innerText).size === 1) continue;   // keep the whole card
    out.push(t);
  }
  return out;
}"""
MONEY = re.compile(r"(?:SAR|SR|ر\.?\s?س|﷼)\s*([0-9٠-٩][0-9٠-٩.,٫٬]*)|([0-9٠-٩][0-9٠-٩.,٫٬]*)\s*(?:SAR|SR|ر\.?\s?س|﷼)", re.I)
CARD_ID = re.compile(r"(?:#|order\s*(?:no\.?|number|id)?\s*[:#]?|رقم\s*الطلب\s*[:#]?)\s*([0-9٠-٩]{4,})", re.I)
DATE_RE = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}(?:[ ,T]+\d{1,2}:\d{2}(?:\s*[AP]M)?)?|\d{1,2}:\d{2}\s*(?:[AP]M)?", re.I)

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

# ---------- order details (dishes in each order) ----------
ORDER_PAGE = "https://restaurant-portal.ananinja.com/restaurants/orders/{id}"
MAX_NEW_DETAILS = 6                 # order pages opened per round
MENU_FROM_ORDERS = True             # Ninja has no menu page: its dishes come from the order pages
DETAILS_FILE = os.path.join(SNAP, "order_details.json")
DISHES_FILE = os.path.join(SNAP, "dishes.json")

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

order_details, detail_tries = _load(DETAILS_FILE), {}   # orders already read are not opened again
dishes = {}   # rebuilt from the saved orders below (drops lines read wrongly by older versions)                            # "restaurant|dish" -> name, price, restaurant, branches

def restaurant_of(branch):
    """'Burger Diwany - Jeddah - Al Murjan (Cloud Inside Beefo)' -> 'Burger Diwany'"""
    return re.split(r"\s+[-–]\s+", branch or "")[0].strip()

def learn_dishes(detail, restaurant=""):
    """Add the dishes of one order to the dish list. Returns True when something new was learned."""
    rest = restaurant or restaurant_of(detail.get("branch", ""))
    rest = re.sub(r"\s*[-–]\s*#\s*\d+\s*$", "", rest).strip()
    changed = False
    for it in detail.get("items", []):
        if not 1 <= int(it.get("qty") or 1) <= 500 or not it.get("name"):
            continue                      # an ID read as a quantity: not a dish
        key = f"{rest}|{it['name']}"
        d = dishes.get(key)
        if not d:
            dishes[key] = d = {"name": it["name"], "restaurant": rest, "price": it["price"], "branches": []}
            changed = True
        if it["price"] and d["price"] != it["price"]:
            d["price"] = it["price"]; changed = True
        br = detail.get("branch", "")
        if br and br not in d["branches"]:
            d["branches"].append(br); changed = True
        d["last_seen"] = time.strftime("%Y-%m-%d")
    return changed

def post_menu_from_dishes():
    items = [{"name": d["name"], "category": "From orders", "price": d["price"], "original": None, "discount": None,
              "available": None, "restaurant": d["restaurant"], "branch": "", "branches": d["branches"], "tag": ""}
             for d in dishes.values()]
    if items:
        post("/api/menu", {"store": STORE, "items": items})
        print(f"  menu: {len(items)} dishes (from orders)")

for _d in order_details.values():      # dish list from orders read in earlier runs
    learn_dishes(_d)
DETAIL_COLS = [                     # checked in this order ("النوع" is not the product name)
    ("variant", r"^(type|variant|variation)$|^النوع$"),
    ("qty",   r"qty|quantity|الكمية|العدد"),
    ("unit",  r"unit\s*price|سعر\s*الوحدة"),
    ("total", r"total|cost|amount|الكلفة|التكلفة|الإجمالي|المبلغ"),
    ("name",  r"product|item|name|المنتجات|المنتج|الصنف|الاسم"),
]

def label_value(lines, labels):
    for i, l in enumerate(lines[:-1]):
        if l.strip() in labels:
            return lines[i + 1].strip()
    return ""

def read_order_detail(pg, oid):
    goto(pg, ORDER_PAGE.format(id=oid))
    try:
        pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception:
        pass
    end = time.time() + 15
    while True:
        for t in read_tables(pg, 0):
            heads = t["heads"]
            idx, used = {}, set()
            for field, rx in DETAIL_COLS:
                r = re.compile(rx, re.I)
                for i, h in enumerate(heads):
                    if i not in used and r.search((h or "").strip()):
                        idx[field] = i; used.add(i); break
            if "name" not in idx or "qty" not in idx:
                continue
            items = []
            for cells in t["rows"]:
                cell = lambda f: cells[idx[f]].strip() if f in idx and idx[f] < len(cells) else ""
                name = cell("name").split(" | ")[0].strip()
                variant = cell("variant").split(" | ")[0].strip()
                if variant and variant != name and variant != "-":   # e.g. a size: "Chicken Burger (Large)"
                    name = f"{name} ({variant})"
                qty = int(to_float(cell("qty")) or 1)
                if not 1 <= qty <= 500:          # an ID or code read as a quantity: not a dish line
                    continue
                unit = to_float(cell("unit")) or (to_float(cell("total")) / qty if qty else 0.0)
                if name:
                    items.append({"qty": qty, "name": name, "price": round(unit, 2), "options": [], "promo": ""})
            if items:
                lines = page_lines(pg)
                return {"items": items, "fees": fees_from_lines(lines), "branch": label_value(lines, ("الفرع", "Branch")),
                        "payment": label_value(lines, ("وسيلة الدفع", "Payment method", "Payment Method"))}
        if time.time() > end:
            save_debug("order_detail_fail", pg)
            return None
        pg.wait_for_timeout(1500)

# ---------- orders ----------
def collect_orders(page):
    if not urls["orders"]:
        discover(page)
        if not urls["orders"]:
            return 0
    go(page, "orders")
    rows, tables = wait_rows(page, ["id", "status", "amount", "when", "restaurant", "branch", "customer_name"])
    if not rows:
        save_debug("orders_empty", page, tables)
        print(f"  orders page read but no rows - see {SNAP}/orders_empty.png")
        return 0
    save_debug("orders_last", page, rows[:5])
    opened, new_dishes = 0, False
    for r in rows:                                   # open new orders to read their dishes
        oid = r["id"]
        if oid in order_details or detail_tries.get(oid, 0) >= 3 or opened >= MAX_NEW_DETAILS:
            continue
        opened += 1
        detail_tries[oid] = detail_tries.get(oid, 0) + 1
        try:
            d = read_order_detail(page, oid)
        except Exception as e:
            print(f"  order {oid}: details not read ({str(e).splitlines()[0][:60]})")
            d = None
        if d:
            order_details[oid] = d
            print(f"  order {oid}: {len(d['items'])} dish(es)")
            if learn_dishes(d, r.get("restaurant", "")):
                new_dishes = True
    if opened:
        _save(DETAILS_FILE, dict(list(order_details.items())[-3000:]))   # keep the latest 3000 orders
    if new_dishes:
        _save(DISHES_FILE, dishes)
        post_menu_from_dishes()                      # the dashboard menu updates straight away
    for r in rows:
        r.setdefault("earnings", 0.0)
        d = order_details.get(r["id"])
        if d:
            r["items"] = d["items"]
            if d.get("fees"):
                r["fees"] = d["fees"]
            if not r.get("branch") and d.get("branch"):
                r["branch"] = d["branch"]
        post("/api/orders", r)
    return len(rows)

# ---------- refunds ----------
def collect_refunds(page):
    if not urls["refunds"]:
        discover(page)
        if not urls["refunds"]:
            print("  refunds: no refunds page found in the menu (see ninja_snapshots/nav.json)")
            return 0, 0
    go(page, "refunds")
    rows, tables = wait_rows(page, ["id", "status", "reason", "when", "refund_amount", "amount", "restaurant", "branch"], 25000)
    if not rows:
        save_debug("refunds_empty", page, tables)
        print(f"  refunds page read but no rows - see {SNAP}/refunds_empty.png")
        return 0, 0
    save_debug("refunds_last", page, rows[:5])
    n = 0
    for r in rows:
        looks_like_order = not r.get("reason") and ORDER_STATUS_RE.search(r.get("status", "") or "")
        if looks_like_order:            # an Order History row, not a compensation
            o = {k: v for k, v in r.items() if k not in ("reason", "refund_amount")}
            o.setdefault("earnings", 0.0)
            post("/api/orders", o)
            continue
        r["order_amount"] = r.pop("amount", 0.0)
        if not r.get("refund_amount"):
            r["refund_amount"] = r["order_amount"]
        post("/api/refunds", r)
        n += 1
    return n, 0

ORDER_STATUS_RE = re.compile(r"complet|deliver|cancel|accept|prepar|picked|on the way|ready|"
                             r"مكتمل|تم التوصيل|ملغي|قيد", re.I)
SECTION_EVERY = 900
SKIP_SECTIONS = re.compile(r"help|setting|logout|log out|sign out|financing|wholesale|old system|"
                           r"الإعدادات|المساعدة|تسجيل الخروج|بالجملة|النظام القديم", re.I)

def site_of(url):
    """jahez.net for restaurant-portal.jahez.net / portal.jahez.net, etc."""
    from urllib.parse import urlparse
    host = (urlparse(url or "").hostname or "").lower()
    return ".".join(host.split(".")[-2:])

def same_site(url):
    """Only the portal's own website is ever opened - never links to other sites (e.g. a wholesale shop)."""
    return bool(url) and site_of(url) == site_of(BASE)
# the portal pages worth reading for Reports (everything else in the sidebar is left alone)
REPORT_PAGES = re.compile(r"^(reports?|orders report|التقارير|تقرير الطلبات)$", re.I)

def wanted_section(name):
    n = (name or "").strip("\u200f ")
    if not n or re.fullmatch(r"#?\s*\d{4,}", n) or SKIP_SECTIONS.search(n):
        return False
    return bool(REPORT_PAGES.search(n) or MENU_NAME_RE.search(n))

nav_names = []
nav_links = {}          # menu entry -> its link (opened directly, no clicking through pop-ups)
external_names = set()  # menu entries that lead to other websites (skipped)
left_portal = set()     # entries whose click left the portal once: never clicked again while running

def page_lines(pg):
    lines, seen = [], set()
    for t in texts(pg):
        for l in t.splitlines():
            l = l.strip()
            if l and l not in seen:
                seen.add(l); lines.append(l)
    return lines

def section_metrics(lines):
    out = []
    for i in range(len(lines) - 1):
        a, b = lines[i], lines[i + 1]
        if NUM_LINE.match(a) or not NUM_LINE.match(b) or len(a) > 60:
            continue
        chg = lines[i + 2] if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", lines[i + 2]) else ""
        out.append({"label": a, "value": b, "change": chg})
    return out

# ---------- menu items ----------
MENU_NAME_RE = re.compile(r"menu|products|القائمة|المنيو|قائمة الطعام|المنتجات", re.I)
MENU_JS = r"""() => {
  const PRICE = /\(?\s*(?:SAR|SR|ر\.?\s?س|﷼)\s*\)?\s*[0-9٠-٩][0-9٠-٩.,٫٬]*|[0-9٠-٩][0-9٠-٩.,٫٬]*\s*\(?\s*(?:SAR|SR|ر\.?\s?س|﷼)\s*\)?|(?<![\d.,٫])[0-9٠-٩]{1,4}[.٫][0-9٠-٩]{2}(?![\d.,٫])/gi;
  const count = t => ((t || '').match(PRICE) || []).length;
  const CAT_CLASS = /categor|section-title|group-title|menu-section|section-header/i;
  const HEAD_SEL = 'h1, h2, h3, h4, [role="heading"], [class*="categor" i], [class*="section-title" i]';
  // text with a line break at every element boundary (inline <span>s would otherwise run together)
  const txt = el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); const parts = [];
    while (w.nextNode()) { const n = w.currentNode, v = n.nodeValue.trim(), p = n.parentElement;
      if (v && p && !/^(SCRIPT|STYLE)$/.test(p.tagName) && p.offsetParent !== null) parts.push(v); }
    return parts.join('\n'); };
  const hasName = t => t.replace(PRICE, '').replace(/SAR|SR|ر\.?\s?س|﷼/gi, '').replace(/[^\p{L}]/gu, '').length >= 2;
  // a child that is a whole item (has a price AND a name), not just a price label
  const itemLike = ch => { const t = txt(ch); return count(t) > 0 && t.replace(PRICE, '').replace(/[^\p{L}]/gu, '').replace(/SAR|SR/gi, '').length > 2; };
  const out = []; let cat = '';
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('nav, aside, header, [role="navigation"]')) continue;     // skip the portal sidebar
    if (e.hasAttribute('data-hub-name')) { cat = e.getAttribute('data-hub-name'); continue; }
    const t = txt(e).trim();
    const isHead = /^H[1-4]$/.test(e.tagName) || e.getAttribute('role') === 'heading' ||
                   (CAT_CLASS.test(e.className || '') && e.children.length <= 2);
    if (isHead && t && t.length < 60 && !count(t) && !t.includes('\n')) { cat = t.replace(/\s*\(\d+\)\s*$/, ''); continue; }
    if (!e.offsetParent) continue;
    const c = count(t);
    if (c < 1 || c > 2 || t.length > 600) continue;
    if (e.querySelector(HEAD_SEL)) continue;                                   // a section, not an item
    if ([...e.children].filter(itemLike).length >= 2) continue;               // a list of items
    // needs a name next to the price (a bare "SAR 20" label is not a dish)
    if (!hasName(t)) continue;
    // the SMALLEST block holding a name and the price is the dish: skip blocks that contain one
    // (a category with its dishes, a page with a "Back" link around a single dish, a wrapper)
    if ([...e.querySelectorAll('*')].some(d => { const dt = txt(d); return count(dt) === c && hasName(dt); })) continue;
    const sw = e.querySelector('[role="switch"], input[type="checkbox"]');
    let on = null;
    if (sw) on = sw.getAttribute('aria-checked') !== null ? sw.getAttribute('aria-checked') === 'true' : !!sw.checked;
    out.push({text: t, cat, on});
  }
  return out;
}"""
PRICE_TXT = re.compile(r"\(?\s*(?:SAR|SR|ر\.?\s?س|﷼)\s*\)?\s*([0-9٠-٩][0-9٠-٩.,٫٬]*)|([0-9٠-٩][0-9٠-٩.,٫٬]*)\s*\(?\s*(?:SAR|SR|ر\.?\s?س|﷼)\s*\)?|(?<![\d.,٫])([0-9٠-٩]{1,4}[.٫][0-9٠-٩]{2})(?![\d.,٫])", re.I)
NOT_NAME = re.compile(r"^([-–—_.·]+|\(?SAR\)?|ظاهر|غير ظاهر|مخف[يى]|مخف[يى]\s*جزئي[اًا]*|visible|hidden|partly hidden|partially hidden|"
                      r"SAR|SR|ر\.?\s?س|﷼|edit|تعديل|available|unavailable|sold out|in stock|out of stock|"
                      r"متوفر|غير متوفر|نفذ|recommended|popular|new|جديد|\d+\s*%.*|[-+]?[\d٠-٩.,٫٬\s]+)$", re.I)
OFF_RE = re.compile(r"sold out|unavailable|out of stock|غير متوفر|نفذ|نفدت", re.I)
PARTLY_RE = re.compile(r"^(مخف[يى]\s*جزئي[اًا]*|partly hidden|partially hidden|partially available)$", re.I)
HIDDEN_RE = re.compile(r"^(مخف[يى]|غير ظاهر|hidden|not visible)$", re.I)
SHOWN_RE = re.compile(r"^(ظاهر|visible|shown)$", re.I)

def parse_menu_cards(cards):
    items, seen = [], set()
    for c in cards:
        t = c["text"]
        prices = [to_float(a or b or d) for a, b, d in PRICE_TXT.findall(t)]
        prices = [p for p in prices if p > 0]
        if not prices:
            continue
        lines = [l.replace("\u200b", "").replace("\u200f", "").strip() for l in t.splitlines()]
        lines = [l for l in lines if l]
        core = lambda l: re.sub(r"^[^\w\u0600-\u06FF]+|[^\w\u0600-\u06FF]+$", "", l)
        name = next((l for l in lines if len(l) <= 80 and not PRICE_TXT.search(l) and not NOT_NAME.match(l)
                     and core(l) and not NOT_NAME.match(core(l))), "")
        if not name:
            continue
        key = (name, c.get("cat", ""))
        if key in seen:
            continue
        seen.add(key)
        price = prices[0]
        original = prices[1] if len(prices) > 1 and prices[1] > price else None
        if len(prices) > 1 and prices[1] < price:          # old price shown first
            price, original = prices[1], prices[0]
        disc = re.search(r"(\d+)\s*%", t)
        avail, tag = (False if OFF_RE.search(t) else c.get("on")), ""   # "Sold out" wins over a toggle
        if avail is not False:
            words = [re.sub(r"^[^\w\u0600-\u06FF]+|[^\w\u0600-\u06FF]+$", "", l) for l in lines]   # drop ◐ 👁 icons
            if any(PARTLY_RE.match(w) for w in words):
                avail, tag = None, "Partly hidden"
            elif any(HIDDEN_RE.match(w) for w in words):
                avail = False
            elif any(SHOWN_RE.match(w) for w in words):
                avail = True
        items.append({"name": name, "category": c.get("cat") or "", "price": price, "original": original,
                      "discount": int(disc.group(1)) if disc and original else None,
                      "available": avail, "branch": "", "tag": tag})
    return items

# ---- way 1: product tables (Ninja "Products"), all pages ----
MENU_COLS = [   # checked in this order, so "اسم التصنيف" is taken as the category, not the dish name
    ("category", r"categor|section|التصنيف|الفئة|القسم"),
    ("price",    r"price|السعر"),
    ("status",   r"status|availab|visib|active|الحالة|متوفر|الظهور|التوفر"),
    ("branch",   r"branch|الفرع"),
    ("name",     r"name|item|product|dish|meal|اسم|الصنف|المنتج|الوجبة|المنتجات"),
]
STATUS_OFF = re.compile(r"inactive|hidden|unavailable|disabled|sold out|off|غير|متوقف|مخفي|نفذ", re.I)
STATUS_ON = re.compile(r"active|available|visible|enabled|on|متوفر|ظاهر|مفعل|نشط", re.I)

def menu_from_tables(pg):
    items = []
    for t in read_tables(pg, 0):
        heads = t["heads"]
        idx, used = {}, set()
        for field, rx in MENU_COLS:
            r = re.compile(rx, re.I)
            for i, h in enumerate(heads):
                if i not in used and r.search(h or ""):
                    idx[field] = i; used.add(i); break
        if "name" not in idx or "price" not in idx:
            continue
        for cells in t["rows"]:
            cell = lambda f: cells[idx[f]].strip() if f in idx and idx[f] < len(cells) else ""
            name, price = cell("name").split(" | ")[0].strip(), to_float(cell("price"))
            if not name or price <= 0:
                continue
            st = cell("status")
            avail = False if STATUS_OFF.search(st) else (True if st and STATUS_ON.search(st) else None)
            items.append({"name": name, "category": cell("category"), "price": price, "original": None,
                          "discount": None, "available": avail, "branch": cell("branch"), "tag": ""})
    return items

# ---- paging and page size (harmless controls only) ----
PAGER_JS = r"""() => {
  document.querySelectorAll('[data-hub-next]').forEach(e => e.removeAttribute('data-hub-next'));
  const NEXT = /^(»|›|>|next|next page|التالي|الصفحة التالية)$/i;
  const c = [...document.querySelectorAll('button, a, li, span, [role="button"]')].filter(e => {
    if (e.offsetParent === null || e.closest('nav, aside')) return false;
    const t = (e.innerText || '').trim(), al = e.getAttribute('aria-label') || '';
    if (!(NEXT.test(t) || /next/i.test(al))) return false;
    const off = e.disabled || e.getAttribute('aria-disabled') === 'true' || /disabled/i.test(e.className || '') ||
                /disabled/i.test((e.parentElement && e.parentElement.className) || '');
    return !off;
  });
  if (!c.length) return false;
  c[c.length - 1].setAttribute('data-hub-next', '1');
  return true;
}"""

def page_signature(pg):
    try:
        return hash(pg.inner_text("body", timeout=3000)[-4000:])
    except Exception:
        return None

def next_page(pg, seen):
    """Go to the next page of a list; False when there is none (or it shows nothing new)."""
    try:
        if not pg.evaluate(PAGER_JS):
            return False
        pg.locator('[data-hub-next="1"]').first.click(timeout=3000)
    except Exception:
        return False
    pg.wait_for_timeout(1800)
    sig = page_signature(pg)
    if sig in seen:
        return False
    seen.add(sig)
    return True

def biggest_page_size(pg):
    """Lists that show 5/10/20 per page: pick the largest so fewer pages are needed."""
    try:
        for sel in pg.locator("select").all():
            opts = [o.strip() for o in sel.locator("option").all_inner_texts()]
            nums = [int(o) for o in opts if o.isdigit()]
            # only a "rows per page" box: every option is a usual page size
            if len(nums) >= 2 and len(nums) == len(opts) and set(nums) <= {5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 200}:
                sel.select_option(label=str(max(nums)))
                pg.wait_for_timeout(1500)
    except Exception:
        pass

# ---- way 2: collapsed categories (Jahez "Chicken 15 items", HungerStation "Meals / 10 Products") ----
# Only the category NAME (or its expand arrow) is ever clicked - never visibility badges (ظاهر),
# switches, ⋮ menus or buttons such as Add / Edit / Save / إضافة / تعديل.
CATS_JS = r"""() => {
  document.querySelectorAll('[data-hub-cat],[data-hub-row]').forEach(e => ['data-hub-cat', 'data-hub-row', 'data-hub-name', 'data-hub-count'].forEach(a => e.removeAttribute(a)));
  const WORDS = '(items?|products?|dishes|meals?|منتجات|منتج|عناصر|عنصر|أصناف|صنف|وجبات|وجبة)';
  const COUNT_ONLY = new RegExp('^\\(?\\s*(\\d+)\\s*' + WORDS + '\\s*\\)?$', 'i');
  const WITH_NAME = new RegExp('^(.{1,60}?)\\s*\\(?\\s*(\\d+)\\s*' + WORDS + '\\s*\\)?$', 'i');
  const NOT_NAME = /^(\d+|ظاهر|غير ظاهر|visible|hidden|active|inactive|⋮|…|\.\.\.|edit|تعديل|حذف|delete|اضافة|إضافة|add)$/i;
  const clean = s => (s || '').replace(/[​‎‏ ]/g, ' ').replace(/\s+/g, ' ').trim();
  const skipEl = el => !el || el.offsetParent === null || /^(SCRIPT|STYLE)$/.test(el.tagName) ||
                       el.closest('nav, aside, [role="navigation"]');
  const risky = el => el.closest('button, [role="switch"], input, select, [class*="badge" i], [class*="status" i], [class*="dropdown" i]');
  const textNodes = root => { const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const a = [];
    while (w.nextNode()) { const n = w.currentNode; if (clean(n.nodeValue) && !skipEl(n.parentElement)) a.push(n); } return a; };
  const out = [], seenNames = new Set();
  for (const n of textNodes(document.body)) {
    const t = clean(n.nodeValue);
    let name = '', nameEl = null, row = null;
    const m = t.match(WITH_NAME);
    if (m && !COUNT_ONLY.test(t) && !NOT_NAME.test(clean(m[1]))) {         // "Chicken 15 items" in one piece
      name = clean(m[1]); nameEl = n.parentElement; row = nameEl.parentElement || nameEl;
    } else if (COUNT_ONLY.test(t)) {                                         // "15 items" on its own: find the name nearby
      let a = n.parentElement;
      for (let up = 0; up < 5 && a && a !== document.body && !nameEl; up++, a = a.parentElement) {
        for (const tn of textNodes(a)) {
          const tt = clean(tn.nodeValue);
          if (tn === n || !tt || tt.length > 60 || COUNT_ONLY.test(tt) || NOT_NAME.test(tt) || risky(tn.parentElement)) continue;
          name = tt.replace(new RegExp('\\s*\\(?\\s*\\d+\\s*' + WORDS + '\\s*\\)?$', 'i'), '').trim();
          if (!name) continue;
          nameEl = tn.parentElement; row = a; break;
        }
      }
    } else continue;
    if (!nameEl || !name || seenNames.has(name)) continue;
    seenNames.add(name);
    const i = out.length;
    nameEl.setAttribute('data-hub-cat', String(i));
    nameEl.setAttribute('data-hub-name', name);
    const cm = t.match(/(\d+)\s*(items?|products?|dishes|meals?|منتجات|منتج|عناصر|عنصر|أصناف|صنف|وجبات|وجبة)/i);
    nameEl.setAttribute('data-hub-count', cm ? cm[1] : '');
    row.setAttribute('data-hub-row', String(i));
    out.push(name);
  }
  return out;
}"""
ARROW_JS = r"""(i) => {
  const row = document.querySelector(`[data-hub-row="${i}"]`);
  if (!row) return false;
  const BAD = /dropdown|more|menu|action|kebab|dots|switch|toggle-visib|badge|status|delete|edit/i;
  // look in the category's row, then up to two levels higher - but never into a block that holds another category
  let scope = row, cands = [];
  for (let up = 0; up < 3 && scope && scope !== document.body; up++, scope = scope.parentElement) {
    const others = [...scope.querySelectorAll('[data-hub-cat]')].filter(e => e.getAttribute('data-hub-cat') !== String(i));
    if (others.length) break;
    cands = [scope, ...scope.querySelectorAll('*')].filter(e => e.offsetParent !== null).filter(e => {
    const cls = String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className || '');
    const t = (e.innerText || '').trim();
    if (BAD.test(cls) || /^(⋮|…|\.\.\.)$/.test(t) || e.closest('[role="switch"], input, select')) return false;
    return e.hasAttribute('aria-expanded') || /chevron|arrow|caret|expand|collapse|accordion-button/i.test(cls);
    });
    if (cands.length) break;
  }
  if (!cands.length) return false;
  document.querySelectorAll('[data-hub-arrow]').forEach(e => e.removeAttribute('data-hub-arrow'));
  cands[cands.length - 1].setAttribute('data-hub-arrow', '1');
  return true;
}"""

def click_marked(pg, selector):
    try:
        pg.locator(selector).first.click(timeout=3000)
        return True
    except Exception:
        try:
            return pg.evaluate("s => { const e = document.querySelector(s); if (!e) return false; e.click(); return true; }", selector)
        except Exception:
            return False

def visible_items(pg):
    try:
        pg.evaluate(CATS_JS)           # the page may have redrawn: mark the category headers again first
    except Exception:
        pass
    cards = []
    for f in pg.frames:
        try:
            cards += f.evaluate(MENU_JS)
        except Exception:
            pass
    return parse_menu_cards(cards) + menu_from_tables(pg)

CAT_NEXT_JS = r"""(name) => {
  document.querySelectorAll('[data-hub-next]').forEach(e => e.removeAttribute('data-hub-next'));
  const head = [...document.querySelectorAll('[data-hub-name]')].find(e => e.getAttribute('data-hub-name') === name);
  if (!head) return false;
  const NEXT = /^(»|›|>|next|next page|التالي|الصفحة التالية)$/i;
  for (let a = head.parentElement; a && a !== document.body; a = a.parentElement) {
    if ([...a.querySelectorAll('[data-hub-name]')].some(e => e.getAttribute('data-hub-name') !== name)) return false;  // reached another category
    const btn = [...a.querySelectorAll('button, a, li, span, [role="button"]')].filter(e => {
      if (e.offsetParent === null) return false;
      const t = (e.innerText || '').trim(), al = e.getAttribute('aria-label') || '';
      if (!(NEXT.test(t) || /next/i.test(al))) return false;
      return !(e.disabled || e.getAttribute('aria-disabled') === 'true' || /disabled/i.test(e.className || '') ||
               /disabled/i.test((e.parentElement && e.parentElement.className) || ''));
    }).pop();
    if (btn) { btn.setAttribute('data-hub-next', '1'); return true; }
  }
  return false;
}"""

def category_counts(pg):
    try:
        pg.evaluate(CATS_JS)
        return pg.evaluate("""() => [...document.querySelectorAll('[data-hub-name]')]
            .map(e => [e.getAttribute('data-hub-name'), parseInt(e.getAttribute('data-hub-count') || '-1', 10)])""")
    except Exception:
        return []

PAGE_NEXT_JS = r"""() => {
  document.querySelectorAll('[data-hub-pnext]').forEach(e => e.removeAttribute('data-hub-pnext'));
  const NEXT = /^(»|›|>|next|next page|التالي|الصفحة التالية)$/i;
  const cands = [...document.querySelectorAll('button, a, li, span, [role="button"]')].filter(e => {
    if (e.offsetParent === null || e.closest('nav, aside')) return false;
    const t = (e.innerText || '').trim(), al = e.getAttribute('aria-label') || '';
    if (!(NEXT.test(t) || /next/i.test(al))) return false;
    return !(e.disabled || e.getAttribute('aria-disabled') === 'true' || /disabled/i.test(e.className || '') ||
             /disabled/i.test((e.parentElement && e.parentElement.className) || ''));
  });
  // the pager of the category LIST: its nearest block holding category headers holds several of them
  // (a pager inside one category's block turns that category's dishes instead)
  const pageLevel = cands.filter(e => {
    for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
      const n = a.querySelectorAll('[data-hub-name]').length;
      if (n) return n >= 2;
    }
    return true;
  });
  if (!pageLevel.length) return false;
  pageLevel[pageLevel.length - 1].setAttribute('data-hub-pnext', '1');
  return true;
}"""

def read_open_categories(pg):
    """Categories with dish lists under them (Jahez): read what shows, open the closed ones,
    turn each category's own pages, then go to the next page of categories."""
    if not category_counts(pg):
        return []
    found, seen_pages = {}, {page_signature(pg)}
    def add(items):
        for it in items:
            found.setdefault((it["name"], it["category"]), it)
    have = lambda c: sum(1 for k in found if k[1] == c)
    for _ in range(20):                                    # pages of categories
        cats = category_counts(pg)
        add(visible_items(pg))
        closed = {c for c, n in cats if n != 0 and have(c) == 0}
        if closed:
            print(f"    opening {len(closed)} closed categor{'y' if len(closed) == 1 else 'ies'}")
            add(read_categories(pg, only=closed))
            biggest_page_size(pg)                          # the categories just opened have their own "show 10" box
            add(visible_items(pg))
        for c, n in category_counts(pg):                   # a category split over several pages
            for _ in range(30):
                if n <= 0 or have(c) >= n:
                    break
                before = len(found)
                if not pg.evaluate(CAT_NEXT_JS, c) or not click_marked(pg, '[data-hub-next="1"]'):
                    break
                pg.wait_for_timeout(1500)
                add(visible_items(pg))
                if len(found) == before:
                    break
        try:                                               # next page of the category list
            category_counts(pg)
            if not pg.evaluate(PAGE_NEXT_JS) or not click_marked(pg, '[data-hub-pnext="1"]'):
                break
        except Exception:
            break
        pg.wait_for_timeout(1800)
        sig = page_signature(pg)
        if sig in seen_pages:
            break
        seen_pages.add(sig)
    return list(found.values())

def read_categories(pg, only=None):
    found, seen_pages = {}, {page_signature(pg)}
    for _ in range(20):                                   # category pages
        try:
            names = pg.evaluate(CATS_JS)
        except Exception:
            names = []
        if not names:
            break
        print(f"    categories on this page: {len(names)}")
        for i, cat in enumerate(names):
            if only is not None and cat not in only:
                continue
            before = {(it["name"], it["price"]) for it in visible_items(pg)}
            url = pg.url
            opened = False
            for how in ("name", "arrow"):
                try:
                    if how == "name":
                        pg.evaluate(CATS_JS)              # re-mark (the page may have redrawn)
                        if not click_marked(pg, f'[data-hub-cat="{i}"]'):
                            continue
                    else:
                        if not pg.evaluate(ARROW_JS, i) or not click_marked(pg, '[data-hub-arrow="1"]'):
                            break
                except Exception:
                    continue
                pg.wait_for_timeout(1800)
                dismiss_popups(pg)
                new = [it for it in visible_items(pg) if (it["name"], it["price"]) not in before]
                if new:
                    opened = True
                    for it in new:
                        it["category"] = cat
                        found.setdefault((it["name"], cat), it)
                    break
            if pg.url != url:                             # the category opened as its own page
                try:
                    pg.go_back(wait_until="domcontentloaded"); pg.wait_for_timeout(2500); dismiss_popups(pg)
                except Exception:
                    pass
            elif opened and only is None:                 # (categories opened for read_open_categories stay open)
                try:                                      # fold it again so the next one is read alone
                    pg.evaluate(CATS_JS)
                    click_marked(pg, f'[data-hub-cat="{i}"]'); pg.wait_for_timeout(800)
                except Exception:
                    pass
        # opening chosen categories on a page where each category has its own pager:
        # the page's last "»" belongs to a category, so do not use it here
        if only is not None or not next_page(pg, seen_pages):
            break
    return list(found.values())

def read_menu(pg, timeout_ms=30000):
    """Read a portal menu page: product table, then collapsed categories, then item cards."""
    try:
        pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    pg.wait_for_timeout(2500)
    dismiss_popups(pg)
    # menu pages often draw their list a few seconds after loading: wait until categories, dishes or a table show
    end = time.time() + 25
    while time.time() < end:
        try:
            if category_counts(pg) or menu_from_tables(pg) or pg.evaluate(MENU_JS):
                break
        except Exception:
            pass
        pg.wait_for_timeout(1500)
    pg.wait_for_timeout(1000)
    dismiss_popups(pg)
    biggest_page_size(pg)
    # way 0: a page of categories ("Offers 2 items") with dish tables under them
    if category_counts(pg):
        got = read_open_categories(pg)
        if got:
            print(f"    read category by category")
            return got
    # way 1: a table of products (every page)
    found, seen_pages = {}, {page_signature(pg)}
    for _ in range(30):
        for it in menu_from_tables(pg):
            found.setdefault((it["name"], it["category"]), it)
        if not found or not next_page(pg, seen_pages):
            break
    if found:
        print(f"    read as a product table")
        return list(found.values())
    # way 2: categories that open when clicked
    got = read_categories(pg)
    if got:
        print(f"    read category by category")
        return got
    # way 3: item cards already on the page
    end, cards = time.time() + timeout_ms / 1000, []
    while time.time() < end:
        cards = []
        for f in pg.frames:
            try:
                cards += f.evaluate(MENU_JS)
            except Exception:
                pass
        if cards:
            break
        pg.wait_for_timeout(1500)
    if not cards:
        return []
    last = -1
    for _ in range(25):                                    # lazy-loaded menus: scroll to the end
        try:
            pg.mouse.wheel(0, 4000)
            for f in pg.frames:
                f.evaluate("() => document.querySelectorAll('*').forEach(e => { if (e.scrollHeight > e.clientHeight + 50) e.scrollTop = e.scrollHeight; })")
        except Exception:
            pass
        pg.wait_for_timeout(800)
        n = sum(len(f.evaluate(MENU_JS)) for f in pg.frames if not f.is_detached())
        if n == last:
            break
        last = n
    cards = []
    for f in pg.frames:
        try:
            cards += f.evaluate(MENU_JS)
        except Exception:
            pass
    return parse_menu_cards(cards)

def api_get(path):
    try:
        return requests.get(FLASK + path, timeout=10).json()
    except Exception:
        return None

def api_delete(path, params):
    try:
        requests.delete(FLASK + path, params=params, timeout=10)
    except Exception:
        pass

def prune_sections():
    """Delete saved portal pages that are not report pages (order pages, Get Started, other websites...)."""
    saved = api_get(f"/api/{STORE}/sections") or {}
    gone = [n for n in saved if not wanted_section(n) or n.strip("\u200f ") in external_names]
    for n in gone:
        api_delete(f"/api/{STORE}/sections", {"name": n})
    if gone:
        print(f"  removed {len(gone)} saved page(s) that are not reports")

def collect_sections(page):
    menu_items = []
    nav = set(nav_names)
    for name in nav_names:
        if not wanted_section(name) or name in external_names or name in left_portal:
            continue
        if not REPORT_PAGES.search(name) and (ORDERS_RE.search(name) or REFUNDS_RE.search(name) or HOME_RE.search(name)):
            continue
        if MENU_FROM_ORDERS and MENU_NAME_RE.search(name):
            continue                                  # Ninja: no real menu page, dishes come from orders
        try:
            link = nav_links.get(name)
            if link and not is_home(link):
                goto(page, link)
            else:
                goto(page, BASE)
                page.wait_for_timeout(3500)
                dismiss_popups(page)
                if not click_menu(page, name):
                    print(f"  section '{name}': could not open")
                    continue
                page.wait_for_timeout(1500)
                if not same_site(page.url):           # the click led to another website: leave at once
                    print(f"  section '{name}': opens another website ({site_of(page.url)}) - skipped")
                    left_portal.add(name)
                    goto(page, BASE)
                    continue
                dismiss_popups(page)
            page.wait_for_timeout(4000)
            if MENU_NAME_RE.search(name):
                got = read_menu(page)
                have = {(i["name"], i["category"]) for i in menu_items}
                menu_items += [i for i in got if (i["name"], i["category"]) not in have]
                print(f"  menu '{name}': {len(got)} items")
                if not got:
                    save_debug("menu_empty_" + re.sub(r"\W+", "_", name.lower()).strip("_"), page)
            else:
                page.wait_for_timeout(3000)
            lines = [l for l in page_lines(page) if l.strip("\u200f ") not in nav]   # drop the sidebar
            m = section_metrics(lines)
            slug = re.sub(r"\W+", "_", name.lower()).strip("_")
            save_debug("section_" + slug, page)
            post(f"/api/{STORE}/sections", {"name": name, "url": page.url,
                 "updated": time.strftime("%H:%M:%S"), "metrics": m[:40], "lines": lines[:400]})
            print(f"  section '{name}': {len(lines)} lines, {len(m)} figures")
        except Exception as e:
            print(f"  section '{name}' error:", str(e).splitlines()[0])
    if MENU_FROM_ORDERS:
        post_menu_from_dishes()
        menu_items = []
    if menu_items:
        post("/api/menu", {"store": STORE, "items": menu_items})

# ---------- home ----------
NUM_LINE = re.compile(r"^(SAR|ر\.س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(SAR|ر\.س|﷼|%)?$")

CURRENCY_ONLY = re.compile(r"^(SAR|SR|ر\.?\s?س|﷼)$", re.I)
LABEL_VALUE = re.compile(r"^([^\d٠-٩:]{2,50}?)\s*[:：]\s*((?:SAR|SR|ر\.?\s?س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(?:SAR|SR|ر\.?\s?س|﷼|%)?)$", re.I)

def figure_lines(pg):
    lines = []
    for t in texts(pg):
        lines += [l.strip() for l in t.splitlines() if l.strip()]
    out, i = [], 0
    while i < len(lines):                 # "SAR" on its own line + number on the next
        if CURRENCY_ONLY.match(lines[i]) and i + 1 < len(lines) and NUM_LINE.match(lines[i + 1]):
            out.append(lines[i] + " " + lines[i + 1]); i += 2
        else:
            out.append(lines[i]); i += 1
    return out

def is_label(l):
    return (not NUM_LINE.match(l) and len(l) < 60 and re.search(r"[A-Za-z؀-ۿ]", l)
            and not re.match(r"^[-+]?[\d.]+%$", l))

def home_metrics(lines):
    out, used = [], set()
    for i, l in enumerate(lines):
        m = LABEL_VALUE.match(l)                      # "Orders: 12"
        if m:
            out.append({"label": m.group(1).strip(), "value": m.group(2).strip(), "change": ""}); used.add(i)
    for i in range(len(lines) - 1):                   # "Orders" / "12"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if is_label(a) and NUM_LINE.match(b):
            chg = lines[i + 2] if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", lines[i + 2]) else ""
            out.append({"label": a, "value": b, "change": chg}); used.update({i, i + 1})
    for i in range(len(lines) - 1):                   # "12" / "Orders"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if NUM_LINE.match(a) and is_label(b):
            out.append({"label": b, "value": a, "change": ""}); used.update({i, i + 1})
    seen, uniq = set(), []
    for m in out:
        if m["label"] not in seen:
            seen.add(m["label"]); uniq.append(m)
    return uniq

def collect_home(page):
    if urls.get("home"):
        go(page, "home")
    else:
        goto(page, BASE)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    metrics, end = [], time.time() + 25           # dashboards fill in their numbers late
    while True:
        new = home_metrics(figure_lines(page))
        if new and new == metrics or time.time() > end:
            metrics = new or metrics
            break
        metrics = new
        page.wait_for_timeout(2000)
    def find(rx):
        for m in metrics:
            if re.search(rx, m["label"], re.I):
                return to_float(m["value"])
        return None
    post("/api/overview", {
        "store": STORE,
        "earnings": find(r"sales|revenue|earning|المبيعات|الإيرادات|الأرباح"),
        "valid_orders": find(r"orders|الطلبات"),
        "earnings_change": None, "orders_change": None,
        "open_stores": None, "busy_stores": 0, "closed_stores": 0,
        "metrics": metrics[:40], "page": page.url, "updated": time.strftime("%H:%M:%S"),
    })
    save_debug("home_last", page, metrics[:40])
    if not metrics:
        print(f"  home: no figures found on {page.url} - see {SNAP}/home_last.png")

# The hub Chrome (start_hub_chrome.sh on a Mac, the hub-chrome service on the server).
# If it is running, the collector opens its own tab there and uses the logins in that window.
CDP_URL = os.environ.get("HUB_CHROME", "http://127.0.0.1:9222")
# on the server: never open a second Chrome - wait for the hub Chrome instead
REQUIRE_HUB = os.environ.get("HUB_CHROME_REQUIRED") == "1"

def attach_hub_chrome(p):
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

with sync_playwright() as p:
    ctx = attach_hub_chrome(p)
    if ctx:
        print("Using the open hub Chrome window (your existing logins).")
        page = ctx.new_page()          # own tab - your other tabs are left alone
        goto(page, BASE)
        page.wait_for_timeout(6000)
        if on_login_page(page) and load_cookies(ctx):   # hub Chrome was restarted and lost the login
            print("Hub Chrome had no login - saved login restored.")
    else:
        print("Hub Chrome not running - opening the collector's own Chrome.")
        ctx = p.chromium.launch_persistent_context(
            PROFILE, channel="chrome", headless=False,
            ignore_default_args=["--enable-automation", "--no-sandbox"],
            args=["--no-first-run", "--no-default-browser-check",
                  "--disable-blink-features=AutomationControlled"])
        if load_cookies(ctx):
            print("Saved login restored.")
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
    print("Ninja collector running. Keep this Chrome open. Ctrl+C to stop.")
    wait_for_login(page)
    save_cookies(ctx)
    discover(page)
    last_refunds, last_sections, fails = 0, 0, 0
    while True:
        try:
            if on_login_page(page):
                wait_for_login(page, open_portal=False)   # session expired: wait, don't reload
                save_cookies(ctx)
            n = collect_orders(page)
            fails = 0
            print(f"[{time.strftime('%H:%M:%S')}] ninja orders: {n}")
        except Exception as e:
            fails += 1
            print("orders error:", str(e).splitlines()[0])
        # refunds come right after orders
        if time.time() - last_refunds > REFUND_EVERY:
            try:
                total, _ = collect_refunds(page)
                print(f"[{time.strftime('%H:%M:%S')}] ninja refunds: {total}")
            except Exception as e:
                print("refunds error:", str(e).splitlines()[0])
            last_refunds = time.time()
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
            print("Collecting portal sections...")
            collect_sections(page)
            prune_sections()
            last_sections = time.time()
        save_cookies(ctx)               # keep the newest login on disk
        time.sleep(POLL)