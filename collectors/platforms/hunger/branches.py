"""HungerStation branches -> portals/{portalId}/branches (switcher + snapshot fallback)."""
import hashlib
import json
import os
import re
import time

from collectors.common import settings, store
from collectors.common.browser import goto, save_debug
from collectors.common.store import norm_name

DASHBOARD_URL = "https://partner-app.hungerstation.com/dashboard"
SKIP_RE = re.compile(
    r"^(all stores|view business|\+\s*add store|search for stores|\d+\s*stores?)$",
    re.I,
)


def _ensure_settings():
    portal_id = os.environ.get("PORTAL_ID") or getattr(settings, "PORTAL_ID", None) or "hungerstation"
    profile = os.environ.get("CHROME_PROFILE", f"~/chrome-{portal_id}-profile")
    snap = os.environ.get("SNAP_DIR", f"{portal_id}_snapshots")
    if not getattr(settings, "PORTAL_ID", None) or not getattr(settings, "PLATFORM", None):
        settings.init("hungerstation", profile, snap)


def branch_sid(name: str) -> str:
    portal_id = getattr(settings, "PORTAL_ID", None) or "hungerstation"
    return "b" + hashlib.md5(
        f"{portal_id}|{norm_name(name)}".encode("utf-8")
    ).hexdigest()[:10]


def _open_switcher(page) -> bool:
    for _ in range(8):
        opened = page.evaluate(
            """() => {
                const nodes = [...document.querySelectorAll('button, [role="button"], a, div, span')];
                const target = nodes.find(el => {
                    const r = el.getBoundingClientRect();
                    if (r.width < 60 || r.height < 28 || r.width > 420 || r.height > 140) return false;
                    const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                    return /all stores/i.test(t) && /\\d+\\s*stores/i.test(t);
                }) || nodes.find(el => /^all stores$/i.test((el.innerText || '').trim()));
                if (!target) return false;
                (target.closest('button, [role="button"]') || target).click();
                return true;
            }"""
        )
        if opened:
            page.wait_for_timeout(1500)
            return True
        page.wait_for_timeout(1000)
    return False


def _expand_and_scroll(page) -> None:
    page.evaluate(
        """async () => {
            const sleep = ms => new Promise(r => setTimeout(r, ms));
            const btns = [...document.querySelectorAll('button, [role="button"]')];
            for (const b of btns) {
                const t = (b.innerText || '').trim().toLowerCase();
                if (t.includes('view brand')) {
                    const card = b.closest('div')?.parentElement;
                    if (card) {
                        const chev = [...card.querySelectorAll('button, [role="button"]')].find(x => x !== b);
                        if (chev) { chev.click(); await sleep(250); }
                    }
                }
            }
            const panels = [...document.querySelectorAll('div, section, ul, aside')].filter(
                el => el.scrollHeight > el.clientHeight + 40
            );
            for (const p of panels) {
                for (let y = 0; y <= p.scrollHeight; y += 400) {
                    p.scrollTop = y;
                    await sleep(120);
                }
            }
        }"""
    )
    page.wait_for_timeout(800)


def _extract_stores(page):
    raw_items = page.evaluate(
        """() => {
            const out = [], seen = new Set();
            const nodes = document.querySelectorAll('a, button, [role="button"], [role="option"], li, div');
            for (const el of nodes) {
                if (el.children.length > 5) continue;
                const txt = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                if (!txt || txt.length > 140) continue;
                const m = txt.match(/^(.+?)\\s*\\((\\d{3,})\\)(?:\\s*View brand)?$/i);
                if (!m) continue;
                const key = `${m[1].trim().toLowerCase()}|${m[2].trim()}`;
                if (!seen.has(key)) { seen.add(key); out.push([m[1].trim(), m[2].trim()]); }
            }
            return out;
        }"""
    )
    branches = []
    for name, code in raw_items or []:
        clean = re.sub(r"\s+", " ", name).strip()
        if not clean or SKIP_RE.match(clean):
            continue
        label = f"{clean} ({code})" if code else clean
        branches.append((label, branch_sid(label)))
    return branches


def _fallback_from_snapshots():
    snap_dir = getattr(settings, "SNAP_DIR", None) or "hungerstation_snapshots"
    names, seen = [], set()
    for fname in ("orders_last.txt", "refunds_last.txt"):
        path = os.path.join(snap_dir, fname)
        if not os.path.exists(path):
            continue
        txt = open(path, encoding="utf-8", errors="ignore").read()
        for m in re.finditer(r'"(?:branch|restaurant)"\s*:\s*"([^"]{2,120})"', txt):
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            k = norm_name(val)
            if k and k not in seen:
                seen.add(k)
                names.append(val)
    return [(n, branch_sid(n)) for n in names]


def _save_branches_safe(branches):
    col = store.portal_ref().collection("branches")
    saved = 0
    for name, sid in branches:
        doc = {
            "storeId": sid,
            "name": name,
            "nameKey": norm_name(name),
            "portalId": settings.PORTAL_ID,
            "platform": "hungerstation",
            "active": True,
        }
        if hasattr(store, "_write"):
            store._write(col.document(sid), doc)
        else:
            col.document(sid).set(doc, merge=True)
        if hasattr(store, "_register"):
            store._register(name, sid)
        saved += 1
    return saved


def collect_branches(page):
    _ensure_settings()
    goto(page, DASHBOARD_URL)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass

    branches = []
    for attempt in range(2):
        if _open_switcher(page):
            _expand_and_scroll(page)
            branches = _extract_stores(page)
        if branches:
            break
        if attempt == 0:
            page.reload(wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(3000)

    if not branches:
        save_debug("hunger_branches_fail", page)
        branches = _fallback_from_snapshots()
        if not branches:
            print("  hunger branches: switcher/branches not found (see hunger_branches_fail.png)")
            return []
        saved = _save_branches_safe(branches)
        names = [n for n, _ in branches]
        print(f"[{time.strftime('%H:%M:%S')}] hunger branches (snapshot fallback) saved: {saved}")
        return names

    save_debug("hunger_branches_ok", page, branches)
    saved = _save_branches_safe(branches)
    names = [n for n, _ in branches]
    print(f"[{time.strftime('%H:%M:%S')}] hunger branches saved: {saved}: {', '.join(names)[:200]}")
    return names
