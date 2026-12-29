"""Keeta home page figures."""
import re
from collectors.common.browser import goto
from collectors.common.store import post
from collectors.platforms.keeta import config


def collect_home(page):
    goto(page, config.HOME)
    page.wait_for_function("document.body.innerText.includes('Est. earnings')", timeout=30000)
    page.wait_for_timeout(1000)
    t = page.inner_text("body")

    def num(label):
        m = re.search(re.escape(label) + r"\s*\n\s*([\d.,]+)\s*(?:\n\s*([-+]?[\d.]+%))?", t)
        return (float(m.group(1).replace(",", "")), m.group(2)) if m else (None, None)

    e, ec = num("Est. earnings"); v, vc = num("Est. valid orders")
    post("/api/overview", {"store": "keeta", "earnings": e, "earnings_change": ec,
        "valid_orders": v, "orders_change": vc, "open_stores": num("Open stores")[0] or 0,
        "busy_stores": num("Busy stores")[0] or 0, "closed_stores": num("Closed stores")[0] or 0})
