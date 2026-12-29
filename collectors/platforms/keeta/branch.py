"""Keeta branch discovery and switching helpers."""
import re
from collectors.common.browser import save_debug, texts
from collectors.platforms.keeta.text import merged_lines

ID_ROW_RE = re.compile(r"^ID\s*[:#]?\s*\d+$", re.I)
SKIP_OPTION = re.compile(
    r"^(ID\s*[:#]?\s*\d+|\d+\s*/\s*\d+.*|select all|confirm.*|search.*|open|closed|busy|group view|"
    r"all stores?|home|menu|notifications|yes|no|feedback|items|modifiers|store|"
    r"تأكيد|تطبيق|موافق|بحث.*|الكل|جميع المتاجر)$",
    re.I,
)
SIDEBAR_WORDS = {
    "monitor my performance", "performance", "top programme", "orders", "financials", "reviews",
    "reports", "manage my store", "store status", "opening hours", "settings", "grow my business",
    "traffic boost", "promotion centre", "my promotions", "explore my resources", "academy",
    "help centre", "notifications", "preview", "create item", "categories",
    "الأداء", "الطلبات", "الشؤون المالية", "التقييمات", "التقارير", "حالة المتجر", "الإعدادات", "القائمة",
}
SEARCH_RE = re.compile(r"search|store|بحث|متجر|فرع", re.I)
CONFIRM_RE = re.compile(r"^(confirm|ok|apply|تأكيد|تطبيق|موافق)", re.I)

_STATE = {"header": "", "branch_name": "", "branch_id": ""}


def _contexts(page):
    return [page] + [f for f in page.frames if not f.is_detached()]


def _raw_lines(page):
    """All non-empty lines across page and frames without stripping dropdown/panel rows."""
    out, seen = [], set()
    for t in texts(page):
        for l in t.splitlines():
            s = l.strip()
            if s and s not in seen:
                seen.add(s)
                out.append(s)
    return out


def _has_store_rows(page):
    return any(ID_ROW_RE.match(l) for l in _raw_lines(page))


def current_branch(page):
    """Return the store name shown in the page header."""
    for l in merged_lines(page)[:12]:
        if l and not SKIP_OPTION.match(l) and not l.isdigit() and l.lower() not in SIDEBAR_WORDS:
            _STATE["header"] = l
            return l
    return _STATE["header"] or _STATE["branch_name"]


def get_selected_branch():
    """Return the last branch selected or detected by this module."""
    return {
        "header": _STATE["header"],
        "branch": _STATE["branch_name"],
        "storeId": _STATE["branch_id"],
    }


def _candidate_triggers(page, trigger=None):
    ordered = []
    for cand in [
        _STATE["branch_name"],
        _STATE["header"],
        current_branch(page),
        trigger,
    ]:
        if cand and cand not in ordered:
            ordered.append(cand)
    return ordered


def _find_trigger(page, trigger=None):
    for cand in _candidate_triggers(page, trigger):
        for ctx in _contexts(page):
            try:
                loc = ctx.get_by_text(cand, exact=True)
                for i in range(min(loc.count(), 5)):
                    item = loc.nth(i)
                    if item.is_visible(timeout=600):
                        return item
            except Exception:
                continue
    return None


def _wait_for_rows(page, rounds=8, delay_ms=450):
    for _ in range(rounds):
        page.wait_for_timeout(delay_ms)
        if _has_store_rows(page):
            return True
    return False


def open_selector(page, trigger=None):
    """Open the branch selector panel; return True when store ID rows are visible."""
    if _has_store_rows(page):
        return True

    loc = _find_trigger(page, trigger)
    if loc is None:
        print(f"  branch: trigger '{trigger or current_branch(page)}' not visible")
        return False

    try:
        loc.click(timeout=3000)
        if _wait_for_rows(page, rounds=8, delay_ms=450):
            return True
    except Exception:
        pass

    # Re-check before fallback clicks in case the first click just finished opening.
    if _has_store_rows(page):
        return True

    attempts = [
        lambda: loc.locator(
            "xpath=ancestor::*[self::button or @role='button' or @role='combobox' "
            "or contains(@class,'select') or contains(@class,'dropdown') or contains(@class,'store')][1]"
        ).first.click(timeout=2500),
        lambda: loc.locator("xpath=..").first.click(timeout=2500),
    ]
    try:
        box = loc.bounding_box(timeout=1500)
        if box:
            attempts.append(lambda b=box: page.mouse.click(b["x"] + b["width"] + 16, b["y"] + b["height"] / 2))
    except Exception:
        pass

    for fn in attempts:
        if _has_store_rows(page):
            return True
        try:
            fn()
        except Exception:
            continue
        if _wait_for_rows(page, rounds=4, delay_ms=400):
            return True

    print("  branch: selector panel did not open")
    return False


def close_selector(page):
    if not _has_store_rows(page):
        return
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(350)
    except Exception:
        pass


def parse_branch_rows(lines):
    """Extract unique (branch_name, store_id) pairs from lines containing 'ID: <digits>'."""
    out = []
    for i, l in enumerate(lines):
        if ID_ROW_RE.match(l) and i > 0:
            name = lines[i - 1]
            sid = re.sub(r"\D", "", l)
            if (
                name
                and sid
                and len(name) < 120
                and not ID_ROW_RE.match(name)
                and not SKIP_OPTION.match(name)
                and (name, sid) not in out
            ):
                out.append((name, sid))
    return out


def _scroll_selector_list(page):
    moved = False
    for ctx in _contexts(page):
        try:
            did = ctx.evaluate(
                """() => {
                    const idNodes = [...document.querySelectorAll('*')].filter(el => {
                        if (!el.offsetParent) return false;
                        const t = (el.innerText || '').trim();
                        return /^ID\\s*[:#]?\\s*\\d+$/i.test(t);
                    });
                    for (const seed of idNodes) {
                        let cur = seed.parentElement;
                        for (let i = 0; i < 8 && cur && cur !== document.body; i++, cur = cur.parentElement) {
                            const st = getComputedStyle(cur);
                            if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && cur.scrollHeight > cur.clientHeight + 20) {
                                const before = cur.scrollTop;
                                cur.scrollTop = Math.min(cur.scrollHeight, cur.scrollTop + Math.max(240, cur.clientHeight * 0.75));
                                if (cur.scrollTop !== before) return true;
                            }
                        }
                    }
                    return false;
                }"""
            )
            if did:
                moved = True
                break
        except Exception:
            continue

    if not moved:
        try:
            page.mouse.wheel(0, 350)
        except Exception:
            pass


def list_branches(page, trigger=None, max_scrolls=40):
    """Open the selector, scroll through all rows, and return [(branch_name, store_id), ...]."""
    if not open_selector(page, trigger):
        return []

    save_debug("branches_selector", page)
    branches, seen, stale = [], set(), 0

    for _ in range(max_scrolls):
        found = []
        for pair in parse_branch_rows(_raw_lines(page)):
            if pair not in seen:
                seen.add(pair)
                branches.append(pair)
                found.append(pair)

        stale = 0 if found else stale + 1
        if stale >= 3:
            break

        _scroll_selector_list(page)
        page.wait_for_timeout(550)

    close_selector(page)
    return branches


def _click_branch_row(page, name, sid):
    sid_re = re.compile(r"ID\s*[:#]?\s*" + re.escape(str(sid)) + r"\b", re.I)
    for ctx in _contexts(page):
        try:
            row = ctx.get_by_text(sid_re).first
            if row.count() > 0:
                row.scroll_into_view_if_needed(timeout=2000)
                container = row.locator(
                    "xpath=ancestor::*[self::li or @role='option' or @role='row' "
                    "or contains(@class,'item') or contains(@class,'option') or contains(@class,'store')][1]"
                )
                target = container.first if container.count() > 0 else row
                target.click(timeout=3000)
                return True
        except Exception:
            continue

    for ctx in _contexts(page):
        try:
            loc = ctx.get_by_text(name, exact=True).last
            if loc.count() > 0:
                loc.scroll_into_view_if_needed(timeout=2000)
                loc.click(timeout=3000)
                return True
        except Exception:
            continue
    return False


def select_branch(page, name, sid, trigger=None, wait_ms=4500):
    """Switch active branch by store ID (with name fallback) and wait for branch data to load."""
    if not open_selector(page, trigger):
        print(f"  branch: could not open selector to switch to '{name}'")
        return False

    typed = False
    for ctx in _contexts(page):
        try:
            box = ctx.get_by_placeholder(SEARCH_RE).first
            if box.count() > 0 and box.is_visible(timeout=1200):
                box.fill("", timeout=1500)
                box.fill(str(sid), timeout=3000)
                typed = True
                break
        except Exception:
            continue

    page.wait_for_timeout(1200 if typed else 300)

    if not _click_branch_row(page, name, sid):
        print(f"  branch: could not find row for '{name}' (ID {sid})")
        close_selector(page)
        return False

    page.wait_for_timeout(600)

    for ctx in _contexts(page):
        try:
            btn = ctx.get_by_role("button", name=CONFIRM_RE).first
            if btn.count() > 0 and btn.is_visible(timeout=1200):
                btn.click(timeout=2500)
                break
            txt_btn = ctx.get_by_text(CONFIRM_RE).first
            if txt_btn.count() > 0 and txt_btn.is_visible(timeout=1000):
                txt_btn.click(timeout=2500)
                break
        except Exception:
            continue

    page.wait_for_timeout(wait_ms)
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass

    _STATE["branch_name"] = name
    _STATE["branch_id"] = str(sid)
    current_branch(page)
    return True


def collect_by_branch(page, read_fn, post_fn):
    """Iterate through all branches, switch to each, read its data, and post it."""
    initial_trigger = current_branch(page)
    branches = list_branches(page, trigger=initial_trigger)
    print(f"  branches found: {len(branches)}")
    if not branches:
        return

    for idx, (name, sid) in enumerate(branches):
        active_trigger = _STATE["branch_name"] or _STATE["header"] or initial_trigger
        if idx > 0 or (active_trigger and active_trigger.lower() not in name.lower()):
            if not select_branch(page, name, sid, trigger=active_trigger):
                continue

        data = read_fn(page, name, sid)
        post_fn(name, sid, data)