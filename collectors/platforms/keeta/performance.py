"""Keeta Performance page: every tab x every period."""
import time
from collectors.common.browser import texts, save_debug
from collectors.common.store import post
from collectors.platforms.keeta import config
from collectors.platforms.keeta.nav import open_section
from collectors.platforms.keeta.text import best_lines, metrics, click_anywhere


def parse_item_table(text):
    toks = [t.strip() for t in text.replace("\t", "\n").splitlines() if t.strip()]
    if "Average price" not in toks:
        return []
    i = toks.index("Average price") + 1
    while i < len(toks) and toks[i] in ("Value", "Change"):
        i += 1
    keys = ["stores", "exposure", "exposure_chg", "conv", "conv_chg", "cart", "cart_chg",
            "volume", "volume_chg", "avg_price", "price_chg"]
    rows = []
    while i + 11 < len(toks) and toks[i] != "Store list":
        vals = toks[i + 1:i + 12]
        if not (vals[0].isdigit() and vals[1].replace(",", "").isdigit()):
            break
        row = {"name": toks[i]}
        row.update(dict(zip(keys, vals)))
        rows.append(row)
        i += 12
    return rows


def read_item_rows(pg):
    def grab():
        for t in texts(pg):
            if "Brand item" in t:
                return parse_item_table(t)
        return []
    rows = grab()
    if click_anywhere(pg, "2"):
        pg.wait_for_timeout(1500)
        have = {r["name"] for r in rows}
        rows += [r for r in grab() if r["name"] not in have]
        click_anywhere(pg, "1")
    return rows


def collect_performance(page):
    pg, popup = open_section(page, "Performance")
    if pg is None:
        print("  performance: not found in sidebar")
        return
    data = {}
    for tab in config.PERF_TABS:
        if not click_anywhere(pg, tab):
            print(f"  performance tab '{tab}': not found")
            continue
        pg.wait_for_timeout(2000)
        data[tab] = {}
        for period in config.PERIODS:
            if not click_anywhere(pg, period):
                continue
            pg.wait_for_timeout(2500)
            lines = best_lines(pg)
            entry = {"metrics": metrics(lines), "lines": lines[:200]}
            if tab == "Items":
                entry["table"] = read_item_rows(pg)
            data[tab][period] = entry
        if not data[tab]:
            lines = best_lines(pg)
            data[tab]["Current"] = {"metrics": metrics(lines), "lines": lines[:200]}
        n = sum(len(v["metrics"]) for v in data[tab].values())
        print(f"  performance '{tab}': {len(data[tab])} periods, {n} metrics")
    save_debug("performance_last", pg)
    post("/api/keeta/performance", {"updated": time.strftime("%H:%M:%S"), "data": data})
    if popup:
        pg.close()
