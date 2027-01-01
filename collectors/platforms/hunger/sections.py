import re, time
from collectors.common import store as _store
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import goto, dismiss_popups, texts, save_debug, same_site, site_of
from collectors.platforms.hunger.nav import click_menu, is_home
from collectors.platforms.hunger.branches import _save_branches_safe, branch_sid
from collectors.platforms.hunger.menu import MENU_NAME_RE, read_menus
from collectors.common.store import post
from collectors.platforms.hunger.config import BASE
from collectors.platforms.hunger.config import HOME_RE
from collectors.platforms.hunger.home import NUM_LINE
from collectors.platforms.hunger.config import ORDERS_RE
from collectors.platforms.hunger.config import PORTAL_ID
from collectors.platforms.hunger.config import REFUNDS_RE
from collectors.platforms.hunger.config import STORE
from collectors.platforms.hunger.config import external_names
from collectors.platforms.hunger.config import left_portal
from collectors.platforms.hunger.config import nav_links
from collectors.platforms.hunger.config import nav_names

ORDER_STATUS_RE = re.compile(r"complet|deliver|cancel|accept|prepar|picked|on the way|ready|"
                             r"مكتمل|تم التوصيل|ملغي|قيد", re.I)

SECTION_EVERY = 900

MENU_EVERY = 3600           # menus change rarely, and every store takes several requests

_last_menu = 0

SKIP_SECTIONS = re.compile(r"help|setting|logout|log out|sign out|financing|wholesale|old system|"
                           r"الإعدادات|المساعدة|تسجيل الخروج|بالجملة|النظام القديم", re.I)

REPORT_PAGES = re.compile(r"^(performance|sales|operations|customers|reviews|reports|promotions|finance|advertising|الأداء|المبيعات|العمليات|العملاء|التقييمات|التقارير|العروض|المالية|الإعلانات)$", re.I)


def _saved_branches():
    """[(name, storeId)] of this portal."""
    try:
        docs = [(d.id, (d.to_dict() or {}).get("name", "")) for d in _store.portal_ref().collection("branches").stream()]
        return [(name, sid) for sid, name in docs if name and sid != "unassigned"]
    except Exception as e:
        print("  _saved_branches error:", str(e)[:100])
        return None


STORE_NO_RE = re.compile(r"\s*[(（](\d{4,})[)）]\s*$")      # "Beefo Al Nasim (93511)"


def branch_of_store(branches, vid, name):
    """The saved branch of a portal store: by its number, else by the full name. Never by a part of the name,
    because different brands have a branch in the same district."""
    for bname, sid in branches:
        m = STORE_NO_RE.search(bname)
        if m and m.group(1) == vid:
            return bname, sid
    for bname, sid in branches:
        if _store.norm_name(STORE_NO_RE.sub("", bname)) == _store.norm_name(name):
            return bname, sid
    return None


def collect_menus(page):
    """The menu of every store -> the products of its own branch."""
    branches = _saved_branches()
    if branches is None:
        return
    numbers = [m.group(1) for m in (STORE_NO_RE.search(b) for b, _ in branches) if m]
    done = set()
    for vid, name, items in read_menus(page, numbers):
        found = branch_of_store(branches, vid, name)
        if not found:                                     # a store the branch list does not have yet
            found = (name, branch_sid(name))
            _save_branches_safe([found])
            branches.append(found)
            print(f"  hunger menu: new branch '{name}'")
        bname, sid = found
        post("/api/products", {"store": STORE, "storeId": sid, "branch": bname, "items": items})
        done.add(sid)
    left = [b for b, sid in branches if sid not in done]
    print(f"[{time.strftime('%H:%M:%S')}] hunger menus saved for {len(done)} branch(es)"
          + (f"; none for: {', '.join(left)}" if left else ""))


def wanted_section(name):
    n = (name or "").strip("\u200f ")
    if not n or re.fullmatch(r"#?\s*\d{4,}", n) or SKIP_SECTIONS.search(n):
        return False
    return bool(REPORT_PAGES.search(n) or MENU_NAME_RE.search(n))


def page_lines(pg):
    lines, seen = [], set()
    for t in texts(pg):
        for l in t.splitlines():
            l = l.strip()
            if l and l not in seen:
                seen.add(l); lines.append(l)
    return lines


def section_metrics(lines):
    out = []
    for i in range(len(lines) - 1):
        a, b = lines[i], lines[i + 1]
        if NUM_LINE.match(a) or not NUM_LINE.match(b) or len(a) > 60:
            continue
        chg = lines[i + 2] if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", lines[i + 2]) else ""
        out.append({"label": a, "value": b, "change": chg})
    return out


def prune_sections():
    """Delete saved portal pages that are not report pages."""
    try:
        col = _store.portal_ref().collection("sections")
        gone = 0
        for d in col.where("portalId", "==", PORTAL_ID).stream():
            name = (d.to_dict() or {}).get("name", "")
            if not wanted_section(name) or name.strip("\u200f ") in external_names:
                d.reference.delete()
                gone += 1
        if gone:
            print(f"  removed {gone} saved page(s) that are not reports")
    except Exception as e:
        print("prune_sections failed:", str(e)[:100])


def collect_sections(page):
    global _last_menu
    nav = set(nav_names)
    for name in nav_names:
        if not wanted_section(name) or name in external_names or name in left_portal:
            continue
        if MENU_NAME_RE.search(name):                     # read by collect_menus()
            continue
        if not REPORT_PAGES.search(name) and (ORDERS_RE.search(name) or REFUNDS_RE.search(name) or HOME_RE.search(name)):
            continue
        try:
            link = nav_links.get(name)
            if link and not is_home(link):
                goto(page, link)
            else:
                goto(page, BASE)
                page.wait_for_timeout(3500)
                dismiss_popups(page)
                if not click_menu(page, name):
                    print(f"  section '{name}': could not open")
                    continue
                page.wait_for_timeout(1500)
                if not same_site(page.url):           # the click led to another website: leave at once
                    print(f"  section '{name}': opens another website ({site_of(page.url)}) - skipped")
                    left_portal.add(name)
                    goto(page, BASE)
                    continue
                dismiss_popups(page)
            page.wait_for_timeout(4000)
            page.wait_for_timeout(3000)
            lines = [l for l in page_lines(page) if l.strip("\u200f ") not in nav]   # drop the sidebar
            m = section_metrics(lines)
            slug = re.sub(r"\W+", "_", name.lower()).strip("_")
            save_debug("section_" + slug, page)
            post(f"/api/{STORE}/sections", {"name": name, "url": page.url,
                 "updated": time.strftime("%H:%M:%S"), "metrics": m[:40], "lines": lines[:400]})
            print(f"  section '{name}': {len(lines)} lines, {len(m)} figures")
        except Exception as e:
            print(f"  section '{name}' error:", str(e).splitlines()[0])

    if time.time() - _last_menu > MENU_EVERY:
        try:
            collect_menus(page)
        except Exception as e:
            print("  hunger menus error:", str(e).splitlines()[0])
        _last_menu = time.time()
