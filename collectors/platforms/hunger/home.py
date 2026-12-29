import re, time
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import goto, texts, save_debug
from collectors.platforms.hunger.nav import go
from collectors.common.store import post
from collectors.platforms.hunger.config import BASE
from collectors.platforms.hunger.config import SNAP
from collectors.platforms.hunger.config import STORE
from collectors.platforms.hunger.config import to_float
from collectors.platforms.hunger.config import urls

NUM_LINE = re.compile(r"^(SAR|ر\.س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(SAR|ر\.س|﷼|%)?$")

CURRENCY_ONLY = re.compile(r"^(SAR|SR|ر\.?\s?س|﷼)$", re.I)

LABEL_VALUE = re.compile(r"^([^\d٠-٩:]{2,50}?)\s*[:：]\s*((?:SAR|SR|ر\.?\s?س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(?:SAR|SR|ر\.?\s?س|﷼|%)?)$", re.I)

def figure_lines(pg):
    lines = []
    for t in texts(pg):
        lines += [l.strip() for l in t.splitlines() if l.strip()]
    out, i = [], 0
    while i < len(lines):                 # "SAR" on its own line + number on the next
        if CURRENCY_ONLY.match(lines[i]) and i + 1 < len(lines) and NUM_LINE.match(lines[i + 1]):
            out.append(lines[i] + " " + lines[i + 1]); i += 2
        else:
            out.append(lines[i]); i += 1
    return out

def is_label(l):
    return (not NUM_LINE.match(l) and len(l) < 60 and re.search(r"[A-Za-z؀-ۿ]", l)
            and not re.match(r"^[-+]?[\d.]+%$", l))

def home_metrics(lines):
    out, used = [], set()
    for i, l in enumerate(lines):
        m = LABEL_VALUE.match(l)                      # "Orders: 12"
        if m:
            out.append({"label": m.group(1).strip(), "value": m.group(2).strip(), "change": ""}); used.add(i)
    for i in range(len(lines) - 1):                   # "Orders" / "12"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if is_label(a) and NUM_LINE.match(b):
            chg = lines[i + 2] if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", lines[i + 2]) else ""
            out.append({"label": a, "value": b, "change": chg}); used.update({i, i + 1})
    for i in range(len(lines) - 1):                   # "12" / "Orders"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if NUM_LINE.match(a) and is_label(b):
            out.append({"label": b, "value": a, "change": ""}); used.update({i, i + 1})
    seen, uniq = set(), []
    for m in out:
        if m["label"] not in seen:
            seen.add(m["label"]); uniq.append(m)
    return uniq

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
