"""Keeta refunds."""
import re
import time
from collectors.common.browser import goto, texts, save_debug
from collectors.common.store import post, branch_for
from collectors.base import state
from collectors.platforms.keeta.nav import open_section

REFUND_STATUS_RE = re.compile(
    r"refund|approved|rejected|declined|pending|processing|appeal|completed|under review|partial refund|cancelled",
    re.I,
)
BRANCH_ID_RE = re.compile(r"^(.*?)\s*\bID:\s*(\d+)\s*$")
ORDER_NUM_RE = re.compile(r"^#\s*(\d{3,16})\s*$")
DIGITS_ONLY_RE = re.compile(r"^(\d{3,16})$")
SAR_RE = re.compile(r"SAR\s*([\d.,]+)", re.I)
WHEN_RE = re.compile(
    r"\b\d{1,2}\s+[A-Za-z]{3}\s+at\s+\d{1,2}:\d{2}\b|\b\d{1,2}:\d{2}\s*\(GMT[^)]*\)|\d{4}[-/]\d{2}[-/]\d{2}",
    re.I,
)
REASON_RE = re.compile(r"^(?:refund reason|reason for rejection)\b\s*:?\s*(.*)$", re.I)


def _to_float(val):
    try:
        return float(str(val).replace(",", "").strip())
    except Exception:
        return 0.0


def parse_refunds(text):
    """Parse refund cards from the Keeta Refund orders page."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    rows, seen = [], set()
    current_branch, current_branch_id = "", ""

    idx = 0
    while idx < len(lines):
        line = lines[idx]

        m_br = BRANCH_ID_RE.match(line)
        if m_br:
            current_branch = m_br.group(1).strip()
            current_branch_id = m_br.group(2).strip()
            idx += 1
            continue

        oid = ""
        body_start = idx + 1
        m_ord = ORDER_NUM_RE.match(line)
        if m_ord:
            oid = m_ord.group(1).strip()
            body_start = idx + 1
        elif line == "#" and idx + 1 < len(lines):
            m_next = DIGITS_ONLY_RE.match(lines[idx + 1])
            if m_next:
                oid = m_next.group(1).strip()
                body_start = idx + 2

        if not oid:
            idx += 1
            continue

        if oid in seen:
            idx = body_start
            continue
        seen.add(oid)

        window = lines[body_start: min(len(lines), body_start + 35)]
        chunk = "\n".join(window)

        when_m = WHEN_RE.search(chunk)
        when = when_m.group(0).strip() if when_m else ""

        status = ""
        for l in window[:8]:
            if REFUND_STATUS_RE.search(l) and len(l) < 60:
                status = l
                break

        reason = ""
        for k, l in enumerate(window):
            m_reason = REASON_RE.match(l)
            if m_reason:
                after_label = m_reason.group(1).strip()
                reason = after_label or (window[k + 1] if k + 1 < len(window) else "")
                break

        refund_amt = 0.0
        for k, l in enumerate(window):
            if l.lower() == "refund amount":
                for nxt in window[k + 1: min(len(window), k + 5)]:
                    ms = SAR_RE.search(nxt)
                    if ms:
                        refund_amt = _to_float(ms.group(1))
                        break
                break

        sar_vals = [_to_float(x) for x in SAR_RE.findall(chunk)]
        order_amt = sar_vals[0] if sar_vals else 0.0
        if not refund_amt and len(sar_vals) > 1:
            refund_amt = sar_vals[-1]

        resolved_id = current_branch_id or branch_for(current_branch)
        rows.append({
            "id": oid,
            "store": "keeta",
            "branch": current_branch,
            "branchId": resolved_id,
            "status": status,
            "reason": reason,
            "when": when,
            "order_amount": order_amt,
            "refund_amount": refund_amt,
            "amounts": sar_vals,
            "raw": window[:12],
        })

        idx = body_start

    return rows


def wait_for_refunds(pg, timeout_ms=20000):
    """Wait until refund rows or order numbers appear across frames."""
    end = time.time() + timeout_ms / 1000
    last_joined = ""
    while time.time() < end:
        joined = "\n".join(texts(pg))
        if joined.strip():
            last_joined = joined
        if re.search(r"(?m)^#\s*\d{3,16}\s*$", joined) or re.search(r"(?m)^#\n\d{3,16}\s*$", joined) or "Refund reason" in joined:
            return joined
        pg.wait_for_timeout(1000)
    return last_joined


def _branch_name_for_id(bid):
    if not bid or bid == "unassigned":
        return ""
    for b in getattr(state, "branches", []) or []:
        if str(b.get("storeId") or b.get("id") or "") == str(bid):
            return b.get("name") or ""
    return ""


def collect_refunds(page, platform="keeta", order_branch=None):
    """order_branch: dict {order_id: branchId} from the orders collected this run."""
    pg, popup = None, False
    state.refunds_cache.clear()
    new = 0
    posted = 0
    try:
        if state.refund_url[0]:
            goto(page, state.refund_url[0])
            pg = page
        else:
            pg, popup = open_section(page, "Refund orders")
            if pg is None:
                print("  refunds: 'Refund orders' not found in sidebar")
                return 0, 0
            state.refund_url[0] = pg.url

        text = wait_for_refunds(pg)
        rows = parse_refunds(text)
        if not rows:
            save_debug("refunds_empty", pg, text)
            state.refund_url[0] = None
            print(f"  refunds: 0 rows parsed on {pg.url} (saved refunds_empty debug snapshot)")
            return 0, 0

        new = 0
        posted = 0
        for r in rows:
            r["store"] = platform
            mapped_bid = (order_branch or {}).get(r["id"])
            if mapped_bid and mapped_bid != "unassigned":
                r["branchId"] = mapped_bid
                if not r.get("branch"):
                    r["branch"] = _branch_name_for_id(mapped_bid)
            elif not r.get("branchId"):
                r["branchId"] = branch_for(r.get("branch", ""))

            old = state.refunds_cache.get(r["id"])
            if old is None:
                new += 1
            if old != r:
                post("/api/refunds", r)
                state.refunds_cache[r["id"]] = dict(r)
                posted += 1
        print(f"  refunds: parsed {len(rows)}, new {new}, posted {posted}")
        return len(rows), new
    finally:
        if popup and pg:
            pg.close()