"""Keeta branches -> portals/{portalId}/branches/{storeId} (runs before the orders)."""
import time
from collectors.common.store import save_branches
from collectors.platforms.keeta.branch import current_branch, list_branches
from collectors.platforms.keeta.products import open_products


def collect_branches(page):
    if open_products(page) is None:
        print("  branches: products page not ready")
        return []
    header = current_branch(page)
    branches = list_branches(page, trigger=header)
    if not branches:
        print("  branches: none found (the previous list stays in Firestore)")
        return []
    n = save_branches(branches)
    print(f"[{time.strftime('%H:%M:%S')}] branches saved: {n}")
    return branches
