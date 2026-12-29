import os, sys, json, re
sys.path.insert(0, os.getcwd())
from collectors.common import settings
settings.init("ninja", "~/chrome-ninja-profile", "ninja_snapshots")
from playwright.sync_api import sync_playwright
from collectors.common.browser import launch_own_chrome, goto, save_debug

BASE = "https://restaurant-portal.ananinja.com/restaurants/orders_receiving"
TARGETS = {"products": ["المنتجات", "Products"], "addons": ["الإضافات", "Add-ons", "Addons", "Add ons"]}
got = []
with sync_playwright() as p:
    ctx = launch_own_chrome(p)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    def on(resp):
        try:
            if resp.request.resource_type in ("xhr", "fetch") and "json" in (resp.headers.get("content-type") or ""):
                got.append({"url": resp.url, "body": resp.text()[:6000]})
        except Exception:
            pass
    page.on("response", on)
    for key, names in TARGETS.items():
        got.clear()
        goto(page, BASE)
        page.wait_for_timeout(6000)
        clicked = False
        for nm in names:
            for f in page.frames:
                try:
                    f.get_by_text(nm, exact=True).first.click(timeout=4000)
                    clicked = True
                    break
                except Exception:
                    continue
            if clicked:
                break
        page.wait_for_timeout(10000)
        print(f"[{key}] clicked={clicked} url={page.url}")
        save_debug(f"ninja_{key}_probe", page)
        json.dump(got, open(f"{settings.SNAP}/ninja_{key}_api.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[{key}] captured {len(got)} JSON answers")
        for g in got:
            print("   ", len(g["body"]), g["url"][:130])
    ctx.close()
