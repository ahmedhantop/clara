import re
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import save_debug
from collectors.platforms.hunger.nav import discover, go
from collectors.platforms.hunger.tables import wait_rows
from collectors.common.store import post
from collectors.platforms.hunger.sections import ORDER_STATUS_RE
from collectors.platforms.hunger.config import SNAP
from collectors.platforms.hunger.config import urls

refunds_cache = {}


def collect_refunds(page):
    if not urls["refunds"]:
        discover(page)
        if not urls["refunds"]:
            print("  refunds: no refunds page found in the menu (see hungerstation_snapshots/nav.json)")
            return 0, 0
    go(page, "refunds")
    rows, tables = wait_rows(
        page,
        ["id", "status", "reason", "when", "refund_amount", "amount", "restaurant", "branch"],
        25000,
    )
    if not rows:
        save_debug("refunds_empty", page, tables)
        print(f"  refunds page read but no rows - see {SNAP}/refunds_empty.png")
        return 0, 0
    save_debug("refunds_last", page, rows[:5])
    n = 0
    for r in rows:
        looks_like_order = not r.get("reason") and ORDER_STATUS_RE.search(r.get("status", "") or "")
        if looks_like_order:            # an Order History row, not a compensation
            o = {k: v for k, v in r.items() if k not in ("reason", "refund_amount")}
            o.setdefault("earnings", 0.0)
            post("/api/orders", o)
            continue
        r["order_amount"] = r.pop("amount", 0.0)
        if not r.get("refund_amount"):
            r["refund_amount"] = r["order_amount"]
        refunds_cache[r["id"]] = r
        post("/api/refunds", r)
        n += 1
    return n, 0