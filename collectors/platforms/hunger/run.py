import time
from playwright.sync_api import sync_playwright
from collectors.platforms.hunger import config as cfg
from collectors.common.browser import (
    attach_hub_chrome,
    goto,
    on_login_page,
    load_cookies,
    save_cookies,
    wait_for_login,
)
from collectors.platforms.hunger.nav import discover
from collectors.platforms.hunger.branches import collect_branches
from collectors.platforms.hunger.orders import collect_orders
from collectors.platforms.hunger.refunds import collect_refunds
from collectors.platforms.hunger.home import collect_home
from collectors.platforms.hunger.sections import collect_sections, prune_sections


def main():
    with sync_playwright() as p:
        ctx = attach_hub_chrome(p)
        if ctx:
            print("Using the open hub Chrome window (your existing logins).")
            page = ctx.new_page()
            goto(page, cfg.BASE)
            page.wait_for_timeout(6000)
            if on_login_page(page) and load_cookies(ctx):
                print("Hub Chrome had no login - saved login restored.")
        else:
            print("Hub Chrome not running - opening the collector's own Chrome.")
            ctx = p.chromium.launch_persistent_context(
                cfg.PROFILE,
                channel="chrome",
                headless=False,
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                args=[
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
            if load_cookies(ctx):
                print("Saved login restored.")
            page = ctx.pages[0] if ctx.pages else ctx.new_page()

        print("HungerStation collector running. Keep this Chrome open. Ctrl+C to stop.")
        wait_for_login(page)
        save_cookies(ctx)
        discover(page)
        try:
            collect_branches(page)
        except Exception as e:
            print("branches error:", str(e).splitlines()[0])

        last_refunds, last_sections, last_branches, fails = 0, 0, time.time(), 0
        while True:
            try:
                if on_login_page(page):
                    wait_for_login(page, open_portal=False)
                    save_cookies(ctx)
                if time.time() - last_branches > 3600:
                    try:
                        collect_branches(page)
                    except Exception as e:
                        print("branches error:", str(e).splitlines()[0])
                    last_branches = time.time()
                n = collect_orders(page)
                fails = 0
                print(f"[{time.strftime('%H:%M:%S')}] hungerstation orders: {n}")
            except Exception as e:
                fails += 1
                print("orders error:", str(e).splitlines()[0])

            if time.time() - last_refunds > cfg.REFUND_EVERY:
                try:
                    total, _ = collect_refunds(page)
                    print(f"[{time.strftime('%H:%M:%S')}] hungerstation refunds: {total}")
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
                    new = ctx.new_page()
                    page.close()
                    page = new
                except Exception as e:
                    print(str(e)[:80])
                fails = 0

            if time.time() - last_sections > cfg.SECTION_EVERY:
                print("Collecting portal sections...")
                collect_sections(page)
                prune_sections()
                last_sections = time.time()

            save_cookies(ctx)
            time.sleep(cfg.POLL)


if __name__ == "__main__":
    main()
