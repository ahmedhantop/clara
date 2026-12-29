"""ninja: run."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.platforms.ninja.config import BASE, POLL, PROFILE, REFUND_EVERY, SECTION_EVERY
from collectors.platforms.ninja.core import attach_hub_chrome, discover, goto, load_cookies, on_login_page, save_cookies, wait_for_login
from collectors.platforms.ninja.home import collect_home
from collectors.platforms.ninja.orders import collect_orders, learn_dishes
from collectors.platforms.ninja.refunds import collect_refunds
from collectors.platforms.ninja.branches import collect_branches
from collectors.platforms.ninja.sections import collect_sections, prune_sections
from collectors.platforms.ninja.state import order_details


for _d in order_details.values():      # dish list from orders read in earlier runs
    learn_dishes(_d)


def main():
    with sync_playwright() as p:
        ctx = attach_hub_chrome(p)
        if ctx:
            print("Using the open hub Chrome window (your existing logins).")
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
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        print("Ninja collector running. Keep this Chrome open. Ctrl+C to stop.")
        wait_for_login(page)
        save_cookies(ctx)
        discover(page)
        collect_branches(page)
        last_refunds, last_sections, fails = 0, 0, 0
        while True:
            try:
                if on_login_page(page):
                    wait_for_login(page, open_portal=False)   # session expired: wait, don't reload
                    save_cookies(ctx)
                n = collect_orders(page)
                fails = 0
                print(f"[{time.strftime('%H:%M:%S')}] ninja orders: {n}")
            except Exception as e:
                fails += 1
                print("orders error:", str(e).splitlines()[0])
            # refunds come right after orders
            if time.time() - last_refunds > REFUND_EVERY:
                try:
                    total, _ = collect_refunds(page)
                    print(f"[{time.strftime('%H:%M:%S')}] ninja refunds: {total}")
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
