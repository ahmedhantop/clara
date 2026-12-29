from collectors.common.settings import PORTAL_ID
"""ninja: sections."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.common.store import db, post
from collectors.platforms.ninja.config import BASE, HOME_RE, MENU_FROM_ORDERS, MENU_NAME_RE, NUM_LINE, ORDERS_RE, REFUNDS_RE, REPORT_PAGES, SKIP_SECTIONS, STORE, external_names, left_portal, nav_links, nav_names
from collectors.platforms.ninja.core import dismiss_popups, goto, is_home, page_lines, same_site, save_debug, site_of
from collectors.platforms.ninja.menu import click_menu, read_menu
from collectors.platforms.ninja.orders import post_menu_from_dishes


def _saved_branch_names():
    try:
        col = db.collection("portals").document(PORTAL_ID).collection("branches")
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
        col = db.collection(f"{STORE}_sections")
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
        if MENU_FROM_ORDERS and MENU_NAME_RE.search(name):
            continue                                  # Ninja: no real menu page, dishes come from orders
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
    elif MENU_FROM_ORDERS:
        post_menu_from_dishes()