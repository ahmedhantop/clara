import re, time
from collectors.common import store as _store
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import goto, dismiss_popups, texts, save_debug, same_site, site_of
from collectors.platforms.hunger.nav import click_menu, is_home
from collectors.platforms.hunger.menu import MENU_NAME_RE, read_menu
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

SKIP_SECTIONS = re.compile(r"help|setting|logout|log out|sign out|financing|wholesale|old system|"
                           r"الإعدادات|المساعدة|تسجيل الخروج|بالجملة|النظام القديم", re.I)

REPORT_PAGES = re.compile(r"^(performance|sales|operations|customers|reviews|reports|promotions|finance|advertising|الأداء|المبيعات|العمليات|العملاء|التقييمات|التقارير|العروض|المالية|الإعلانات)$", re.I)


def _saved_branch_names():
    try:
        col = _store.db.collection("portals").document(PORTAL_ID).collection("branches")
        return [
            (d.to_dict() or {}).get("name", "")
            for d in col.stream()
            if d.id != "unassigned" and (d.to_dict() or {}).get("name")
        ]
    except Exception as e:
        print("  _saved_branch_names error:", str(e)[:100])
        return []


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
    menu_items = []
    nav = set(nav_names)
    for name in nav_names:
        if not wanted_section(name) or name in external_names or name in left_portal:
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
            if MENU_NAME_RE.search(name):
                got = [i for i in read_menu(page) if (i.get("price") or 0) > 0]
                have = {(i["name"], i["category"]) for i in menu_items}
                menu_items += [i for i in got if (i["name"], i["category"]) not in have]
                print(f"  menu '{name}': {len(got)} items")
                if not got:
                    save_debug("menu_empty_" + re.sub(r"\W+", "_", name.lower()).strip("_"), page)
            else:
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

    if menu_items:
        branches = _saved_branch_names()
        if branches:
            for bname in branches:
                tagged = [{**it, "branch": bname} for it in menu_items]
                post("/api/menu", {"store": STORE, "items": tagged})
            print(f"  menu posted to {len(branches)} branch(es): {', '.join(branches)}")
        else:
            post("/api/menu", {"store": STORE, "items": menu_items})