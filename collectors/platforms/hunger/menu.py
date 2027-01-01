"""HungerStation menus: the products of every store of the login, each store with its own menu."""
import re
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import dismiss_popups, goto
from collectors.platforms.hunger.config import CATALOG_API_BASE, MENU_URL, to_float

MENU_NAME_RE = re.compile(r"menu|products|القائمة|المنيو|قائمة الطعام|المنتجات", re.I)

VENDOR_API_BASE = CATALOG_API_BASE.replace("/api/5/", "/api/2/")
CATALOG_URL_RE = re.compile(r"/vendors/\d+/catalogs(\?|$)")      # not /catalogs/settings, /catalogs/commands ...
VENDOR_ID_RE = re.compile(r"HS_SA(?:%3B|%23|[;#:|])(\d{4,})|/HS_SA/vendors?/(\d{4,})")
MAX_REFUSED = 6        # one refused store is skipped (it may belong to someone else); this many in a row is a block


def goto_menu(page, url=None):
    """Navigate directly to HungerStation's menu-management page."""
    target = url or MENU_URL

    def _nav(u):
        try:
            page.goto(u, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            try:
                goto(page, u)
            except Exception:
                pass
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(2500)

    _nav(target)
    if "menu-management" not in (page.url or ""):
        page.wait_for_timeout(2000)
        _nav(target)
    if "menu-management" not in (page.url or ""):
        for frame in page.frames:
            try:
                loc = frame.get_by_role("link", name=MENU_NAME_RE).first
                if loc.is_visible(timeout=1500):
                    loc.click(timeout=3000)
                    page.wait_for_timeout(3000)
                    break
            except Exception:
                continue
    dismiss_popups(page)
    return page


def _listen(page):
    """Open the dashboard and the menu page. Returns (store ids they mention, headers of the page's own menu request)."""
    requests = []                        # finished ones only: reading an open reply would wait for ever

    def on_finished(req):
        if req.resource_type in ("xhr", "fetch"):
            requests.append(req)

    ids, headers = [], None

    def read_responses():
        nonlocal headers
        for req in list(requests):
            text, resp = req.url, None
            try:
                text += " " + (req.post_data or "")
            except Exception:
                pass
            try:
                resp = req.response()
                if "json" in (resp.headers.get("content-type") or "").lower():
                    text += " " + resp.text()
            except Exception:
                pass
            for m in VENDOR_ID_RE.finditer(text):
                vid = m.group(1) or m.group(2)
                if vid not in ids:
                    ids.append(vid)
            if headers is None and resp and resp.ok and CATALOG_URL_RE.search(req.url):
                try:
                    headers = {k: v for k, v in req.all_headers().items()
                               if not k.startswith(":") and k.lower() not in ("host", "cookie", "content-length", "accept-encoding")}
                except Exception:
                    pass
        requests.clear()

    page.on("requestfinished", on_finished)
    try:
        goto(page, cfg.BASE)
        page.wait_for_timeout(6000)
        read_responses()                 # the replies are gone after the next page opens
        goto_menu(page)
        page.wait_for_timeout(5000)
        read_responses()
    finally:
        try:
            page.remove_listener("requestfinished", on_finished)
        except Exception:
            pass
    return ids, headers


class PortalRefused(Exception):
    pass


def _getter(page, headers):
    """get(url) -> the JSON reply or None, asked the way the menu page itself asks."""
    refused = 0

    def get(url):
        nonlocal refused
        try:
            r = page.request.get(url, headers=headers or {}, timeout=15000)
        except Exception as e:
            print("  hunger menu request failed:", str(e).splitlines()[0][:100])
            return None
        if r.ok:
            refused = 0
            return r.json()
        print(f"  hunger menu: HTTP {r.status} for {url.split('/HS_SA/')[-1].split('?')[0]}")
        refused += 1
        if r.status in (401, 429) or refused >= MAX_REFUSED:      # logged out, or asked too often
            raise PortalRefused(f"HTTP {r.status}")
        return None

    return get


def _store_name(get, vid):
    """(store name, brand) as the portal writes them, or ("", "")."""
    data = get(f"{VENDOR_API_BASE}/{vid}") or {}
    shops = [r for r in data.get("platformRestaurants") or [] if isinstance(r, dict)]
    shop = next((r for r in shops if str(r.get("id")) == vid), shops[0] if shops else {})
    return (shop.get("name") or data.get("name") or "").strip(), (shop.get("chainName") or "").strip()


def _product(p, category, brand):
    images = p.get("images") or []
    price = to_float(p.get("unitPrice"))
    return {
        "id": str(p.get("id") or ""),
        "name": (p.get("name") or "").strip(),
        "category": category,
        "price": price,
        "main_price": price,
        "currency": p.get("currency") or "SAR",
        "active": bool(p.get("active", True)),
        "available": bool((p.get("availability") or {}).get("available", True)),
        "image_url": images[0].get("url") if images and isinstance(images[0], dict) else None,
        "restaurant": brand,
        "store": cfg.STORE,
    }


def _store_items(get, vid, brand):
    """(products of one store, how many the portal says it has)."""
    items, total = {}, 0
    data = get(f"{CATALOG_API_BASE}/{vid}/catalogs?locale=en-SA&includeEmptyResources=true&sizeSupport=true") or {}
    for catalog in data.get("catalogs") or []:
        for cat in catalog.get("categories") or []:
            count = cat.get("totalProductCount")
            if count == 0:
                continue
            total += count or 0
            category = (cat.get("name") or "Menu").strip() or "Menu"
            reply = get(f"{CATALOG_API_BASE}/{vid}/catalogs/{catalog.get('id')}/categories/{cat.get('id')}"
                        "/products?locale=en-SA&sizeSupport=true")
            products = reply if isinstance(reply, list) else (reply or {}).get("products") or []
            for p in products:
                item = _product(p, category, brand)
                if item["name"] and (item["price"] or 0) > 0:
                    items.setdefault(item["id"] or f"{category}:{item['name']}", item)
    return list(items.values()), total


def read_menus(page, known_ids=()):
    """Yields (store id, store name, products) for every store of the login."""
    ids, headers = _listen(page)
    ids = list(dict.fromkeys([*cfg.VENDOR_IDS, *known_ids, *ids]))
    print(f"  hunger menu: {len(ids)} store(s) found: {', '.join(ids)}")
    if headers is None:
        print("  hunger menu: the menu page did not load its catalog (logged out?) - nothing read")
        return
    get = _getter(page, headers)
    try:
        for vid in ids:
            name, brand = _store_name(get, vid)
            if not name:
                print(f"  hunger menu: store {vid} has no name in the portal - skipped")
                continue
            items, total = _store_items(get, vid, brand)
            print(f"  hunger menu: {name} ({vid}): {len(items)} of {total} products")
            if items:
                yield vid, name, items
            page.wait_for_timeout(500)
    except PortalRefused as e:
        print(f"  hunger menu: the portal refuses the requests ({e}) - stopped until the next round")
