"""Open a sidebar section (waits for the sidebar, retries, English and Arabic labels)."""
from collectors.common.browser import goto
from collectors.platforms.keeta import config


def open_section(page, label):
    ctx = page.context
    names = config.LABEL_ALIASES.get(label, [label])
    for attempt in range(2):
        for start in (config.HOME, config.ORDERS):
            try:
                goto(page, start)
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    pass
                page.wait_for_timeout(2000)
            except Exception as e:
                print(f"  open_section: {str(e).splitlines()[0][:70]}")
                page.wait_for_timeout(5000)
                continue
            before = len(ctx.pages)
            clicked = False
            for nm in names:
                for f in page.frames:
                    try:
                        loc = f.get_by_text(nm, exact=True).first
                        loc.wait_for(state="visible", timeout=8000)
                        loc.click(timeout=4000)
                        clicked = True
                        break
                    except Exception:
                        continue
                if clicked:
                    break
            if not clicked:
                continue
            page.wait_for_timeout(7000)
            if len(ctx.pages) > before:
                return ctx.pages[-1], True
            return page, False
    return None, False
