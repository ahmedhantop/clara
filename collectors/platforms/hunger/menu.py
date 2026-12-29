import re, time
from urllib.parse import parse_qs, urlparse
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import dismiss_popups
from collectors.platforms.hunger.tables import read_tables
from collectors.platforms.hunger.config import to_float

MENU_NAME_RE = re.compile(r"menu|products|القائمة|المنيو|قائمة الطعام|المنتجات", re.I)

MENU_URL = getattr(
    cfg,
    "MENU_URL",
    "https://partner-app.hungerstation.com/menu-management-v2",
)

CATALOG_API_BASE = getattr(
    cfg,
    "CATALOG_API_BASE",
    "https://vendor-api-sa.me.restaurant-partners.com/api/5/platforms/HS_SA/vendors",
)


def _extract_vendor_id(url: str) -> str | None:
    qs = parse_qs(urlparse(url or "").query)
    raw = (qs.get("vendor") or [None])[0]
    if not raw:
        return getattr(cfg, "DEFAULT_VENDOR_ID", None)
    return raw.split(";")[-1].split("%3B")[-1]


def goto_menu(page, url=None):
    """Navigate directly to HungerStation's menu-management page."""
    target = url or getattr(cfg, "MENU_URL", MENU_URL)

    def _nav(u):
        try:
            page.goto(u, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            try:
                from collectors.common.browser import goto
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


def _parse_menu_tables(tables):
    """Fallback HTML table parser if API interception returns nothing."""
    items = []
    for tbl in tables or []:
        heads = [str(h or "").strip().lower() for h in (tbl.get("heads") or [])]
        rows = tbl.get("rows") or []
        if not rows:
            continue

        def col_idx(patterns):
            for i, h in enumerate(heads):
                if any(re.search(p, h, re.I) for p in patterns):
                    return i
            return -1

        name_i = col_idx([r"name", r"item", r"product", r"dish", r"اسم", r"الصنف", r"المنتج"])
        cat_i = col_idx([r"categor", r"section", r"التصنيف", r"الفئة", r"القسم"])
        price_i = col_idx([r"price", r"amount", r"السعر", r"المبلغ"])
        status_i = col_idx([r"status", r"availab", r"الحالة", r"متوفر"])

        for r in rows:
            if not isinstance(r, (list, tuple)) or not r:
                continue
            name = str(r[name_i] if 0 <= name_i < len(r) else r[0] or "").strip()
            if not name:
                continue
            category = str(r[cat_i] if 0 <= cat_i < len(r) else "Menu").strip() or "Menu"
            price_raw = r[price_i] if 0 <= price_i < len(r) else None
            price = to_float(price_raw) if price_raw is not None else None
            status_raw = str(r[status_i] if 0 <= status_i < len(r) else "").strip().lower()
            available = None
            if status_raw:
                if re.search(r"off|hidden|unavailable|sold|غير|متوقف|مخفي|نفذ", status_raw):
                    available = False
                elif re.search(r"on|active|available|visible|متوفر|ظاهر|مفعل", status_raw):
                    available = True

            items.append({
                "name": name,
                "category": category,
                "price": price,
                "main_price": price,
                "available": available,
                "store": "hungerstation",
            })
    return items


def _unwrap_products(data) -> list[dict]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("products", "items", "data", "results"):
            val = data.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
    return []


def _collect_from_api(page, target_url: str) -> list[dict]:
    catalogs_by_vendor: dict[str, dict] = {}
    products_by_key: dict[tuple[str, str, str], list[dict]] = {}

    def on_response(resp):
        url = resp.url
        if resp.status < 200 or resp.status >= 300:
            return
        if resp.request.resource_type not in ("xhr", "fetch"):
            return
        if "json" not in (resp.headers.get("content-type") or "").lower():
            return
        try:
            if "/vendors/" in url and "/catalogs" in url and "/categories/" not in url:
                after = url.split("/vendors/", 1)[1]
                vid = after.split("/", 1)[0]
                payload = resp.json()
                if vid and isinstance(payload, dict):
                    catalogs_by_vendor[vid] = payload
            elif "/vendors/" in url and "/catalogs/" in url and "/categories/" in url and "/products" in url:
                after = url.split("/vendors/", 1)[1].split("?", 1)[0]
                segs = after.split("/")
                vid = segs[0] if segs else ""
                cat_id = segs[segs.index("catalogs") + 1] if "catalogs" in segs else ""
                cid = segs[segs.index("categories") + 1] if "categories" in segs else ""
                raw_list = _unwrap_products(resp.json())
                if vid and cat_id and cid:
                    products_by_key[(vid, cat_id, cid)] = raw_list
        except Exception:
            pass

    page.on("response", on_response)
    try:
        goto_menu(page, target_url)
        page.wait_for_timeout(5000)
    finally:
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass

    print(f"  hunger menu api: vendors={list(catalogs_by_vendor.keys())} prod_keys={len(products_by_key)}")
    if not catalogs_by_vendor:
        print(f"  hunger menu api miss: no catalogs captured on {page.url}")
        return []

    items: list[dict] = []
    seen: set[tuple[str, str]] = set()

    for vendor_id, payload in catalogs_by_vendor.items():
        cat_entries = payload.get("catalogs")
        if not isinstance(cat_entries, list):
            continue
        for cat_entry in cat_entries:
            if not isinstance(cat_entry, dict):
                continue
            catalog_id = str(cat_entry.get("id") or "")
            catalog_name = (cat_entry.get("name") or "").strip()
            cats = cat_entry.get("categories") or []
            for cat in cats:
                if not isinstance(cat, dict):
                    continue
                cid = str(cat.get("id") or "")
                cname = (cat.get("name") or "Menu").strip() or "Menu"
                raw_prods = products_by_key.get((vendor_id, catalog_id, cid))
                if raw_prods is None and catalog_id and cid:
                    prod_url = (
                        f"{CATALOG_API_BASE}/{vendor_id}/catalogs/{catalog_id}"
                        f"/categories/{cid}/products?locale=en-SA&sizeSupport=true"
                    )
                    try:
                        r = page.request.get(prod_url, timeout=15000)
                        if r.ok:
                            raw_prods = _unwrap_products(r.json())
                    except Exception:
                        raw_prods = []

                for p in raw_prods or []:
                    name = (p.get("name") or "").strip()
                    if not name:
                        continue
                    pid = str(p.get("id") or "")
                    category = ((p.get("category") or {}).get("name") or cname).strip() or cname
                    dedupe_key = (vendor_id, pid or f"{catalog_id}:{category}:{name}")
                    if dedupe_key in seen:
                        continue
                    seen.add(dedupe_key)
                    price = to_float(p.get("unitPrice"))
                    imgs = p.get("images") or []
                    img_url = imgs[0].get("url") if imgs and isinstance(imgs[0], dict) else None
                    items.append({
                        "id": pid,
                        "name": name,
                        "category": category,
                        "price": price,
                        "main_price": price,
                        "currency": p.get("currency") or "SAR",
                        "active": bool(p.get("active", True)),
                        "available": bool((p.get("availability") or {}).get("available", True)),
                        "image_url": img_url,
                        "vendor_id": vendor_id,
                        "catalog_id": catalog_id,
                        "catalog_name": catalog_name,
                        "store": "hungerstation",
                    })
    return items


def read_menu(page=None, url=None, post_items=False):
    """Read HungerStation menu items (expected by hunger/section.py)."""
    if page is None:
        return []
    target = url or getattr(cfg, "MENU_URL", MENU_URL)
    try:
        items = _collect_from_api(page, target)
        if not items:
            items = _parse_menu_tables(read_tables(page))
        if not items:
            print("  menu: 0 items read, keeping the previous data")
            return []
        if post_items:
            try:
                from collectors.common.store import post
                post("/api/menu", {"store": "hungerstation", "items": items})
            except Exception as e:
                print(f"  hunger menu post failed: {str(e).splitlines()[0]}")
        return items
    except Exception as e:
        print(f"  hunger read_menu error: {str(e).splitlines()[0]}")
        return []


def collect_menu(page, url=None):
    """Navigate, parse, and post HungerStation menu items."""
    items = read_menu(page, url=url, post_items=True)
    print(f"[{time.strftime('%H:%M:%S')}] hunger menu: {len(items)} items")
    return items
