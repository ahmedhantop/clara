"""Ninja branches -> portals/{portalId}/branches/{storeId}."""
import re, time
from collectors.common.store import save_branches, register_branch_alias
from collectors.platforms.ninja.config import BASE, SNAP, nav_links
from collectors.platforms.ninja.core import goto, open_item, read_tables, save_debug
from collectors.platforms.ninja.menu import next_page, page_signature

BRANCHES_RE = re.compile(r"^branches$|الفروع", re.I)


def collect_branches(page):
    hrefs = [h for n, h in nav_links.items() if BRANCHES_RE.search(n)]
    goto(page, BASE)
    page.wait_for_timeout(4000)
    opened = open_item(page, "Branches", hrefs)
    if not opened:
        print("  branches: could not open Branches page")
        return []
    page.wait_for_timeout(4000)
    branches = []
    seen = set()
    seen_pages = set()
    for _ in range(15):
        tables = read_tables(page, 12000)
        for t in tables:
            heads = [h.strip().lower() for h in t.get("heads", [])]
            id_idx = next((i for i, h in enumerate(heads) if h == "id" or "id" in h), None)
            en_idx = next((i for i, h in enumerate(heads) if "english" in h or h == "name"), None)
            ar_idx = next((i for i, h in enumerate(heads) if "arabic" in h), None)
            if id_idx is None or en_idx is None:
                continue
            for cells in t.get("rows", []):
                if id_idx >= len(cells) or en_idx >= len(cells):
                    continue
                sid = cells[id_idx].strip()
                en_name = cells[en_idx].strip()
                ar_name = cells[ar_idx].strip() if (ar_idx is not None and ar_idx < len(cells)) else ""
                if not sid or not en_name or sid in seen:
                    continue
                seen.add(sid)
                branches.append((en_name, sid))
                if ar_name:
                    register_branch_alias(ar_name, sid)
        if not next_page(page, seen_pages):
            break
    if not branches:
        save_debug("branches_empty", page, [])
        print(f"  branches: none parsed - see {SNAP}/branches_empty.png")
        return []
    n = save_branches(branches)
    print(f"[{time.strftime('%H:%M:%S')}] ninja branches saved: {n}")
    return branches
