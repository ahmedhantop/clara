from collectors.platforms.ninja.config import SNAP
"""ninja: refunds."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.common.store import post
from collectors.platforms.ninja.config import ORDER_STATUS_RE, urls
from collectors.platforms.ninja.core import discover, go, save_debug, wait_rows


def collect_refunds(page):
    if not urls["refunds"]:
        discover(page)
        if not urls["refunds"]:
            print("  refunds: no refunds page found in the menu (see ninja_snapshots/nav.json)")
            return 0, 0
    go(page, "refunds")
    rows, tables = wait_rows(page, ["id", "status", "reason", "when", "refund_amount", "amount", "restaurant", "branch"], 25000)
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
        post("/api/refunds", r)
        n += 1
    return n, 0
