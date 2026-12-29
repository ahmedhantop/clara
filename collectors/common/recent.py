"""Keep only the records of the last N calendar days (today counts as day 1)."""
import os, re
from datetime import datetime, timedelta, timezone

DAYS = int(os.environ.get("RECENT_DAYS", "2"))
LOCAL = timezone(timedelta(hours=3))                      # Saudi time
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_AR = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def parse_when(text):
    """A datetime in Saudi time, or None when the text can't be read."""
    s = str(text or "").translate(_AR)
    t = re.search(r"(\d{1,2}):(\d{2})", s)
    if not t:
        return None
    hh, mi = int(t.group(1)), int(t.group(2))
    ap = re.search(r"\b([AaPp])\.?[Mm]\b", s)
    if ap:
        pm = ap.group(1).lower() == "p"
        hh = hh % 12 + (12 if pm else 0)
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    elif (m := re.search(r"(\d{1,2})[-/ .]([A-Za-z]{3})[a-z]*\.?,?[-/ .]+(\d{4})", s)):
        d, mo, y = int(m[1]), MONTHS.get(m[2].lower()), int(m[3])
    elif (m := re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", s)):
        mo, d, y = MONTHS.get(m[1].lower()), int(m[2]), int(m[3])
    elif (m := re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)):
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
    else:
        return None                                       # time only: can't tell which day
    if not mo:
        return None
    try:
        dt = datetime(y, mo, d, hh, mi)
    except ValueError:
        return None
    g = re.search(r"GMT\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?", s)
    if g:                                                 # convert from the stated zone to Saudi time
        off = (1 if g[1] == "+" else -1) * timedelta(hours=int(g[2]), minutes=int(g[3] or 0))
        dt = (dt - off).replace(tzinfo=timezone.utc).astimezone(LOCAL).replace(tzinfo=None)
    return dt


def cutoff(days=None):
    today = datetime.now(LOCAL).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    return today - timedelta(days=(days or DAYS) - 1)


def recent(rows, days=None, key="when"):
    """Rows from the last `days` days. Rows whose time can't be read are kept (never lose data)."""
    c = cutoff(days)
    out, dropped = [], 0
    for r in rows:
        dt = parse_when(r.get(key))
        if dt is None or dt >= c:
            out.append(r)
        else:
            dropped += 1
    if dropped:
        print(f"  recent: kept {len(out)}, skipped {dropped} older than {c:%Y-%m-%d}")
    return out
