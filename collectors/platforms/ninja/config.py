"""ninja: addresses, timings and labels."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.common import settings
settings.init("ninja", "~/chrome-ninja-profile", "ninja_snapshots")
PLATFORM = settings.PLATFORM
PORTAL_ID = settings.PORTAL_ID
DEFAULT_ACC = settings.DEFAULT_ACC
SNAP = settings.SNAP
PROFILE = settings.PROFILE

FLASK = "http://127.0.0.1:5001"

BASE = "https://restaurant-portal.ananinja.com/restaurants/orders_receiving"

ORDERS_URL = "https://restaurant-portal.ananinja.com/restaurants/orders"

MENU_URL = os.environ.get(
    "NINJA_MENU_URL",
    "https://restaurant-portal.ananinja.com/restaurants/products/",
)

LANDING = re.compile(r"ananinja\.com/?((en|ar)/?)?(\?.*)?$", re.I)

STORE = "ninja"

POLL = 30

REFUND_EVERY = 300          # refunds checked every 5 min (right after orders)

ORDERS_RE = re.compile(r"\border(s| history)?\b|الطلبات|سجل الطلبات|طلبات", re.I)

REFUNDS_RE = re.compile(r"refund|return|استرجاع|استرداد|مرتجع|المرتجعات|تعويض", re.I)

HOME_RE = re.compile(r"^(home|dashboard|overview)$|الرئيسية|لوحة التحكم|نظرة عامة", re.I)

urls = {"home": None, "orders": ORDERS_URL, "menu": MENU_URL, "refunds": None}

FIXED = {"orders", "menu"}          # pages with a known address: never guessed from the menu        # pages with a known address: never guessed from the menu

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")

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

AUTH_URL = re.compile(r"login|log-in|signin|sign-in|/auth|otp|verify|verification|sso|password|تسجيل", re.I)

AUTH_JS = r"""() => !!document.querySelector(
  'input[type="password"], input[autocomplete="one-time-code"], input[type="tel"], input[type="email"],' +
  'input[name*="otp" i], input[id*="otp" i], input[name*="code" i], input[placeholder*="code" i],' +
  'input[name*="phone" i], input[name*="mobile" i], input[maxlength="1"]')"""

EPAY = r"رسوم\s*الدفع\s*ال[اإ]?لكترون[يى]|online\s*payment\s*fee|e-?payment\s*fee|payment\s*processing\s*fee"

FEES = {"الرسوم الثابتة": r"الرسوم\s*الثابتة|fixed\s*fee", "رسوم ال OLP": r"رسوم\s*(ال)?\s*OLP|OLP\s*fee", "العمولة": r"عمولة|commission"}

FEE_NUM = re.compile(r"[-+]?\s*(?:SAR|SR|ر\.?\s?س|﷼)?\s*([\d٠-٩][\d٠-٩.,٫٬]*)")

COOKIE_FILE = os.path.join(SNAP, "cookies.json")

MONTH = 30 * 24 * 3600

NAV_JS = r"""() => [...document.querySelectorAll('nav a[href], aside a[href], [role="navigation"] a[href], [class*="sidebar" i] a[href], ' +
                                                 '[role="menuitem"], nav li, aside li, [class*="menu"] li')]
  .filter(e => !e.closest('table, [role="table"], [role="grid"], main [class*="card" i]'))   // never links inside lists of orders
  .map(e => ({text: (e.innerText || '').trim().split('\n')[0].trim(), href: e.href || ''}))
  .filter(x => x.text && x.text.length < 40 && !/^#?\s*\d{4,}$/.test(x.text))"""

NAV_ALL_JS = r"""() => [...document.querySelectorAll('a[href]')]
  .filter(e => !e.closest('table, [role="table"], [role="grid"]'))
  .map(e => ({text: (e.innerText || '').trim().split('\n')[0].trim(), href: e.href || ''}))
  .filter(x => x.text && x.text.length < 40 && !/^#?\s*\d{4,}$/.test(x.text))"""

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

ID_CELL = re.compile(r"#?\s*([A-Za-z]{0,4}-?\d{4,})")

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

ORDER_PAGE = "https://restaurant-portal.ananinja.com/restaurants/orders/{id}"

MAX_NEW_DETAILS = 6                 # order pages opened per round

MENU_FROM_ORDERS = True             # the menu pages are not read as sections: collect_menus() uses the portal's API

DETAILS_FILE = os.path.join(SNAP, "order_details.json")

DISHES_FILE = os.path.join(SNAP, "dishes.json")

dishes = {}   # rebuilt from the saved orders below (drops lines read wrongly by older versions)                            # "restaurant|dish" -> name, price, restaurant, branches

DETAIL_COLS = [                     # checked in this order ("النوع" is not the product name)
    ("variant", r"^(type|variant|variation)$|^النوع$"),
    ("qty",   r"qty|quantity|الكمية|العدد"),
    ("unit",  r"unit\s*price|سعر\s*الوحدة"),
    ("total", r"total|cost|amount|الكلفة|التكلفة|الإجمالي|المبلغ"),
    ("name",  r"product|item|name|المنتجات|المنتج|الصنف|الاسم"),
]

ORDER_STATUS_RE = re.compile(r"complet|deliver|cancel|accept|prepar|picked|on the way|ready|"
                             r"مكتمل|تم التوصيل|ملغي|قيد", re.I)

SECTION_EVERY = 900

SKIP_SECTIONS = re.compile(r"help|setting|logout|log out|sign out|financing|wholesale|old system|"
                           r"الإعدادات|المساعدة|تسجيل الخروج|بالجملة|النظام القديم", re.I)

REPORT_PAGES = re.compile(r"^(reports?|orders report|التقارير|تقرير الطلبات)$", re.I)

nav_names = []

nav_links = {}          # menu entry -> its link (opened directly, no clicking through pop-ups)

external_names = set()  # menu entries that lead to other websites (skipped)

left_portal = set()     # entries whose click left the portal once: never clicked again while running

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

MENU_COLS = [   # checked in this order, so "اسم التصنيف" is taken as the category, not the dish name
    ("category", r"categor|section|التصنيف|الفئة|القسم"),
    ("price",    r"price|السعر"),
    ("status",   r"status|availab|visib|active|الحالة|متوفر|الظهور|التوفر"),
    ("branch",   r"branch|الفرع"),
    ("name",     r"name|item|product|dish|meal|اسم|الصنف|المنتج|الوجبة|المنتجات"),
]

STATUS_OFF = re.compile(r"inactive|hidden|unavailable|disabled|sold out|off|غير|متوقف|مخفي|نفذ", re.I)

STATUS_ON = re.compile(r"active|available|visible|enabled|on|متوفر|ظاهر|مفعل|نشط", re.I)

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

NUM_LINE = re.compile(r"^(SAR|ر\.س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(SAR|ر\.س|﷼|%)?$")

CURRENCY_ONLY = re.compile(r"^(SAR|SR|ر\.?\s?س|﷼)$", re.I)

LABEL_VALUE = re.compile(r"^([^\d٠-٩:]{2,50}?)\s*[:：]\s*((?:SAR|SR|ر\.?\s?س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(?:SAR|SR|ر\.?\s?س|﷼|%)?)$", re.I)

CDP_URL = os.environ.get("HUB_CHROME", "http://127.0.0.1:9222")

REQUIRE_HUB = os.environ.get("HUB_CHROME_REQUIRED") == "1"

PRODUCTS_URL = os.environ.get("NINJA_PRODUCTS_URL", "https://restaurant-portal.ananinja.com/restaurants/products")

MENU_EVERY = 3600           # menus change rarely; a failed read is tried again with the next sections

MENU_READ_FILE = os.path.join(SNAP, "menu_read.json")   # exists once the real menu was saved: dishes from orders are then no longer added
