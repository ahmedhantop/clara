"""Keeta orders: the list, and each order's dishes, note and fees."""
import re
from collectors.common.browser import goto, texts, save_debug
from collectors.common.parse import fees_from_lines
from collectors.common.store import post
from collectors.common.recent import recent
from collectors.platforms.keeta import config
from collectors.base import state

TOTAL_RE = re.compile(r"Total\s*\(VAT", re.I)
DETAIL_RE = re.compile(r"Total\s*\(VAT|^\s*\d+\s*x\b", re.I | re.M)


def parse_orders(text):
    parts = re.split(r"\b(\d{16})\b", text)
    rows, seen = [], set()
    for i in range(1, len(parts), 2):
        oid = parts[i]
        if oid in seen:
            continue
        seen.add(oid)
        before = [l.strip() for l in parts[i-1].splitlines() if l.strip()]
        after = [l.strip() for l in parts[i+1].splitlines() if l.strip()]
        sar = re.findall(r"SAR\s*([\d.,]+)", parts[i+1])
        gmt = next((k for k, l in enumerate(after) if "GMT" in l), None)
        rows.append({
            "id": oid, "store": "keeta",
            "status": before[-1] if before else "",
            "customer_name": after[gmt + 1] if gmt is not None and gmt + 1 < len(after) else "",
            "when": after[gmt] if gmt is not None else "",
            "amount": float(sar[0].replace(",", "")) if sar else 0.0,
            "earnings": float(sar[1].replace(",", "")) if len(sar) > 1 else 0.0,
        })
    return rows


def parse_detail(text, oid):
    m = TOTAL_RE.search(text)
    if not m:
        return None
    start = text.rfind(oid, 0, m.start())
    lines = [l.strip() for l in text[start if start >= 0 else 0:m.start()].splitlines() if l.strip()]
    note_lines = []
    for k, l in enumerate(lines):
        if l.lower().startswith("customer note"):
            for x in lines[k + 1:]:
                if re.match(r"^\d+\s*x\b", x, re.I):
                    break
                note_lines.append(x)
            break
    note = " / ".join(note_lines)
    items, cur, k = [], None, 0
    while k < len(lines):
        mm = re.match(r"^(\d+)\s*x\s*(.*)$", lines[k], re.I)
        if not mm:
            k += 1
            continue
        qty, name = int(mm.group(1)), mm.group(2).strip()
        k += 1
        if not 1 <= qty <= 500:                  # not a portion count (an ID or a code): not a dish line
            continue
        if not name and k < len(lines):
            name = lines[k]
            k += 1
        # skip the repeated name, keep the promo line, stop at the SAR price line
        price, promo = 0.0, ""
        while k < len(lines) and not re.match(r"^\d+\s*x\b", lines[k], re.I):
            l = lines[k]
            pm = re.fullmatch(r"SAR\s*([\d.,]+)", l)
            k += 1
            if pm:
                price = float(pm.group(1).replace(",", ""))
                break
            if "promo item" in l.lower():
                promo = l
        if price > 0 or cur is None:
            cur = {"qty": qty, "name": name, "price": price, "options": [], "promo": promo}
            items.append(cur)
        else:
            cur["options"].append({"qty": qty, "name": name})
    return {"items": items, "note": note, "fees": fees_from_lines(text.splitlines(), config.FEES)}


def find_detail(ctx):
    for pg in ctx.pages:
        for t in texts(pg):
            if DETAIL_RE.search(t):
                return pg, t
    return None, None


def strategies(page, oid):
    row = page.locator("tr", has_text=oid).first
    return {
        "status_cell": lambda: row.locator("td").nth(0).click(timeout=3000),
        "store_cell": lambda: row.locator("td").nth(2).click(timeout=3000),
        "id_text": lambda: page.get_by_text(oid).first.click(timeout=3000),
        "short_id": lambda: page.get_by_text("#" + oid[-4:]).first.click(timeout=3000),
        "row": lambda: row.click(timeout=3000),
    }


def cleanup(ctx, page, before):
    for pg in ctx.pages[before:]:
        try: pg.close()
        except Exception: pass
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
    except Exception:
        pass


def read_details(page, oid):
    ctx = page.context
    before = len(ctx.pages)
    todo = list(strategies(page, oid).items())
    if state.click_pref[0]:
        todo.sort(key=lambda kv: kv[0] != state.click_pref[0])
    for name, act in todo:
        try:
            act()
        except Exception:
            continue
        for _ in range(8):
            page.wait_for_timeout(400)
            pg, t = find_detail(ctx)
            if t:
                data = parse_detail(t, oid)
                if data and data["items"]:
                    state.click_pref[0] = name
                    print(f"  items read for {oid[-4:]} (click: {name})")
                    cleanup(ctx, page, before)
                    return data
                save_debug("detail_parse_fail", pg, t)
                cleanup(ctx, page, before)
                return None
        cleanup(ctx, page, before)
    return None


# the Store column of the orders list: which store / branch each order belongs to
STORE_COL_JS = r"""() => {
  const out = {};
  for (const table of document.querySelectorAll('table')) {
    const heads = [...table.querySelectorAll('thead th, thead td')].map(h => (h.innerText || '').trim());
    let col = heads.findIndex(h => /^(store|shop|branch|restaurant|outlet)( name)?$|المتجر|الفرع|المطعم/i.test(h));
    for (const tr of table.querySelectorAll('tbody tr')) {
      const t = tr.innerText || '';
      const m = t.match(/\b\d{16}\b/);
      if (!m) continue;
      const tds = [...tr.querySelectorAll('td')].map(td => (td.innerText || '').trim().replace(/\s*\n\s*/g, ' '));
      out[m[0]] = col >= 0 && col < tds.length ? tds[col] : '';
    }
  }
  return out;
}"""


def split_store(text):
    """'Shawarma Um Ghaidaa(البديع)' -> ('Shawarma Um Ghaidaa', 'Shawarma Um Ghaidaa(البديع)')"""
    t = (text or "").strip()
    if not t or re.search(r"GMT|SAR|\d{6,}", t):
        return "", ""
    rest = re.split(r"\s*[(（]", t)[0].strip()
    return rest, t


def collect_orders(page):
    goto(page, config.ORDERS)
    try:
        page.wait_for_function(r"/\b\d{16}\b/.test(document.body.innerText)", timeout=30000)
    except Exception:
        return 0
    page.wait_for_timeout(1500)
    rows = parse_orders(page.inner_text("body"))
    try:
        stores = page.evaluate(STORE_COL_JS)
    except Exception:
        stores = {}
    for r in rows:
        rest, branch = split_store(stores.get(r["id"], ""))
        if branch:
            r["restaurant"], r["branch"] = rest, branch
    rows = recent(rows)         
    opened = fails = 0
    for r in rows:
        oid = r["id"]
        if (oid not in state.items_cache and state.tries.get(oid, 0) < config.MAX_TRIES
                and opened < config.MAX_NEW_DETAILS and fails < 2):
            opened += 1
            state.tries[oid] = state.tries.get(oid, 0) + 1
            d = read_details(page, oid)
            if d:
                state.items_cache[oid] = d
                fails = 0
            else:
                fails += 1
                print(f"  could not open details for {oid}")
                if fails == 2:
                    save_debug("detail_fail", page)
        if oid in state.items_cache:
            r.update(state.items_cache[oid])
        # link the order to its refund (if the refunds step already saw it)
        if oid in state.refunds_cache:
            ref = state.refunds_cache[oid]
            r["refunded"] = True
            r["refund_amount"] = ref["refund_amount"]
            r["refund_status"] = ref["status"]
        post("/api/orders", r)
    return len(rows)
