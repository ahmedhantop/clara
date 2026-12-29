import json, re
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import goto, dismiss_popups, save_debug, same_site
from collectors.platforms.hunger.config import BASE
from collectors.platforms.hunger.config import HOME_RE
from collectors.platforms.hunger.config import ORDERS_RE
from collectors.platforms.hunger.config import REFUNDS_RE
from collectors.platforms.hunger.config import SNAP
from collectors.platforms.hunger.config import external_names
from collectors.platforms.hunger.config import nav_links
from collectors.platforms.hunger.config import nav_names
from collectors.platforms.hunger.config import urls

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
    return u == BASE.rstrip("/") or u.endswith("/dashboard") or u.endswith("/home")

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
