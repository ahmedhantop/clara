"""Parsing helpers shared by every portal."""
import re

AR_DIGITS_F = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
FEE_NUM = re.compile(r"[-+]?\s*(?:SAR|SR|ر\.?\s?س|﷼)?\s*([\d٠-٩][\d٠-٩.,٫٬]*)")


def to_float(s):
    m = re.search(r"[-+]?\d[\d,]*(\.\d+)?", (s or "").translate(AR_DIGITS_F))
    return float(m.group(0).replace(",", "")) if m else 0.0


def fees_from_lines(lines, fees):
    """{"fee name": amount} for the labels in `fees` ({name: regex}) found in an order's text."""
    out = {}
    lines = [l.strip() for l in lines if l and l.strip()]
    for name, rx in fees.items():
        r = re.compile(rx, re.I)
        for i, l in enumerate(lines):
            m = r.search(l)
            if not m:
                continue
            rest = l[m.end():]
            v = FEE_NUM.search(rest) or (FEE_NUM.fullmatch(lines[i + 1]) if i + 1 < len(lines) else None) \
                or (FEE_NUM.search(lines[i + 1]) if i + 1 < len(lines) and len(lines[i + 1]) < 25 else None)
            if v:
                out[name] = abs(to_float(v.group(0)))
                break
    return out
