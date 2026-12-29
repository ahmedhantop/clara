

# ---------- refunds ----------

import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *

from collectors.platforms.jahez.core import *

def collect_refunds(page):
    if not urls["refunds"]:
        discover(page)
        if not urls["refunds"]:
            print("  refunds: no refunds page found in the menu (see jahez_snapshots/nav.json)")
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
REPORT_PAGES = re.compile(r"إحصائية|إحصائيات|تقارير|التقارير|^عروض$|عرض التوصيل|^statistics$|^reports?$", re.I)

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


