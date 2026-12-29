import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *

from collectors.platforms.jahez.core import *
from collectors.platforms.jahez.sections import figure_lines, home_metrics

def collect_home(page):
    if urls.get("home"):
        go(page, "home")
    else:
        goto(page, BASE)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    metrics, end = [], time.time() + 25           # dashboards fill in their numbers late
    while True:
        new = home_metrics(figure_lines(page))
        if new and new == metrics or time.time() > end:
            metrics = new or metrics
            break
        metrics = new
        page.wait_for_timeout(2000)
    def find(rx):
        for m in metrics:
            if re.search(rx, m["label"], re.I):
                return to_float(m["value"])
        return None
    post("/api/overview", {
        "store": STORE,
        "earnings": find(r"sales|revenue|earning|المبيعات|الإيرادات|الأرباح"),
        "valid_orders": find(r"orders|الطلبات"),
        "earnings_change": None, "orders_change": None,
        "open_stores": None, "busy_stores": 0, "closed_stores": 0,
        "metrics": metrics[:40], "page": page.url, "updated": time.strftime("%H:%M:%S"),
    })
    save_debug("home_last", page, metrics[:40])
    if not metrics:
        print(f"  home: no figures found on {page.url} - see {SNAP}/home_last.png")

# The hub Chrome (start_hub_chrome.sh on a Mac, the hub-chrome service on the server).
# If it is running, the collector opens its own tab there and uses the logins in that window.
