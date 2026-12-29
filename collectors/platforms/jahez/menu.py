"""Jahez menu: captured from the page's own data (this feeds Item Sales)."""
import json, re, time
from collectors.common import settings
from collectors.common.browser import goto, save_debug
from collectors.common.store import post

MENU_URL = "https://restaurant-portal.jahez.net/menu-remote?tabIndex=0"
ZW = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
NEXT_SEL = ('button[aria-label*="next" i], [aria-label*="next" i], li.next a, '
            'button:has-text("›"), button:has-text("»"), button:has-text("Next"), button:has-text("التالي")')


def _clean(t):
    return re.sub(r"\s+", " ", ZW.sub("", str(t or ""))).strip()


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _items_from(data, partner):
    """Dishes of one menu-item answer."""
    out = []
    rows = data.get("content") if isinstance(data, dict) else None
    for it in rows or []:
        en, ar = _clean(it.get("englishName")), _clean(it.get("arabicName"))
        price = _num(it.get("price"))
        if not (en or ar) or price is None:
            continue
        name = f"{en} || {ar}" if en and ar and en != ar else (en or ar)     # same way order details name it
        cat = _clean(it.get("categoryEnglishName")) or _clean(it.get("categoryArabicName")) or "Menu"
        out.append({"name": name, "category": cat, "price": price, "original": None, "discount": None,
                    "available": None, "tag": "", "restaurant": partner, "branch": "",
                    "status_code": it.get("status"), "id": str(it.get("productId", ""))})
    return out


def _read_captured(responses):
    items, partner, pages, total = {}, "", None, None
    for r in responses:
        try:
            data = json.loads(r.text())
        except Exception:
            continue
        if "classification-configuration" in r.url and isinstance(data, dict):
            partner = _clean(data.get("partnerName")) or partner
    for r in responses:
        if "menu-portal/menu-item" not in r.url:
            continue
        try:
            data = json.loads(r.text())
        except Exception:
            continue
        if isinstance(data, dict):
            pages = data.get("totalPages", pages)
            total = data.get("totalElements", total)
        for it in _items_from(data, partner):
            items[it["id"] or f"{it['category']}|{it['name']}"] = it
    return list(items.values()), pages, total


def _next_page(page):
    for fr in page.frames:
        try:
            for i in range(fr.locator(NEXT_SEL).count()):
                b = fr.locator(NEXT_SEL).nth(i)
                if b.is_visible() and b.is_enabled() and b.get_attribute("aria-disabled") != "true":
                    b.click(timeout=3000)
                    return True
        except Exception:
            continue
    return False


def collect_menu(page):
    got = []

    def on_resp(resp):
        try:
            if (resp.request.resource_type in ("xhr", "fetch") and "jahez.net" in resp.url
                    and ("menu-portal/menu-item" in resp.url or "classification-configuration" in resp.url)):
                got.append(resp)
        except Exception:
            pass

    page.on("response", on_resp)
    try:
        goto(page, MENU_URL)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(4000)
        items, pages, total = _read_captured(got)
        for _ in range(40):                                   # more pages of dishes: press Next while it brings new ones
            before = len(items)
            if not _next_page(page):
                break
            page.wait_for_timeout(2500)
            items, pages, total = _read_captured(got)
            if len(items) == before:
                break
    finally:
        try:
            page.remove_listener("response", on_resp)
        except Exception:
            pass

    if not items:
        save_debug("jahez_menu_fail", page)
        try:
            json.dump([{"url": r.url, "body": r.text()[:4000]} for r in got],
                      open(f"{settings.SNAP}/jahez_menu_api.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass
        print(f"  jahez menu: no dishes found ({len(got)} answers captured; see jahez_menu_api.json and jahez_menu_fail.png)")
        return []
    if total and len(items) < int(total):
        print(f"  jahez menu: WARNING read {len(items)} of {total} dishes")
    post("/api/menu", {"store": "jahez", "items": items})
    from collectors.platforms.jahez import state
    state.menu_page_ok = True                                 # orders must not overwrite this menu with their own dishes
    cats = len({i["category"] for i in items})
    print(f"[{time.strftime('%H:%M:%S')}] jahez menu: {len(items)} dishes in {cats} categories")
    return items
