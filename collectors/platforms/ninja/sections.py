from collectors.common.settings import PORTAL_ID
"""ninja: sections."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.common.store import db, norm_name, portal_ref, post
from collectors.platforms.ninja.config import BASE, HOME_RE, MENU_EVERY, MENU_FROM_ORDERS, MENU_NAME_RE, MENU_READ_FILE, NUM_LINE, ORDERS_RE, REFUNDS_RE, REPORT_PAGES, SKIP_SECTIONS, STORE, external_names, left_portal, nav_links, nav_names
from collectors.platforms.ninja.core import dismiss_popups, goto, is_home, page_lines, same_site, save_debug, site_of
from collectors.platforms.ninja.menu import click_menu, read_catalog
from collectors.platforms.ninja.orders import post_menu_from_dishes


_last_menu = 0


def collect_menus(page):
    """Products of every restaurant -> its own branches, and the add-ons. True when the menu was saved."""
    catalog = read_catalog(page)
    if not catalog or not catalog["products"]:
        return False
    try:
        saved = {d.id: (d.to_dict() or {}).get("name", "") for d in portal_ref().collection("branches").stream()
                 if d.id != "unassigned"}
    except Exception as e:
        print("  ninja menu: saved branches not read -", str(e)[:100])
        return False
    by_name = {norm_name(name): sid for sid, name in saved.items() if name}
    done = set()
    for b in catalog["branches"]:                 # by number, else by the full name; the restaurant decides the menu
        sid = b["id"] if b["id"] in saved else next((by_name[norm_name(n)] for n in b["names"] if norm_name(n) in by_name), None)
        items = catalog["products"].get(b["restaurant"])
        if sid and items:
            name = saved[sid] or b["names"][0]
            post("/api/products", {"store": STORE, "storeId": sid, "branch": name,
                                   "items": [{**it, "branch": name} for it in items]})
            done.add(sid)
    if catalog["addons"]:
        post(f"/api/{STORE}/addons", {"store": STORE, "items": catalog["addons"]})
    left = [name for sid, name in saved.items() if sid not in done]
    print(f"[{time.strftime('%H:%M:%S')}] ninja menus saved for {len(done)} branch(es)"
          + (f"; none for: {', '.join(left)}" if left else ""))
    if done:
        json.dump({"read": time.strftime("%Y-%m-%d %H:%M:%S")}, open(MENU_READ_FILE, "w"))
    return bool(done)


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
    global _last_menu
    nav = set(nav_names)
    for name in nav_names:
        if not wanted_section(name) or name in external_names or name in left_portal:
            continue
        if not REPORT_PAGES.search(name) and (ORDERS_RE.search(name) or REFUNDS_RE.search(name) or HOME_RE.search(name)):
            continue
        if MENU_FROM_ORDERS and MENU_NAME_RE.search(name):
            continue                                  # read by collect_menus() below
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
            if collect_menus(page):
                _last_menu = time.time()
            elif not os.path.exists(MENU_READ_FILE):
                post_menu_from_dishes()
        except Exception as e:
            print("  ninja menu error:", str(e).splitlines()[0])
