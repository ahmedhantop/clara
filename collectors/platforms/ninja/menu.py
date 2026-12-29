import re
import time
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from collectors.common.browser import dismiss_popups, goto
from collectors.platforms.ninja import config as cfg

try:
    from collectors.platforms.hunger.config import to_float
except Exception:
    def to_float(val):
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (int, float)):
            return float(val)
        s = re.sub(r"[^0-9.-]", "", str(val))
        try:
            return float(s) if s else None
        except ValueError:
            return None

API_HOST = "food-vendor-portal.ananinja.com"
ADDON_RE = re.compile(r"addon|add-on|modifier|option[-_]?group", re.I)


def _dismiss_ninja_modal(page):
    dismiss_popups(page)
    for label in ("Get Started", "×", "Close", "إغلاق"):
        try:
            btn = page.get_by_role("button", name=label).first
            if btn.is_visible(timeout=800):
                btn.click(timeout=1500)
                page.wait_for_timeout(400)
        except Exception:
            pass


def _page_url_with_number(url: str, page_num: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    qs["page[number]"] = [str(page_num)]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


def _extract_name(attrs: dict) -> str:
    for k in ("name", "nameEn", "name_en", "nameAr", "name_ar", "title", "label"):
        v = attrs.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _parse_jsonapi_products(payload: dict, cat_map: dict[str, str]) -> list[dict]:
    rows = payload.get("data")
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("id") or "")
        attrs = row.get("attributes") if isinstance(row.get("attributes"), dict) else row
        name = _extract_name(attrs)
        if not name:
            continue
        cat_id = str(attrs.get("categoryId") or attrs.get("category_id") or "")
        rels = row.get("relationships") if isinstance(row.get("relationships"), dict) else {}
        if not cat_id and isinstance(rels.get("category"), dict):
            d = rels["category"].get("data")
            if isinstance(d, dict):
                cat_id = str(d.get("id") or "")
        category = cat_map.get(cat_id) or str(attrs.get("categoryName") or "Menu")
        price = to_float(attrs.get("price"))
        imgs = attrs.get("imageUrls") or attrs.get("images") or []
        img_url = imgs[0] if imgs and isinstance(imgs[0], str) else None
        out.append({
            "id": pid,
            "name": name,
            "category": category,
            "price": price,
            "main_price": price,
            "currency": attrs.get("currency") or "SAR",
            "available": bool(attrs.get("available", True)),
            "image_url": img_url,
            "restaurant_id": attrs.get("restaurantId"),
            "store": "ninja",
        })
    return out


def _post_json(path: str, payload: dict):
    try:
        from collectors.common.store import post
        post(path, payload)
    except Exception as e:
        print(f"  ninja post {path} failed: {str(e).splitlines()[0]}")


def collect_products(page, url=None) -> list[dict]:
    target = url or getattr(cfg, "PRODUCTS_URL", "https://restaurant-portal.ananinja.com/restaurants/products")
    cat_map: dict[str, str] = {}
    captured_pages: dict[int, tuple[dict, str]] = {}
    auth_headers: dict[str, str] = {}

    def on_request(req):
        u = req.url or ""
        if API_HOST in u:
            hdr = req.headers.get("authorization")
            if hdr:
                auth_headers["Authorization"] = hdr

    def on_response(resp):
        u = resp.url or ""
        if API_HOST not in u or not (200 <= resp.status < 300):
            return
        if resp.request.resource_type not in ("xhr", "fetch"):
            return
        ct = (resp.headers.get("content-type") or "").lower()
        if "json" not in ct:
            return
        try:
            body = resp.json()
        except Exception:
            return
        if not isinstance(body, dict):
            return
        if "/restaurants/categories" in u:
            for item in body.get("data") or []:
                if isinstance(item, dict):
                    attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else {}
                    cname = _extract_name(attrs)
                    if item.get("id") and cname:
                        cat_map[str(item["id"])] = cname
        elif "/restaurants/products" in u:
            qs = parse_qs(urlparse(u).query)
            pnum = int((qs.get("page[number]") or ["1"])[0] or "1")
            captured_pages[pnum] = (body, u)

    page.on("request", on_request)
    page.on("response", on_response)
    try:
        goto(page, target)
        page.wait_for_timeout(2500)
        _dismiss_ninja_modal(page)
        try:
            page.wait_for_response(lambda r: "/restaurants/products" in (r.url or ""), timeout=12000)
        except Exception:
            pass
        page.wait_for_timeout(2500)
    finally:
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass
        try:
            page.remove_listener("request", on_request)
        except Exception:
            pass

    if not captured_pages:
        print("  ninja products: 0 items read, keeping the previous data")
        return []

    first_body, first_url = captured_pages[sorted(captured_pages)[0]]
    meta = first_body.get("meta") if isinstance(first_body.get("meta"), dict) else {}
    meta_page = meta.get("page") if isinstance(meta.get("page"), dict) else {}
    total_pages = int(
        meta.get("total_pages")
        or meta.get("totalPages")
        or meta_page.get("totalPages")
        or 1
    )
    page_size = int(parse_qs(urlparse(first_url).query).get("page[size]", ["100"])[0] or "100")

    pnum = max(captured_pages) + 1
    while pnum <= max(total_pages, 50):
        if not auth_headers.get("Authorization"):
            break
        next_url = _page_url_with_number(first_url, pnum)
        try:
            r = page.request.get(next_url, headers=auth_headers, timeout=12000)
            if r.status in (401, 403) or not r.ok:
                break
            body = r.json()
            rows = body.get("data") if isinstance(body, dict) else None
            if not rows:
                break
            captured_pages[pnum] = (body, next_url)
            if total_pages <= 1 and len(rows) < page_size:
                break
        except Exception:
            break
        pnum += 1

    items: list[dict] = []
    seen: set[str] = set()
    for pnum in sorted(captured_pages):
        body, _ = captured_pages[pnum]
        for prod in _parse_jsonapi_products(body, cat_map):
            key = prod["id"] or f"{prod['category']}:{prod['name']}"
            if key in seen:
                continue
            seen.add(key)
            items.append(prod)

    if not items:
        print("  ninja products: 0 items read, keeping the previous data")
        return []

    _post_json("/api/menu", {"store": "ninja", "items": items})
    print(f"[{time.strftime('%H:%M:%S')}] ninja products: {len(items)} items")
    return items


def collect_addons(page, url=None) -> list[dict]:
    target = url or getattr(cfg, "ADDONS_URL", "https://restaurant-portal.ananinja.com/restaurants/addons")
    addons: list[dict] = []
    auth_headers: dict[str, str] = {}

    def on_request(req):
        u = req.url or ""
        if API_HOST in u:
            hdr = req.headers.get("authorization")
            if hdr:
                auth_headers["Authorization"] = hdr

    def on_response(resp):
        u = resp.url or ""
        if not (200 <= resp.status < 300) or not ADDON_RE.search(u):
            return
        if resp.request.resource_type not in ("xhr", "fetch"):
            return
        ct = (resp.headers.get("content-type") or "").lower()
        if "json" not in ct:
            return
        try:
            body = resp.json()
        except Exception:
            return
        rows = body.get("data") if isinstance(body, dict) else (body if isinstance(body, list) else [])
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            attrs = row.get("attributes") if isinstance(row.get("attributes"), dict) else row
            name = _extract_name(attrs)
            if not name:
                continue
            addons.append({
                "id": str(row.get("id") or ""),
                "name": name,
                "price": to_float(attrs.get("price")),
                "group": str(attrs.get("groupName") or attrs.get("group") or "Add-ons"),
                "store": "ninja",
            })

    page.on("request", on_request)
    page.on("response", on_response)
    try:
        goto(page, target)
        page.wait_for_timeout(2000)
        _dismiss_ninja_modal(page)
        page.wait_for_timeout(3000)
    finally:
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass
        try:
            page.remove_listener("request", on_request)
        except Exception:
            pass

    if not addons:
        print("  ninja addons: 0 items read, keeping the previous data")
        return []

    _post_json("/api/ninja/addons", {"store": "ninja", "items": addons})
    print(f"[{time.strftime('%H:%M:%S')}] ninja addons: {len(addons)} items")
    return addons
