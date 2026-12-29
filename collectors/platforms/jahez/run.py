"""jahez: run."""
import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *
from collectors.platforms.jahez.core import *
from collectors.platforms.jahez.branches import collect_branches
from collectors.platforms.jahez.orders import collect_orders
from collectors.platforms.jahez.refunds import collect_refunds
from collectors.platforms.jahez.sections import collect_sections, prune_sections
from collectors.platforms.jahez.home import collect_home


def main():
    CDP_URL = os.environ.get("HUB_CHROME", "http://127.0.0.1:9222")
    # on the server: never open a second Chrome - wait for the hub Chrome instead
    REQUIRE_HUB = os.environ.get("HUB_CHROME_REQUIRED") == "1"

    def attach_hub_chrome(p):
        if not DEFAULT_ACC:
            return None
        while True:
            try:
                requests.get(CDP_URL + "/json/version", timeout=2)
                browser = p.chromium.connect_over_cdp(CDP_URL)
                return browser.contexts[0] if browser.contexts else browser.new_context()
            except Exception as e:
                if not REQUIRE_HUB:
                    return None
                print("waiting for the hub Chrome...", str(e).splitlines()[0][:60])
                time.sleep(5)

    with sync_playwright() as p:
        ctx = attach_hub_chrome(p)
        if ctx:
            print("Using the open hub Chrome window (your existing logins).")
            restore_tab_storage(ctx)
            page = ctx.new_page()          # own tab - your other tabs are left alone
            goto(page, BASE)
            page.wait_for_timeout(6000)
            if on_login_page(page) and load_cookies(ctx):   # hub Chrome was restarted and lost the login
                print("Hub Chrome had no login - saved login restored.")
        else:
            print("Hub Chrome not running - opening the collector's own Chrome.")
            ctx = p.chromium.launch_persistent_context(
                PROFILE, channel="chrome", headless=False,
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                args=["--no-first-run", "--no-default-browser-check",
                      "--disable-blink-features=AutomationControlled"])
            if load_cookies(ctx):
                print("Saved login restored.")
            if restore_tab_storage(ctx):
                print("Saved orders sign-in restored.")
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        print("Jahez collector running (version 2026-11-20). Keep this Chrome open. Ctrl+C to stop.")
        wait_for_login(page)
        save_cookies(ctx)
        discover(page)
        try:
            collect_branches(page)
        except Exception as e:
            print("branches error:", str(e).splitlines()[0])
        last_refunds, last_sections, fails = 0, 0, 0
        while True:
            try:
                if on_login_page(page):
                    wait_for_login(page, open_portal=False)   # session expired: wait, don't reload
                    save_cookies(ctx)
                n = collect_orders(page)
                fails = 0
                print(f"[{time.strftime('%H:%M:%S')}] jahez orders: {n}")
            except Exception as e:
                fails += 1
                print("orders error:", str(e).splitlines()[0])
            # refunds come right after orders
            if time.time() - last_refunds > REFUND_EVERY:
                try:
                    total, _ = collect_refunds(page)
                    print(f"[{time.strftime('%H:%M:%S')}] jahez refunds: {total}")
                except Exception as e:
                    print("refunds error:", str(e).splitlines()[0])
                last_refunds = time.time()
            try:
                collect_home(page)
            except Exception as e:
                print("home error:", str(e).splitlines()[0])
            if fails >= 3:
                print("3 failures in a row - opening a fresh tab")
                try:
                    new = ctx.new_page(); page.close(); page = new
                except Exception as e:
                    print(str(e)[:80])
                fails = 0
            if time.time() - last_sections > SECTION_EVERY:
                print("Collecting portal sections...")
                collect_sections(page)
                prune_sections()
                last_sections = time.time()
            save_cookies(ctx)               # keep the newest login on disk
            time.sleep(POLL)
