import re, time
from collectors.platforms.hunger import config as cfg
from collectors.platforms.hunger.config import AR_DIGITS
from collectors.platforms.hunger.config import STORE
from collectors.platforms.hunger.config import to_float

TABLE_JS = r"""() => {
  const out = [];
  const txt = e => (e.innerText || '').trim().replace(/\s*\n\s*/g, ' | ');
  document.querySelectorAll('table').forEach(t => {
    let heads = [...t.querySelectorAll('thead th, thead td')].map(txt);
    let rows = [...t.querySelectorAll('tbody tr')].map(r => [...r.querySelectorAll('td')].map(txt));
    if (!heads.length && rows.length) heads = [...t.querySelectorAll('tr:first-child th')].map(txt);
    rows = rows.filter(r => r.length > 1);
    if (rows.length) out.push({heads, rows});
  });
  document.querySelectorAll('[role="table"], [role="grid"]').forEach(t => {
    const heads = [...t.querySelectorAll('[role="columnheader"]')].map(txt);
    const rows = [...t.querySelectorAll('[role="row"]')]
      .map(r => [...r.querySelectorAll('[role="cell"], [role="gridcell"]')].map(txt))
      .filter(r => r.length > 1);
    if (rows.length) out.push({heads, rows});
  });
  return out;
}"""

def read_tables(pg, wait_ms=20000):
    end = time.time() + wait_ms / 1000
    while True:
        tables = []
        for f in pg.frames:
            try:
                tables += f.evaluate(TABLE_JS)
            except Exception:
                pass
        if tables or time.time() > end:
            return tables
        pg.wait_for_timeout(1000)

COLS = {
    "id":            r"order\s*(id|no|number|#)|^#$|^id$|رقم\s*الطلب|^رقم$|^الطلب$|^الطلب\s*#?$",
    "status":        r"status|state|الحالة|حالة",
    "refund_amount": r"refund|compensat|المسترد|الاسترداد|الاسترجاع|التعويض",
    "amount":        r"total|amount|price|value|subtotal|المبلغ|الإجمالي|الاجمالي|المجموع|القيمة|السعر",
    "when":          r"date|time|created|placed|التاريخ|الوقت|وقت",
    "customer_name": r"customer|client|العميل|اسم",
    "reason":        r"reason|السبب|سبب",
    "restaurant":    r"restaurant|brand|vendor|^store$|store\s*name|المطعم|المتجر|العلامة",
    "branch":        r"branch|location|outlet|الفرع|فرع",
}

def map_columns(heads, fields):
    idx, used = {}, set()
    for field in fields:
        rx = re.compile(COLS[field], re.I)
        for i, h in enumerate(heads):
            if i not in used and rx.search(h or ""):
                idx[field] = i; used.add(i); break
    return idx

ID_CELL = re.compile(r"#?\s*([A-Za-z]{0,4}-?\d{4,})")

def rows_from_tables(tables, fields):
    out, seen = [], set()
    for t in tables:
        heads = t["heads"]
        idx = map_columns(heads, fields)
        for cells in t["rows"]:
            cell = lambda f: cells[idx[f]] if f in idx and idx[f] < len(cells) else ""
            raw_id = cell("id")
            m = ID_CELL.search(raw_id.translate(AR_DIGITS)) if raw_id else None
            if not m:   # no id column found: take the first cell that looks like an order number
                m = next((ID_CELL.search(c.translate(AR_DIGITS)) for c in cells
                          if ID_CELL.fullmatch(c.translate(AR_DIGITS).strip())), None)
            if not m:
                continue
            oid = m.group(1)
            if oid in seen:
                continue
            seen.add(oid)
            row = {"id": oid, "store": STORE, "raw": cells,
                   "columns": dict(zip(heads, cells)) if heads else {}}
            for f in fields:
                if f == "id":
                    continue
                v = cell(f)
                row[f] = to_float(v) if f in ("amount", "refund_amount") else v
            out.append(row)
    return out

CARD_JS = r"""() => {
  const ID = /(?:#|order\s*(?:no\.?|number|id)?\s*[:#]?|رقم\s*الطلب\s*[:#]?)\s*([0-9٠-٩]{4,})/gi;
  const ids = t => new Set([...(t || '').matchAll(ID)].map(m => m[1]));
  const out = [];
  for (const e of document.querySelectorAll('body *')) {
    if (!e.offsetParent && e.tagName !== 'BODY') continue;          // hidden
    const t = e.innerText || '';
    if (t.length > 1500 || ids(t).size !== 1) continue;
    const p = e.parentElement;
    if (p && p !== document.body && ids(p.innerText).size === 1) continue;   // keep the whole card
    out.push(t);
  }
  return out;
}"""

MONEY = re.compile(r"(?:SAR|SR|ر\.?\s?س|﷼)\s*([0-9٠-٩][0-9٠-٩.,٫٬]*)|([0-9٠-٩][0-9٠-٩.,٫٬]*)\s*(?:SAR|SR|ر\.?\s?س|﷼)", re.I)

CARD_ID = re.compile(r"(?:#|order\s*(?:no\.?|number|id)?\s*[:#]?|رقم\s*الطلب\s*[:#]?)\s*([0-9٠-٩]{4,})", re.I)

DATE_RE = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}(?:[ ,T]+\d{1,2}:\d{2}(?:\s*[AP]M)?)?|\d{1,2}:\d{2}\s*(?:[AP]M)?", re.I)

def rows_from_cards(pg, fields):
    texts_ = []
    for f in pg.frames:
        try:
            texts_ += f.evaluate(CARD_JS)
        except Exception:
            pass
    out, seen = [], set()
    for t in texts_:
        m = CARD_ID.search(t)
        if not m:
            continue
        oid = m.group(1).translate(AR_DIGITS)
        if oid in seen:
            continue
        seen.add(oid)
        lines = [l.strip() for l in t.splitlines() if l.strip()]
        money = [to_float(a or b) for a, b in MONEY.findall(t)]
        row = {"id": oid, "store": STORE, "raw": lines[:15], "columns": {}}
        for f in fields:
            if f == "id":
                continue
            if f == "status":
                row[f] = next((l for l in lines if len(l) < 30 and cfg.ORDER_STATUS_RE.search(l)), "")
            elif f == "amount":
                row[f] = money[0] if money else 0.0
            elif f == "refund_amount":
                row[f] = money[-1] if money else 0.0
            elif f == "when":
                d = DATE_RE.search(t)
                row[f] = d.group(0) if d else ""
            elif f == "reason":
                row[f] = next((l.split(":", 1)[-1].strip() for l in lines
                               if re.search(r"reason|سبب|compensation|تعويض", l, re.I)), "")
            else:
                row[f] = ""
        out.append(row)
    return out

def wait_rows(pg, fields, timeout_ms=40000):
    """Keep reading until rows with an order number appear (the list loads after the page)."""
    try:
        pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    end = time.time() + timeout_ms / 1000
    tables = []
    while True:
        tables = read_tables(pg, 0)
        rows = rows_from_tables(tables, fields) or rows_from_cards(pg, fields)
        if rows:
            pg.wait_for_timeout(1500)            # let the rest of the list finish drawing
            tables = read_tables(pg, 0)
            return rows_from_tables(tables, fields) or rows_from_cards(pg, fields) or rows, tables
        if time.time() > end:
            return [], tables
        pg.wait_for_timeout(1500)
