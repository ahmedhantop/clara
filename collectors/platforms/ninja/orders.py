from collectors.platforms.ninja.config import SNAP
"""ninja: orders."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.common.store import post, db
from collectors.common.recent import recent
from collectors.common.settings import PORTAL_ID

from collectors.platforms.ninja.config import DETAILS_FILE, DETAIL_COLS, DISHES_FILE, MAX_NEW_DETAILS, ORDER_PAGE, STORE, dishes, urls
from collectors.platforms.ninja.core import _save, discover, fees_from_lines, go, goto, page_lines, read_tables, save_debug, to_float, wait_rows
from collectors.platforms.ninja.state import detail_tries, order_details


def _saved_branch_names():
    try:
        col = db.collection("portals").document(PORTAL_ID).collection("branches")
        return [
            (d.to_dict() or {}).get("name", "")
            for d in col.stream()
            if d.id != "unassigned" and (d.to_dict() or {}).get("name")
        ]
    except Exception as e:
        print("  _saved_branch_names error:", str(e)[:100])
        return []


def restaurant_of(branch):
    """'Burger Diwany - Jeddah - Al Murjan (Cloud Inside Beefo)' -> 'Burger Diwany'"""
    return re.split(r"\s+[-–]\s+", branch or "")[0].strip()


def learn_dishes(detail, restaurant=""):
    """Add the dishes of one order to the dish list. Returns True when something new was learned."""
    rest = restaurant or restaurant_of(detail.get("branch", ""))
    rest = re.sub(r"\s*[-–]\s*#\s*\d+\s*$", "", rest).strip()
    changed = False
    for it in detail.get("items", []):
        if not 1 <= int(it.get("qty") or 1) <= 500 or not it.get("name"):
            continue                      # an ID read as a quantity: not a dish
        if (it.get("price") or 0) <= 0:
            continue
        key = f"{rest}|{it['name']}"
        d = dishes.get(key)
        if not d:
            dishes[key] = d = {"name": it["name"], "restaurant": rest, "price": it["price"], "branches": []}
            changed = True
        if it["price"] and d["price"] != it["price"]:
            d["price"] = it["price"]; changed = True
        br = detail.get("branch", "")
        if br and br not in d["branches"]:
            d["branches"].append(br); changed = True
        d["last_seen"] = time.strftime("%Y-%m-%d")
    return changed


def post_menu_from_dishes():
    raw_items = [
        {
            "name": d["name"],
            "category": "From orders",
            "price": d["price"],
            "original": None,
            "discount": None,
            "available": None,
            "restaurant": d["restaurant"],
            "branch": (d["branches"][0] if d.get("branches") else ""),
            "branches": d["branches"],
            "tag": "",
        }
        for d in dishes.values()
        if (d.get("price") or 0) > 0
    ]
    if not raw_items:
        return
    branches = _saved_branch_names()
    if branches:
        for bname in branches:
            tagged = [{**it, "branch": bname} for it in raw_items]
            post("/api/menu", {"store": STORE, "items": tagged})
        print(f"  menu: {len(raw_items)} dishes posted to {len(branches)} branch(es)")
    else:
        post("/api/menu", {"store": STORE, "items": raw_items})
        print(f"  menu: {len(raw_items)} dishes (from orders)")


def label_value(lines, labels):
    for i, l in enumerate(lines[:-1]):
        if l.strip() in labels:
            return lines[i + 1].strip()
    return ""


def read_order_detail(pg, oid):
    goto(pg, ORDER_PAGE.format(id=oid))
    try:
        pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception:
        pass
    end = time.time() + 15
    while True:
        for t in read_tables(pg, 0):
            heads = t["heads"]
            idx, used = {}, set()
            for field, rx in DETAIL_COLS:
                r = re.compile(rx, re.I)
                for i, h in enumerate(heads):
                    if i not in used and r.search((h or "").strip()):
                        idx[field] = i; used.add(i); break
            if "name" not in idx or "qty" not in idx:
                continue
            items = []
            for cells in t["rows"]:
                cell = lambda f: cells[idx[f]].strip() if f in idx and idx[f] < len(cells) else ""
                name = cell("name").split(" | ")[0].strip()
                variant = cell("variant").split(" | ")[0].strip()
                if variant and variant != name and variant != "-":   # e.g. a size: "Chicken Burger (Large)"
                    name = f"{name} ({variant})"
                qty = int(to_float(cell("qty")) or 1)
                if not 1 <= qty <= 500:          # an ID or code read as a quantity: not a dish line
                    continue
                unit = to_float(cell("unit")) or (to_float(cell("total")) / qty if qty else 0.0)
                if name:
                    items.append({"qty": qty, "name": name, "price": round(unit, 2), "options": [], "promo": ""})
            if items:
                lines = page_lines(pg)
                note = label_value(lines, ("ملاحظات", "ملاحظة العميل", "Customer note", "Customer Note", "Note", "Notes"))
                return {
                    "items": items,
                    "note": note,
                    "fees": fees_from_lines(lines),
                    "branch": label_value(lines, ("الفرع", "Branch")),
                    "payment": label_value(lines, ("وسيلة الدفع", "Payment method", "Payment Method")),
                }
        if time.time() > end:
            save_debug("order_detail_fail", pg)
            return None
        pg.wait_for_timeout(1500)


def collect_orders(page):
    if not urls["orders"]:
        discover(page)
        if not urls["orders"]:
            return 0
    go(page, "orders")
    rows, tables = wait_rows(page, ["id", "status", "amount", "when", "restaurant", "branch", "customer_name"])
    if not rows:
        save_debug("orders_empty", page, tables)
        print(f"  orders page read but no rows - see {SNAP}/orders_empty.png")
        return 0
    rows = recent(rows)
    save_debug("orders_last", page, rows[:5])

    opened = fails = 0
    for r in rows:                                   # open new orders to read their dishes, note and fees
        oid = r["id"]
        if (oid in order_details or detail_tries.get(oid, 0) >= 3
                or opened >= MAX_NEW_DETAILS or fails >= 2):
            continue
        opened += 1
        detail_tries[oid] = detail_tries.get(oid, 0) + 1
        try:
            d = read_order_detail(page, oid)
            if d is not None and not d.get("branch"):
                d["branch"] = (r.get("branch") or r.get("restaurant") or "").strip()
        except Exception as e:
            print(f"  order {oid}: details not read ({str(e).splitlines()[0][:60]})")
            d = None
        if d and d.get("items"):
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

    ref_cache = globals().get("refunds_cache", {})
    for r in rows:
        r.setdefault("earnings", 0.0)
        oid = r["id"]
        d = order_details.get(oid)
        if d:
            r["items"] = d.get("items", [])
            if d.get("note"):
                r["note"] = d["note"]
            if d.get("fees"):
                r["fees"] = d["fees"]
            if d.get("payment"):
                r["payment"] = d["payment"]
            if not r.get("branch") and d.get("branch"):
                r["branch"] = d["branch"]
        if oid in ref_cache:
            ref = ref_cache[oid]
            r["refunded"] = True
            r["refund_amount"] = ref.get("refund_amount", 0.0)
            r["refund_status"] = ref.get("status", "")
        post("/api/orders", r)
    return len(rows)