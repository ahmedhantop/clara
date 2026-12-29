"""Keeta products of every branch -> the `products` collection (not the menu / Item Sales)."""
import time
from collectors.common.browser import goto, save_debug
from collectors.common.store import post
from collectors.platforms.keeta.text import clean_lines
from collectors.platforms.keeta.menu import parse_categories, parse_items
from collectors.platforms.keeta.branch import collect_by_branch

PRODUCTS_URL = "https://merchant.mykeeta.com/m/web/product"


def open_products(page):
    """Open the products page and return the frame that holds the item list (or None)."""
    goto(page, PRODUCTS_URL)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    for _ in range(10):
        for fr in page.frames:
            try:
                if "Make available" in fr.inner_text("body", timeout=3000):
                    return fr
            except Exception:
                pass
        page.wait_for_timeout(1500)
    return None


def read_store_products(page, name, sid):
    """Every category and item of the store that is selected now."""
    f = None
    for _ in range(6):
        for fr in page.frames:
            try:
                if "Make available" in fr.inner_text("body", timeout=3000):
                    f = fr
                    break
            except Exception:
                pass
        if f:
            break
        page.wait_for_timeout(1500)
    if f is None:
        print(f"  products '{name}': item list not found")
        save_debug("products_fail", page)
        return []
    items = []
    for n, c in enumerate(parse_categories(clean_lines(f.inner_text("body")))):
        try:
            cat = f.get_by_text(c, exact=True).first
            cat.scroll_into_view_if_needed(timeout=2000)
            cat.click(timeout=4000)
            page.wait_for_timeout(1500)
        except Exception as e:
            print(f"  products '{name}' category '{c}': {str(e).splitlines()[0][:60]}")
            if n > 0:
                continue                  # the first category is already open; any other must be clicked
        got = parse_items(clean_lines(f.inner_text("body")))
        try:
            vals = f.locator('[role="switch"]').evaluate_all("els => els.map(e => e.getAttribute('aria-checked'))")
            if len(vals) == len(got) and all(v in ("true", "false") for v in vals):
                for it, v in zip(got, vals):
                    it["available"] = (v == "true")
        except Exception:
            pass
        for it in got:
            it["category"] = c
            it["branch"] = name
        items += got
    return items


def post_store_products(name, sid, items):
    enriched_items = [
        {**it, "store": "keeta", "branch": it.get("branch") or name, "branchId": str(sid)}
        for it in items
    ]
    post("/api/products", {
        "store": "keeta",
        "branch": name,
        "storeId": str(sid),
        "branchId": str(sid),
        "items": enriched_items,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    first = ", ".join(i.get("name", "")[:25] for i in enriched_items[:3])
    print(f"  products '{name}' (ID {sid}): {len(enriched_items)} items | {first}")
def collect_products(page):
    if open_products(page) is None:
        save_debug("products_fail", page)
        print("  products: item list not found (see products_fail.png/.txt in the snapshots folder)")
        return
    collect_by_branch(page, read_store_products, post_store_products)
