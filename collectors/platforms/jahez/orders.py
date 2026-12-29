import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *
from collectors.common.recent import recent
from collectors.platforms.jahez.core import *
from collectors.platforms.jahez.core import _save


def post_menu_from_orders():
    """Kept only for backward compatibility; intentionally does not overwrite menu."""
    pass


# ---------- orders ----------
def collect_orders(page):
    if not urls["orders"]:
        discover(page)
        if not urls["orders"]:
            return 0

    cap = Capture(page)
    go(page, "orders")
    fields = ["id", "status", "amount", "when", "restaurant", "branch", "customer_name"]
    rows, tables = wait_rows(page, fields)
    for attempt in (1, 2):                 # the orders part said "please refresh": do what it asks
        if rows or not orders_part_failed(page):
            break
        print(f"  orders: Jahez asks to refresh the page - refreshing ({attempt}/2)")
        page.reload(wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(4000)
        rows, tables = wait_rows(page, fields, 30000)
    captured = cap.stop()

    if rows:
        save_tab_storage(page)
    if not rows:
        rows = orders_from_api(captured)
        if rows:
            print(f"  orders: list read from the page's own data ({len(rows)})")
    if not rows:
        save_debug("orders_empty", page, tables)
        save_api("orders_api", captured)
        if orders_part_failed(page):
            print("  orders: Jahez's orders list doesn't load in this Chrome (it says 'please refresh').\n"
                  "  Sign out and in again in the collector's Chrome window (old login page portal.jahez.net),\n"
                  "  open سجل الطلبات once so the orders show, and the collector keeps that sign-in from then on.")
        else:
            print(f"  orders page read but no rows - please send {SNAP}/orders_empty.html and {SNAP}/orders_api.json")
        return 0

    rows = recent(rows)
    save_debug("orders_last", page, rows[:5])

    # Pre-seed details already present in the page's own data
    for r in rows:
        oid = r["id"]
        if r.get("items") and oid not in order_details:
            order_details[oid] = {
                "items": r["items"],
                "note": r.get("note", ""),
                "fees": r.get("fees", {}),
                "branch": r.get("branch", ""),
                "restaurant": r.get("restaurant", ""),
            }

    # Open new orders to read their dishes, note and fees (same pattern as Keeta)
    opened = fails = 0
    for r in rows:
        oid = r["id"]
        if (oid not in order_details and detail_tries.get(oid, 0) < 3
                and opened < MAX_NEW_DETAILS and fails < 2):
            opened += 1
            detail_tries[oid] = detail_tries.get(oid, 0) + 1
            try:
                d = read_order_detail(page, oid)
            except Exception as e:
                print(f"  order {oid}: details not read ({str(e).splitlines()[0][:60]})")
                try:
                    close_detail(page)
                except Exception:
                    pass
                d = None

            if d and d.get("items"):
                d.setdefault("note", "")
                d.setdefault("fees", {})
                d["branch"] = r.get("branch", "")
                d["restaurant"] = r.get("restaurant", "")
                order_details[oid] = d
                fails = 0
                print(f"  items read for {oid[-4:]}: {len(d['items'])} dish(es)")
            else:
                fails += 1
                print(f"  could not open details for {oid}")
                if fails == 2:
                    save_debug("detail_fail", page)

    if opened:
        _save(DETAILS_FILE, dict(list(order_details.items())[-3000:]))   # keep the latest 3000 orders

    # Merge details + refunds into each order and post (same as Keeta)
    ref_cache = globals().get("refunds_cache", {})
    for r in rows:
        r.setdefault("earnings", 0.0)
        oid = r["id"]
        if oid in order_details:
            d = order_details[oid]
            r["items"] = d.get("items", [])
            if d.get("note"):
                r["note"] = d["note"]
            if d.get("fees"):
                r["fees"] = d["fees"]
        if oid in ref_cache:
            ref = ref_cache[oid]
            r["refunded"] = True
            r["refund_amount"] = ref.get("refund_amount", 0.0)
            r["refund_status"] = ref.get("status", "")
        post("/api/orders", r)

    return len(rows)