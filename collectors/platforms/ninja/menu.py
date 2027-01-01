"""Ninja menu: products, categories and add-ons, read through the portal's own API with the login of the open page.
Nothing here writes to the database: collect_menus() in sections.py saves what these functions return."""
import re
from urllib.parse import urlencode, urlparse
from collectors.common.browser import dismiss_popups, goto
from collectors.platforms.ninja import config as cfg

API_HOST = "food-vendor-portal.ananinja.com"
PAGE_SIZE = 100
MAX_PAGES = 100


class PortalRefused(Exception):
    """Logged out, blocked or too many requests: stop, do not try the next list."""


# ---------- page helpers used by the other Ninja files ----------
def click_menu(pg, text):
    """Click the VISIBLE menu entry with this text (portals often keep hidden copies)."""
    dismiss_popups(pg)
    for f in pg.frames:
        for loc in (f.get_by_role("link", name=text, exact=True),
                    f.get_by_role("menuitem", name=text, exact=True),
                    f.get_by_text(text, exact=True)):
            try:
                for el in loc.all():
                    if el.is_visible():
                        el.click(timeout=4000)
                        return True
            except Exception:
                continue
    return False


def page_signature(pg):
    try:
        return hash(pg.inner_text("body", timeout=3000)[-4000:])
    except Exception:
        return None


def next_page(pg, seen):
    """Go to the next page of a list; False when there is none (or it shows nothing new)."""
    seen.add(page_signature(pg))
    try:
        if not pg.evaluate(cfg.PAGER_JS):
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


# ---------- portal API ----------
def _open_api(page):
    """Open the products page. Returns (API address, headers of the page's own request), or None when logged out."""
    requests = []

    def on_finished(req):
        if req.resource_type in ("xhr", "fetch") and urlparse(req.url).netloc == API_HOST:
            requests.append(req)

    page.on("requestfinished", on_finished)
    try:
        goto(page, cfg.PRODUCTS_URL)
        for _ in range(20):
            for req in list(requests):
                try:
                    headers = {k: v for k, v in req.all_headers().items()
                               if not k.startswith(":") and k.lower() not in ("host", "content-length", "content-type", "cookie")}
                    resp = req.response()
                    if resp and resp.ok and any(k.lower() == "authorization" for k in headers):
                        u = urlparse(req.url)
                        return f"{u.scheme}://{u.netloc}/restaurants/", headers
                except Exception:
                    continue
            requests.clear()
            page.wait_for_timeout(750)
    finally:
        page.remove_listener("requestfinished", on_finished)
    return None


def _read_all(page, api, resource):
    """Every row of one list as [{"id", **fields}]. Returns (rows, whole list read?)."""
    base, headers = api
    rows, seen, number = [], set(), 1
    while number <= MAX_PAGES:
        url = base + resource + "?" + urlencode({"page[number]": number, "page[size]": PAGE_SIZE})
        try:
            r = page.request.get(url, headers=headers, timeout=20000)
            if r.status in (401, 429):
                raise PortalRefused(f"HTTP {r.status} for {resource}")
            if not r.ok:
                print(f"  ninja menu: HTTP {r.status} for {resource}, page {number}")
                return rows, False
            body = r.json()
        except PortalRefused:
            raise
        except Exception as e:
            print(f"  ninja menu: {resource}, page {number} not read ({str(e).splitlines()[0][:80]})")
            return rows, False
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, list):
            print(f"  ninja menu: unexpected answer for {resource}")
            return rows, False
        new = [d for d in data if isinstance(d, dict) and str(d.get("id")) not in seen]
        for d in new:
            seen.add(str(d.get("id")))
            fields = dict(d.get("attributes") if isinstance(d.get("attributes"), dict) else d)
            for key, rel in (d.get("relationships") or {}).items():       # some lists link rows here, not in a field
                target = rel.get("data") if isinstance(rel, dict) else None
                if isinstance(target, dict) and target.get("id"):
                    fields.setdefault(key + "Id", target["id"])
            rows.append({**fields, "id": str(d.get("id") or "")})
        page_info = (body.get("meta") or {}).get("page") or {}
        size = int(page_info.get("limit") or PAGE_SIZE)                   # the portal may give fewer rows than asked
        if not new or len(data) < size:
            return rows, True
        number += 1
        page.wait_for_timeout(200)
    print(f"  ninja menu: {resource} has more than {MAX_PAGES} pages, the rest was not read")
    return rows, False


def _id(row, *keys):
    return next((str(row[k]) for k in keys if row.get(k) not in (None, "")), "")


def _name(row):
    """'Pepsi - بيبسي', as the order pages write it, so sales and menu carry the same name."""
    en, ar = (re.sub(r"\s+", " ", str(row.get(k) or "")).strip() for k in ("nameEn", "nameAr"))
    return f"{en} - {ar}" if en and ar and en != ar else en or ar or str(row.get("name") or "").strip()


def _price(row):
    for key, div in (("price", 1), ("unitPrice", 1), ("priceCents", 100)):
        try:
            if row.get(key) is not None:
                return round(float(row[key]) / div, 2)
        except (TypeError, ValueError):
            continue
    return None


def _categories(page, api):
    """product id -> category name. An empty map when the portal does not give the links."""
    cats, _ = _read_all(page, api, "categories")
    menus, _ = _read_all(page, api, "menus")
    off = {m["id"] for m in menus if m.get("status") not in (None, "active")}      # drafts and copies
    names = {c["id"]: c for c in cats}
    links, _ = _read_all(page, api, "product_categories")
    out = {}
    for link in links:
        cat = names.get(_id(link, "categoryId", "restaurantCategoryId"))
        pid = _id(link, "productId", "restaurantProductId")
        if not cat or not pid:
            continue
        good = cat.get("enabled") is not False and _id(cat, "menuId") not in off
        if pid not in out or (good and not out[pid][0]):              # a category that customers see comes first
            out[pid] = (good, str(cat.get("nameEn") or cat.get("nameAr") or "").strip())
    return {pid: name for pid, (_, name) in out.items() if name}


def _products(page, api, brands):
    """restaurant id -> its products."""
    rows, whole = _read_all(page, api, "products")
    cats = _categories(page, api) if rows else {}
    out, skipped = {}, 0
    for r in rows:
        rid, name, price = _id(r, "restaurantId"), _name(r), _price(r)
        if not name or rid not in brands:
            skipped += 1
            continue
        images = r.get("imageUrls") or []
        out.setdefault(rid, []).append({
            "id": r["id"],
            "name": name,
            "category": cats.get(r["id"], ""),
            "price": price,
            "original": None,
            "discount": None,
            "available": r.get("available") is not False,
            "image_url": images[0] if images and isinstance(images[0], str) else None,
            "restaurant": brands[rid],
            "tag": "",
        })
    print(f"  ninja menu: {len(rows) - skipped} products of {len(out)} restaurant(s), {len(cats)} with a category"
          + (f", {skipped} without a name or restaurant skipped" if skipped else "") + ("" if whole else " - NOT the whole list"))
    return out


def _addons(page, api, brands):
    """The options customers can add, each with its group. None when the list was not read to the end."""
    groups, ok1 = _read_all(page, api, "toppings")
    options, ok2 = _read_all(page, api, "topping_options") if ok1 else ([], False)
    if not (ok1 and ok2):
        return None
    by_id, out, seen = {g["id"]: g for g in groups}, [], set()
    for o in options:
        group = by_id.get(_id(o, "toppingId"), {})
        name = _name(o)
        row = {
            "id": o["id"],
            "name": name,
            "group": _name(group) or "Add-ons",
            "price": _price(o) or 0.0,
            "available": o.get("available") is not False,
            "restaurant": brands.get(_id(o, "restaurantId") or _id(group, "restaurantId"), ""),
        }
        key = (row["restaurant"], row["group"], name, row["price"])      # every menu copy repeats the same options
        if name and key not in seen:
            seen.add(key)
            out.append(row)
    print(f"  ninja add-ons: {len(out)} options in {len({(a['restaurant'], a['group']) for a in out})} groups")
    return out


def read_catalog(page):
    """{"branches": [{"id", "names", "restaurant"}], "products": {restaurant id: [...]}, "addons": [...] or None},
    or None when nothing could be read. Read only."""
    api = _open_api(page)
    if not api:
        print("  ninja menu: the products page sent no request with a login (logged out?) - nothing read")
        return None
    try:
        brands = {r["id"]: str(r.get("nameEn") or r.get("nameAr") or "").strip() for r in _read_all(page, api, "restaurants")[0]}
        branches = [{"id": b["id"], "names": [n for n in (b.get("nameEn"), b.get("nameAr"), _name(b)) if n],
                     "restaurant": _id(b, "restaurantId")} for b in _read_all(page, api, "branches")[0]]
        products = _products(page, api, brands)
    except PortalRefused as e:
        print(f"  ninja menu: {e} - stopped, nothing saved")
        return None
    try:
        addons = _addons(page, api, brands)
    except PortalRefused as e:
        print(f"  ninja add-ons: {e} - stopped, the saved ones stay")
        addons = None
    return {"branches": branches, "products": products, "addons": addons}
