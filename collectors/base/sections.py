"""Keeta sidebar pages (Reviews, Settings, ...), then Performance and Menu."""
import re, time
from collectors.common.browser import save_debug
from collectors.common.store import post
from collectors.platforms.keeta import config
from collectors.platforms.keeta.nav import open_section
from collectors.platforms.keeta.text import merged_lines, metrics
from collectors.platforms.keeta.performance import collect_performance
from collectors.platforms.keeta.menu import collect_menu
from collectors.platforms.keeta.products import collect_products


def collect_sections(page):
    for label in config.SECTIONS:
        try:
            pg, popup = open_section(page, label)
            if pg is None:
                print(f"  '{label}': not found in sidebar")
                continue
            slug = re.sub(r"\W+", "_", label.lower())
            lines = merged_lines(pg)
            save_debug(slug, pg)
            post("/api/keeta/sections", {"name": label, "url": pg.url, "updated": time.strftime("%H:%M:%S"),
                                         "metrics": metrics(lines), "lines": lines[:400]})
            print(f"  '{label}': {len(lines)} lines, {len(metrics(lines))} metrics")
            if popup:
                pg.close()
        except Exception as e:
            print(f"  '{label}' error:", str(e).splitlines()[0])
    for fn in (collect_performance, collect_menu, collect_products):
        try:
            fn(page)
        except Exception as e:
            print(f"  {fn.__name__} error:", str(e).splitlines()[0])
