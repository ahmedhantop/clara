"""Keeta menu: every category (this feeds Item Sales)."""
import re
from collectors.common.browser import goto, save_debug
from collectors.common.store import post
from collectors.platforms.keeta import branch as keeta_branch
from collectors.platforms.keeta import config
from collectors.platforms.keeta.text import NUM, clean_lines, merged_lines

_ID_RE = re.compile(r"\bID\s*[:#]?\s*(\d+)\b", re.I)


def parse_categories(lines):
    if "Categories" not in lines:
        return []
    out = []
    for l in lines[lines.index("Categories") + 1:]:
        if l.startswith("Make "):
            break
        if not NUM.match(l) and l not in out:
            out.append(l)
    return out


def parse_items(lines):
    start = 0
    for i, l in enumerate(lines):
        if l.endswith("Action"):
            start = i + 1
            break
    end = len(lines)
    for i in range(start, len(lines)):
        if lines[i] in ("Filter", "Reset", "Close") or lines[i].startswith("Copy menu"):
            end = i
            break
    items, cur, skip = [], None, False
    for l in lines[start:end]:
        low = l.lower()
        m = re.match(r"^(\d+)%\s*off$", low)
        if m:
            if cur: cur["discount"] = int(m.group(1))
            continue
        if low == "in progress":
            skip = True
            continue
        if NUM.match(l):
            if skip:
                skip = False
                continue
            v = float(re.sub(r"[^\d.]", "", l) or 0)
            if cur is not None:
                if cur["price"] is None: cur["price"] = v
                elif cur["original"] is None: cur["original"] = v
            continue
        badge = re.sub(r"[\s-]+", "", low)
        if badge in ("recommended", "bestseller", "new", "popular", "hot", "الأكثرمبيعا", "الأكثرمبيعًا", "موصىبه", "جديد"):
            if cur:                          # a label under the dish name, not a dish
                cur["tag"] = (cur["tag"] + ", " if cur["tag"] else "") + l.strip()
            continue
        if low in ("sar", "edit"):
            continue
        cur = {"name": l, "price": None, "original": None, "discount": None, "tag": ""}
        items.append(cur)
    return [i for i in items if i["price"] is not None]


def _detect_branch_and_id(page, fallback_lines):
    """Resolve (branch_name, branch_id) from state, open selector, or header."""
    sel = keeta_branch.get_selected_branch() or {}
    name = (sel.get("branch") or sel.get("header") or "").strip()
    sid = str(sel.get("storeId") or "").strip()

    if not sid:
        try:
            rows = keeta_branch.parse_branch_rows(keeta_branch._raw_lines(page))
            header = (keeta_branch.current_branch(page) or "").strip()
            for r_name, r_sid in rows:
                if header and (header.lower() in r_name.lower() or r_name.lower() in header.lower()):
                    name, sid = r_name, str(r_sid)
                    break
            if not sid and rows:
                name, sid = rows[0][0], str(rows[0][1])
        except Exception:
            pass

    if not name:
        name = (keeta_branch.current_branch(page) or "").strip()
    if not name and fallback_lines:
        name = fallback_lines[0].strip()

    # Sometimes the header itself includes "ID: 12345"
    if not sid and name:
        m = _ID_RE.search(name)
        if m:
            sid = m.group(1)

    return name, sid


def collect_menu(page):
    goto(page, config.MENU_URL)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(2000)

    if "tab=optiongroup" in (page.url or "").lower():
        print("  menu: on optionGroup tab (modifiers), skipping dish post")
        save_debug("menu_option_group", page)
        return

    pg, popup = page, False
    f = None
    for fr in pg.frames:
        try:
            if "Make available" in fr.inner_text("body", timeout=3000):
                f = fr
                break
        except Exception:
            pass
    if f is None:
        save_debug("menu_fail", pg)
        print("  menu: item list not found (see menu_fail.png/.txt in the snapshots folder)")
        return

    ml = merged_lines(pg)
    branch_name, branch_id = _detect_branch_and_id(pg, [x for x in ml if isinstance(x, str)])
    if not branch_id:
        print(f"  menu: WARNING no branchId for '{branch_name or 'unknown'}' (skipping unassigned write)")
        save_debug("menu_no_branch_id", pg)
        return

    cats = parse_categories(clean_lines(f.inner_text("body")))
    items = []
    for c in cats:
        try:
            f.get_by_text(c, exact=True).first.click(timeout=4000)
            pg.wait_for_timeout(1500)
        except Exception as e:
            print(f"  menu category '{c}': {str(e).splitlines()[0]}")
            continue
        got = parse_items(clean_lines(f.inner_text("body")))
        try:
            vals = f.locator('[role="switch"]').evaluate_all("els => els.map(e => e.getAttribute('aria-checked'))")
            if len(vals) == len(got) and all(v in ("true", "false") for v in vals):
                for it, v in zip(got, vals):
                    it["available"] = (v == "true")
        except Exception:
            pass
        for it in got:
            it["category"] = c
            it["branch"] = branch_name
            it["branchId"] = branch_id
            it["storeId"] = branch_id
        items += got
        print(f"  menu '{c}': {len(got)} items")

    save_debug("menu_last", pg)
    post("/api/menu", {
    "store": "keeta",
    "target": "branch_doc",
    "branch": branch_name,
    "branchId": branch_id,
    "storeId": branch_id,
    "items": items,
    })
    if popup:
        pg.close()