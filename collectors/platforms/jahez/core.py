import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *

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
FEES = {"عرض التوصيل": r"عرض\s*التوصيل|delivery\s*offer", "رسوم الدفع الالكتروني": EPAY, "العمولة": r"عمولة|commission"}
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
def site_of(url):
    """jahez.net for restaurant-portal.jahez.net / portal.jahez.net, etc."""
    from urllib.parse import urlparse
    host = (urlparse(url or "").hostname or "").lower()
    return ".".join(host.split(".")[-2:])

def same_site(url):
    """Only the portal's own website is ever opened - never links to other sites (e.g. a wholesale shop)."""
    return bool(url) and site_of(url) == site_of(BASE)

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
  if (!out.length) {
    // lists drawn with plain <div>s: a header row (ID, Date, Branch, Amount, Status...) followed by rows
    // that have the same number of parts
    const HEAD = /^(id|#|order|date|time|branch|amount|total|status|order type|customer|product|quantity|price|رقم الطلب|التاريخ|الوقت|الفرع|المبلغ|الحالة|المنتج|الكمية|السعر)$/i;
    const parts = e => [...e.children].filter(c => c.offsetParent !== null || c.getClientRects().length);
    const seen = new Set();
    for (const h of document.querySelectorAll('body *')) {
      if (seen.has(h)) continue;
      const cols = parts(h);
      if (cols.length < 3 || cols.length > 15) continue;
      const heads = cols.map(txt);
      if (heads.filter(x => HEAD.test(x)).length < 3) continue;
      // rows: siblings after the header, or the children of the next sibling (header + body pattern)
      let cand = [];
      let n = h.nextElementSibling;
      while (n) { cand.push(n); n = n.nextElementSibling; }
      if (cand.length === 1 || (cand.length && parts(cand[0]).length !== cols.length)) cand = cand.flatMap(c => [...c.children]);
      const rows = cand.map(r => parts(r)).filter(p => p.length === cols.length).map(p => p.map(txt))
                       .filter(r => r.filter(Boolean).length > 1);
      if (rows.length) { out.push({heads, rows}); seen.add(h); h.querySelectorAll('*').forEach(x => seen.add(x)); }
    }
  }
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


# ---------- the data the page itself downloads ----------
# Jahez draws its lists from JSON it downloads. When the drawn list can't be read, the same data is
# taken from those downloads (only the portal's own data; nothing is sent anywhere).
class Capture:
    def __init__(self, pg):
        self.pg, self.responses = pg, []
        pg.on("response", self._on)
    def _on(self, resp):
        try:
            if resp.request.resource_type in ("xhr", "fetch") and same_site_api(resp.url):
                self.responses.append(resp)
        except Exception:
            pass
    def stop(self):
        try: self.pg.remove_listener("response", self._on)
        except Exception: pass
        out = []
        for r in self.responses:
            try:
                out.append((r.url, json.loads(r.text())))
            except Exception:
                pass
        return out

def same_site_api(url):
    host = (url.split("/") + ["", "", ""])[2]
    return host.endswith("jahez.net")

def save_api(tag, captured):
    try:
        json.dump([{"url": u, "data": d} for u, d in captured], open(f"{SNAP}/{tag}.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
    except Exception:
        pass

def _label(v):
    if isinstance(v, dict):
        for k in ("name_en", "nameEn", "en", "name", "title", "label", "value", "name_ar", "nameAr", "ar"):
            if v.get(k) not in (None, "", {}):
                return _label(v[k])
        return ""
    if isinstance(v, list):
        return ", ".join(filter(None, (_label(x) for x in v)))
    return "" if v is None else str(v).strip()

def _key(d, rx):
    r = re.compile(rx, re.I)
    return next((k for k in d if r.search(str(k))), None)

def _num(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str) and re.fullmatch(r"\s*-?\d[\d,]*(\.\d+)?\s*", v):
        return float(v.replace(",", ""))
    if isinstance(v, dict):
        for k in ("amount", "value", "total"):
            if k in v: return _num(v[k])
    return None

def _lists(o, depth=0):
    """Every list of objects inside a JSON answer (with the object that holds it)."""
    if depth > 8:
        return
    if isinstance(o, dict):
        for v in o.values():
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:5]):
                yield o, v
            yield from _lists(v, depth + 1)
    elif isinstance(o, list):
        for v in o:
            yield from _lists(v, depth + 1)

def _top_list(data):
    if isinstance(data, list) and data and all(isinstance(x, dict) for x in data[:5]):
        yield {}, data
    yield from _lists(data)

ID_KEY = r"^(order_?id|orderid|order_?(no|number)|ordernumber|id|number|code)$"
AMOUNT_KEY = r"grand|total|amount|price|net"
def orders_from_api(captured):
    best = []
    for url, data in captured:
        for _, lst in _top_list(data):
            rows = []
            for o in lst:
                k_id = _key(o, ID_KEY)
                k_amt = _key(o, AMOUNT_KEY)
                oid = str(o.get(k_id, "")) if k_id else ""
                if not re.fullmatch(r"\d{4,}", oid) or not k_amt or _num(o.get(k_amt)) is None:
                    continue
                g = lambda rx: _label(o.get(_key(o, rx))) if _key(o, rx) else ""
                row = {"id": oid, "store": STORE, "raw": [], "columns": {},
                       "status": g(r"^status|state"), "amount": _num(o.get(k_amt)) or 0.0,
                       "when": g(r"created|date|time|placed"), "restaurant": g(r"restaurant|brand|vendor"),
                       "branch": g(r"branch"), "customer_name": g(r"customer")}
                k_items = _key(o, r"^(items|products|order_?items|details|lines)$")
                if k_items and isinstance(o[k_items], list):
                    row["items"] = items_from_api(o[k_items])
                rows.append(row)
            if len(rows) > len(best):
                best = rows
    return best

def items_from_api(lst):
    out = []
    for it in lst:
        if not isinstance(it, dict):
            continue
        name = _label(it.get(_key(it, r"^(product_?)?name|title|product$") or "name"))
        q = _num(it.get(_key(it, r"qty|quantity|count") or "")) or 1
        p = _num(it.get(_key(it, r"price|total|amount") or ""))
        if name and 1 <= q <= 500:
            out.append({"qty": int(q), "name": name, "price": round((p or 0.0) / (q if _key(it, r"total") else 1), 2),
                        "options": [], "promo": ""})
    return out

ZW = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
def _clean(t):
    return re.sub(r"\s+", " ", ZW.sub("", str(t or ""))).strip()

def jahez_menu_items(captured):
    """Jahez menu page: /partnerApi/.../menu-portal/menu-item gives every dish
    (productId, englishName, arabicName, categoryEnglishName, price, status)."""
    partner = ""
    for url, data in captured:
        if "classification-configuration" in url and isinstance(data, dict):
            partner = _clean(data.get("partnerName"))
    for url, data in captured:
        if "menu-portal/menu-item" not in url or not isinstance(data, dict) or not isinstance(data.get("content"), list):
            continue
        items = []
        for it in data["content"]:
            en, ar = _clean(it.get("englishName")), _clean(it.get("arabicName"))
            if not (en or ar) or _num(it.get("price")) is None:
                continue
            name = f"{en} || {ar}" if en and ar and en != ar else (en or ar)   # the way order details name it
            cat = _clean(it.get("categoryEnglishName")) or _clean(it.get("categoryArabicName")) or "Menu"
            items.append({"name": name, "category": cat, "price": _num(it.get("price")), "original": None,
                          "discount": None, "available": None, "tag": "", "restaurant": partner, "branch": "",
                          "status_code": it.get("status"), "id": str(it.get("productId", ""))})
        if items:
            return items
    return []

def menu_from_api(captured):
    exact = jahez_menu_items(captured)
    if exact:
        return exact
    found = {}
    for url, data in captured:
        for holder, lst in _top_list(data):
            cat = _label(holder.get(_key(holder, r"^(name|title|category)") or "")) if holder else ""
            for it in lst:
                k_name = _key(it, r"^(name|name_en|nameen|title|product_?name)$")
                k_price = _key(it, r"^(price|base_?price|amount)$")
                if not k_name or not k_price or _num(it.get(k_price)) is None:
                    continue
                if _key(it, r"^(items|products)$"):              # a category, not a dish
                    continue
                en, ar = _label(it.get(k_name)), _label(it.get(_key(it, r"name_?ar|arabic") or ""))
                name = f"{en} || {ar}" if ar and ar != en else en
                avail = it.get(_key(it, r"available|active|visible|enabled|status") or "")
                found.setdefault((name, cat), {"name": name, "category": cat or "Menu", "price": _num(it.get(k_price)),
                    "original": None, "discount": None, "available": avail if isinstance(avail, bool) else None, "tag": ""})
    return list(found.values())


# ---------- the portal's own sign-in data ----------
# The orders list is a separate part of the page that signs in with data kept in the tab
# (sessionStorage). A new tab or a restart loses it: the page then shows only
# "يرجى تحديث الصفحة..." (please refresh) and no orders. It is saved while orders show and put back.
STORAGE_FILE = os.path.join(SNAP, "tab_storage.json")
PORTAL_HOST = "restaurant-portal.jahez.net"
REFRESH_MSG = re.compile(r"يرجى تحديث الصفحة|please refresh|check your internet", re.I)

def save_tab_storage(pg):
    try:
        if PORTAL_HOST not in pg.url:
            return
        data = pg.evaluate("() => JSON.stringify(Object.fromEntries(Object.entries(sessionStorage)))")
        if data and data != "{}":
            open(STORAGE_FILE, "w", encoding="utf-8").write(data)
    except Exception:
        pass

def restore_tab_storage(ctx):
    try:
        data = open(STORAGE_FILE, encoding="utf-8").read()
        json.loads(data)
    except Exception:
        return False
    ctx.add_init_script("(() => { try { if (location.host !== %s) return; const d = %s;"
                        " for (const k in d) if (sessionStorage.getItem(k) === null) sessionStorage.setItem(k, d[k]); }"
                        " catch (e) {} })()" % (json.dumps(PORTAL_HOST), data))
    return True

def orders_part_failed(pg):
    try:
        return bool(REFRESH_MSG.search(pg.inner_text("body"))) or pg.evaluate(
            "() => { const w = document.querySelector('jahez-orders-remote'); return !!w && !(w.innerText || '').trim(); }")
    except Exception:
        return False

# ---------- order details (dishes in each order) ----------
# Clicking an order number in the history list opens a "Details" window: Product | Quantity | Price.
# Price there is the line total (2 x Laban Salad = 10 SAR). The dishes found this way also make the
# menu when the Jahez menu page can't be read.
MAX_NEW_DETAILS = 6                 # order windows opened per round
DETAILS_FILE = os.path.join(SNAP, "order_details.json")
DETAIL_COLS = [
    ("qty",   r"qty|quantity|الكمية|العدد"),
    ("unit",  r"unit\s*price|سعر\s*الوحدة"),
    ("total", r"price|total|amount|السعر|الإجمالي|المبلغ"),
    ("name",  r"product|item|name|المنتجات|المنتج|الصنف|الاسم"),
]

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

order_details, detail_tries, menu_page_ok = _load(DETAILS_FILE), {}, False

def detail_items(tables):
    for t in tables:
        heads = t["heads"]
        idx, used = {}, set()
        for field, rx in DETAIL_COLS:
            r = re.compile(rx, re.I)
            for i, h in enumerate(heads):
                if i not in used and r.search((h or "").strip()):
                    idx[field] = i; used.add(i); break
        if "name" not in idx or "qty" not in idx or "id" in map_columns(heads, ["id"]):
            continue                                    # not the order-history list itself
        items = []
        for cells in t["rows"]:
            cell = lambda f: cells[idx[f]].strip() if f in idx and idx[f] < len(cells) else ""
            parts = [p.strip() for p in cell("name").split(" | ") if p.strip()]
            if not parts:
                continue
            qty = int(to_float(cell("qty")) or 1)
            if not 1 <= qty <= 500:
                continue
            name = parts[0] + (f" ({parts[1]})" if len(parts) > 1 else "")    # size / plate: its own dish
            unit = to_float(cell("unit")) or (to_float(cell("total")) / qty)
            items.append({"qty": qty, "name": name, "price": round(unit, 2), "options": parts[2:], "promo": ""})
        if items:
            return items
    return None

def close_detail(pg):
    for sel in ['[role="dialog"] [aria-label*="close" i]', '.modal.show .btn-close', '.modal.show .close',
                '[role="dialog"] button.close', '[class*="modal" i] [class*="close" i]']:
        try:
            b = pg.locator(sel).first
            if b.count() and b.is_visible():
                b.click(timeout=2000); pg.wait_for_timeout(600); return
        except Exception:
            pass
    pg.keyboard.press("Escape"); pg.wait_for_timeout(600)

def read_order_detail(pg, oid):
    link = pg.locator(f'table a:text-is("{oid}"), table [role="link"]:text-is("{oid}")').first
    if not link.count():
        link = pg.locator("table td").get_by_text(oid, exact=True).first
    if not link.count():
        return None
    before = pg.url
    link.click(timeout=5000)
    try:
        end = time.time() + 12
        while time.time() < end:
            pg.wait_for_timeout(800)
            items = detail_items(read_tables(pg, 0))
            if items:
                return {"items": items, "fees": fees_from_lines(page_lines(pg))}
        save_debug("order_detail_fail", pg)
        return None
    finally:
        if pg.url != before:                      # it opened a page instead of a window: back to the list
            goto(pg, before)
        else:
            close_detail(pg)

