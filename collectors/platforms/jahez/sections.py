import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common.store import post, db
from collectors.platforms.jahez.config import *

from collectors.platforms.jahez.core import *
from collectors.platforms.jahez.orders import post_menu_from_orders
from collectors.platforms.jahez.refunds import SKIP_SECTIONS, REPORT_PAGES, MENU_NAME_RE

MENU_URL = "https://restaurant-portal.jahez.net/menu-remote?tabIndex=0"
ZW_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")

def _clean_text(t):
    return re.sub(r"\s+", " ", ZW_RE.sub("", str(t or ""))).strip()

def _saved_branch_names():
    try:
        col = db.collection("portals").document(PORTAL_ID).collection("branches")
        return [
            (d.to_dict() or {}).get("name", "")
            for d in col.stream()
            if d.id != "unassigned" and (d.to_dict() or {}).get("name")
        ]
    except Exception as e:
        print("  _saved_branch_names error:", str(e)[:100])
        return []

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

def wanted_section(name):
    n = (name or "").strip("\u200f ")
    if not n or re.fullmatch(r"#?\s*\d{4,}", n) or SKIP_SECTIONS.search(n):
        return False
    return bool(REPORT_PAGES.search(n) or MENU_NAME_RE.search(n))

def _parse_sar(val):
    if val is None:
        return 0.0
    m = re.search(r"[-+]?\d+(?:\.\d{1,2})?", str(val).replace(",", ""))
    return float(m.group(0)) if m else 0.0

def read_menu(page):
    """Fallback: extract menu items from the Jahez Menu page DOM."""
    raw = page.evaluate("""() => {
        const out = [];
        const seen = new Set();
        const nodes = document.querySelectorAll(
            '[class*="product"], [class*="dish"], [class*="menu-item"], [class*="item-card"], [role="row"]'
        );
        for (const el of nodes) {
            const lines = (el.innerText || '')
                .split('\\n')
                .map(s => s.trim())
                .filter(Boolean);
            if (lines.length < 2 || lines.join(' ').length > 400) continue;
            const name = lines[0];
            const priceLine = lines.find(l => /(SAR|ر\\.س|\\d+\\.\\d{2})/i.test(l)) || '';
            const cat = el.closest('[class*="category"], section')?.querySelector('h1,h2,h3,h4')?.innerText?.trim() || 'Menu';
            const key = `${name}|${cat}|${priceLine}`;
            if (seen.has(key)) continue;
            seen.add(key);
            out.push({ name, category: cat, priceLine });
        }
        return out;
    }""")
    items = []
    for r in raw or []:
        name = _clean_text(r.get("name"))
        if not name:
            continue
        price = _parse_sar(r.get("priceLine"))
        if price <= 0:
            continue
        items.append({
            "name": name,
            "category": _clean_text(r.get("category") or "Menu"),
            "price": price,
            "original": None,
            "discount": None,
            "available": None,
            "tag": "",
            "branch": "",
        })
    return items

def menu_from_api(captured):
    """Parse ONLY Jahez menu-portal/menu-item JSON payloads (no option groups/modifiers)."""
    items, seen, partner = [], set(), ""

    # 1. Grab partner name if classification-configuration was captured
    for entry in captured or []:
        url = (entry.get("url") or "") if isinstance(entry, dict) else ""
        payload = entry.get("body") if isinstance(entry, dict) else entry
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                continue
        if "classification-configuration" in url and isinstance(payload, dict):
            partner = _clean_text(payload.get("partnerName")) or partner

    # 2. ONLY read actual menu items from the menu-item endpoint (never walk option-group JSON)
    for entry in captured or []:
        url = (entry.get("url") or "").lower() if isinstance(entry, dict) else ""
        if "menu-portal/menu-item" not in url:
            continue
        payload = entry.get("body") if isinstance(entry, dict) else entry
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                continue

        rows = payload.get("content") if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
        for obj in rows or []:
            if not isinstance(obj, dict):
                continue

            en = _clean_text(obj.get("englishName") or obj.get("nameEn"))
            ar = _clean_text(obj.get("arabicName") or obj.get("nameAr"))
            name = f"{en} || {ar}" if (en and ar and en != ar) else (en or ar or _clean_text(obj.get("name")))
            if not name:
                continue

            raw_price = obj.get("price") if obj.get("price") is not None else obj.get("unitPrice")
            p = _parse_sar(raw_price)
            if p <= 0:
                continue   # skip free modifiers / option-group items

            cat = _clean_text(
                obj.get("categoryEnglishName")
                or obj.get("categoryArabicName")
                or obj.get("categoryName")
                or obj.get("category")
                or "Menu"
            ) or "Menu"

            pid = str(obj.get("productId") or obj.get("id") or "")
            key = pid if pid else f"{name}|{cat}"
            if key in seen:
                continue
            seen.add(key)

            branch_name = _clean_text(
                obj.get("branchName")
                or obj.get("branch")
                or obj.get("storeName")
                or partner
            )

            items.append({
                "name": name,
                "category": cat,
                "price": p,
                "original": None,
                "discount": None,
                "available": None,
                "status_code": obj.get("status"),
                "tag": "",
                "restaurant": partner,
                "branch": branch_name,
                "id": pid,
            })

    return items

def page_lines(pg):
    try:
        raw = texts(pg)
        lines = []
        for t in raw or []:
            lines.extend(l.strip() for l in str(t).splitlines() if l.strip())
        if lines:
            return lines
    except Exception:
        pass
    try:
        txt = pg.evaluate("() => document.body ? document.body.innerText : ''") or ""
        return [l.strip() for l in txt.splitlines() if l.strip()]
    except Exception:
        return []

_METRIC_LINE_RE = re.compile(
    r"^(?:SAR|SR|ر\.?\s?س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(?:SAR|SR|ر\.?\s?س|﷼|%)?$",
    re.I,
)

def section_metrics(lines):
    out, seen = [], set()
    for i, raw in enumerate(lines or []):
        line = (raw or "").strip()
        if not line:
            continue
        m = LABEL_VALUE.match(line)
        if m:
            label = m.group(1).strip()
            if label not in seen:
                seen.add(label)
                out.append({"label": label, "value": m.group(2).strip(), "change": ""})
            continue
        if is_label(line) and i + 1 < len(lines):
            nxt = (lines[i + 1] or "").strip()
            if _METRIC_LINE_RE.match(nxt) and line not in seen:
                seen.add(line)
                chg = lines[i + 2].strip() if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", (lines[i + 2] or "").strip()) else ""
                out.append({"label": line, "value": nxt, "change": chg})
    return out

def collect_sections(page):
    menu_items = []
    nav = set(nav_names)
    for name in nav_names:
        if not wanted_section(name) or name in external_names or name in left_portal:
            continue
        if not REPORT_PAGES.search(name) and (ORDERS_RE.search(name) or REFUNDS_RE.search(name) or HOME_RE.search(name)):
            continue

        is_menu = bool(MENU_NAME_RE.search(name)) or "قائمة" in name or "menu" in name.lower()
        captured_json = []

        def _on_resp(resp):
            try:
                ct = (resp.headers.get("content-type") or "").lower()
                if "json" in ct or "menu" in resp.url.lower() or "product" in resp.url.lower() or "item" in resp.url.lower():
                    body = resp.text()
                    captured_json.append({"url": resp.url, "status": resp.status, "body": body})
            except Exception:
                pass

        if is_menu:
            page.on("response", _on_resp)

        try:
            link = MENU_URL if is_menu else nav_links.get(name)
            print(f"  [debug] opening section '{name}' (is_menu={is_menu}) -> {link}")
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
                if not same_site(page.url):
                    print(f"  section '{name}': opens another website ({site_of(page.url)}) - skipped")
                    left_portal.add(name)
                    goto(page, BASE)
                    continue
                dismiss_popups(page)

            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(4000)

            if is_menu:
                print(f"  [debug] captured {len(captured_json)} JSON/menu response(s)")
                for entry in captured_json:
                    if any(k in entry["url"].lower() for k in ("menu", "product", "item", "categor")):
                        print(f"    -> {entry['status']} {entry['url']} ({len(entry['body'])} chars)")

                got = menu_from_api(captured_json)
                if got:
                    print(f"    menu read from API JSON ({len(got)} items)")
                else:
                    os.makedirs(SNAP, exist_ok=True)
                    with open(f"{SNAP}/menu_debug_api.json", "w", encoding="utf-8") as f:
                        json.dump(
                            [{"url": e["url"], "status": e["status"], "body": e["body"][:3000]} for e in captured_json],
                            f, ensure_ascii=False, indent=2
                        )
                    print(f"    [debug] saved {SNAP}/menu_debug_api.json")
                    got = read_menu(page)

                have = {(i.get("id") or f"{i['name']}|{i['category']}") for i in menu_items}
                menu_items += [
                    i for i in got
                    if (i.get("id") or f"{i['name']}|{i['category']}") not in have
                ]
                print(f"  menu '{name}': {len(got)} items")
                if not got:
                    save_debug("menu_empty_" + re.sub(r"\W+", "_", name.lower()).strip("_"), page)
            else:
                page.wait_for_timeout(3000)

            lines = [l for l in page_lines(page) if l.strip("\u200f ") not in nav]   # drop the sidebar
            m = section_metrics(lines)
            slug = re.sub(r"\W+", "_", name.lower()).strip("_")
            save_debug("section_" + slug, page)
            post(f"/api/{STORE}/sections", {
                "name": name,
                "url": page.url,
                "updated": time.strftime("%H:%M:%S"),
                "metrics": m[:40],
                "lines": lines[:400],
            })
            print(f"  section '{name}': {len(lines)} lines, {len(m)} figures")
        except Exception as e:
            print(f"  section '{name}' error:", str(e).splitlines()[0])
        finally:
            if is_menu:
                try:
                    page.remove_listener("response", _on_resp)
                except Exception:
                    pass

    global menu_page_ok
    menu_page_ok = bool(menu_items)
    if menu_items:
        branches = _saved_branch_names()
        if branches:
            for bname in branches:
                tagged = [{**it, "branch": bname} for it in menu_items]
                post("/api/menu", {"store": STORE, "items": tagged})
            print(f"  menu posted to {len(branches)} branch(es): {', '.join(branches)}")
        else:
            post("/api/menu", {"store": STORE, "items": menu_items})
    else:
        print("  menu: no items read from menu page (skipping post_menu_from_orders)")

# ---------- home ----------
NUM_LINE = re.compile(r"^(SAR|ر\.س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(SAR|ر\.س|﷼|%)?$")
CURRENCY_ONLY = re.compile(r"^(SAR|SR|ر\.?\s?س|﷼)$", re.I)
LABEL_VALUE = re.compile(
    r"^([^\d٠-٩:]{2,50}?)\s*[:：]\s*((?:SAR|SR|ر\.?\s?س|﷼)?\s*[-+]?[\d٠-٩][\d٠-٩.,٫٬]*\s*(?:SAR|SR|ر\.?\s?س|﷼|%)?)$",
    re.I,
)

def figure_lines(pg):
    lines = []
    for t in texts(pg):
        lines += [l.strip() for l in t.splitlines() if l.strip()]
    out, i = [], 0
    while i < len(lines):                 # "SAR" on its own line + number on the next
        if CURRENCY_ONLY.match(lines[i]) and i + 1 < len(lines) and NUM_LINE.match(lines[i + 1]):
            out.append(lines[i] + " " + lines[i + 1]); i += 2
        else:
            out.append(lines[i]); i += 1
    return out

def is_label(l):
    return (not NUM_LINE.match(l) and len(l) < 60 and re.search(r"[A-Za-z؀-ۿ]", l)
            and not re.match(r"^[-+]?[\d.]+%$", l))

def home_metrics(lines):
    out, used = [], set()
    for i, l in enumerate(lines):
        m = LABEL_VALUE.match(l)                      # "Orders: 12"
        if m:
            out.append({"label": m.group(1).strip(), "value": m.group(2).strip(), "change": ""}); used.add(i)
    for i in range(len(lines) - 1):                   # "Orders" / "12"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if is_label(a) and NUM_LINE.match(b):
            chg = lines[i + 2] if i + 2 < len(lines) and re.match(r"^[-+]?[\d.]+%$", lines[i + 2]) else ""
            out.append({"label": a, "value": b, "change": chg}); used.update({i, i + 1})
    for i in range(len(lines) - 1):                   # "12" / "Orders"
        a, b = lines[i], lines[i + 1]
        if i in used or i + 1 in used:
            continue
        if NUM_LINE.match(a) and is_label(b):
            out.append({"label": b, "value": a, "change": ""}); used.update({i, i + 1})
    seen, uniq = set(), []
    for m in out:
        if m["label"] not in seen:
            seen.add(m["label"]); uniq.append(m)
    return uniq