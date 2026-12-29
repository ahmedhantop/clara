"""Keeta page-text helpers."""
import re
from collectors.common.browser import texts


def clean_lines(t):
    i = t.find("Academy")
    if i >= 0:
        j = t.find("Notifications", i)
        if j >= 0:
            t = t[j + len("Notifications"):]
    for end in ("Privacy Policy", "Was this course helpful"):
        k = t.find(end)
        if k >= 0:
            t = t[:k]
    return [l.strip() for l in t.splitlines()
            if l.strip() and not re.match(r"^\d+(/\d+)? stores?$", l.strip())]


def merged_lines(pg):
    lines, seen = [], set()
    for t in texts(pg):
        for l in clean_lines(t):
            if l not in seen:
                seen.add(l); lines.append(l)
    return lines


def best_lines(pg):
    """Lines of the single frame with the most content (keeps repeated values like 0.00)."""
    best = []
    for t in texts(pg):
        ls = clean_lines(t)
        if len(ls) > len(best):
            best = ls
    return best


NUM = re.compile(r"^(SAR\s*)?[-+]?[\d.,]+\s*%?$")
PCT = re.compile(r"^[-+]?\d+(\.\d+)?%$")


def metrics(lines):
    out = []
    for i in range(len(lines) - 1):
        a, b = lines[i], lines[i + 1]
        if NUM.match(a) or not NUM.match(b) or len(a) > 60 or not re.search(r"[A-Za-z]", a):
            continue
        chg = lines[i + 2] if i + 2 < len(lines) and PCT.match(lines[i + 2]) and not PCT.match(b) else ""
        out.append({"label": a, "value": b, "change": chg})
    return out


def click_anywhere(pg, text, timeout=2500):
    for f in pg.frames:
        try:
            f.get_by_text(text, exact=True).first.click(timeout=timeout)
            return True
        except Exception:
            continue
    return False
