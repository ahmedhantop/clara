from collectors.platforms.hunger import config as cfg
from collectors.common.browser import save_debug
from collectors.platforms.hunger.nav import discover, go
from collectors.platforms.hunger.tables import wait_rows
from collectors.common.store import post
from collectors.common.recent import recent
from collectors.platforms.hunger.config import SNAP
from collectors.platforms.hunger.config import urls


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

    ref_cache = globals().get("refunds_cache", {})
    for r in rows:
        r.setdefault("earnings", 0.0)
        oid = r["id"]
        if oid in ref_cache:
            ref = ref_cache[oid]
            r["refunded"] = True
            r["refund_amount"] = ref.get("refund_amount", 0.0)
            r["refund_status"] = ref.get("status", "")
        post("/api/orders", r)
    return len(rows)