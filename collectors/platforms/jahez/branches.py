"""Jahez branches -> portals/{portalId}/branches (read from the Branch filter of Order History)."""
import re, time, hashlib
from collectors.common import settings
from collectors.common.browser import goto, save_debug
from collectors.common.store import save_branches, norm_name

ORDERS_URL = "https://restaurant-portal.jahez.net/orders-remote/history"
PLACEHOLDER = re.compile(r"^(branch|branches|الفرع|الفروع|all.*|الكل)$", re.I)


def branch_sid(name):
    # same formula as store._auto_branch, so ids stay stable
    return "b" + hashlib.md5(f"{settings.PORTAL_ID}|{norm_name(name)}".encode("utf-8")).hexdigest()[:10]


def _branch_options(page):
    """The option texts of the Branch select (looks in every frame; Playwright pierces open shadow DOM)."""
    for fr in page.frames:
        try:
            sels = fr.locator("select")
            for i in range(sels.count()):
                sel = sels.nth(i)
                opts = sel.locator("option").evaluate_all("els => els.map(e => (e.textContent || '').trim())")
                attrs = sel.evaluate("e => ((e.name || '') + ' ' + (e.id || '') + ' ' + (e.getAttribute('aria-label') || ''))")
                if opts and (re.match(r"^(branch|الفرع)$", opts[0], re.I) or re.search(r"branch", attrs, re.I)):
                    return opts
        except Exception:
            continue
    return []


def collect_branches(page):
    goto(page, ORDERS_URL)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    opts = []
    for attempt in range(3):
        for _ in range(10):                                  # the filter draws a few seconds after the page
            opts = _branch_options(page)
            if opts:
                break
            page.wait_for_timeout(1500)
        if opts:
            break
        if attempt < 2:                                      # "please refresh": do what the page asks
            page.reload(wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)
    names = []
    for o in opts:
        o = re.sub(r"\s+", " ", o).strip()
        if o and not PLACEHOLDER.match(o) and o not in names:
            names.append(o)
    if not names:
        save_debug("jahez_branches_fail", page)
        print("  jahez branches: Branch filter not found (see jahez_branches_fail.png in the snapshots folder)")
        return []
    save_branches([(n, branch_sid(n)) for n in names])
    print(f"[{time.strftime('%H:%M:%S')}] jahez branches saved: {len(names)}: {', '.join(names)[:150]}")
    return names
