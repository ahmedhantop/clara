"""Keeta main loop."""
import json
import os
import re
import time
from playwright.sync_api import sync_playwright
from collectors.platforms.keeta import config                              # config first: it sets the account
from collectors.base import state   
from collectors.common.browser import attach_hub_chrome, launch_own_chrome
from collectors.platforms.keeta.orders import collect_orders
from collectors.platforms.keeta.home import collect_home
from collectors.platforms.keeta.refunds import collect_refunds
from collectors.base.sections import collect_sections
from collectors.platforms.keeta.menu import collect_menu
from collectors.platforms.keeta.products import collect_products
from collectors.base.branches import collect_branches


try:
    from collectors.platforms.keeta.brand_id import detect_brand as _external_detect_brand
except Exception:
    _external_detect_brand = None

_ID_KEYS = {"brandid", "brand_id", "merchantbrandid", "merchant_brand_id"}
_NAME_KEYS = {"brandname", "brand_name", "merchantbrandname", "merchant_brand_name"}
_BRAND_CACHE = {"brandId": None, "brandName": None}


def _valid_brand_id(val):
    if not val:
        return False
    s = str(val).strip()
    return s.isdigit() and int(s) > 0


def _extract_from_obj(obj, depth=0):
    if depth > 6 or obj is None:
        return None, None
    found_id, found_name = None, None
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if isinstance(v, (str, int)) and str(v).strip():
                val = str(v).strip()
                if not found_id and kl in _ID_KEYS and _valid_brand_id(val):
                    found_id = val
                if not found_name and kl in _NAME_KEYS and len(val) < 120:
                    found_name = val
            elif isinstance(v, (dict, list)):
                cid, cname = _extract_from_obj(v, depth + 1)
                if cid and not found_id:
                    found_id = cid
                if cname and not found_name:
                    found_name = cname
    elif isinstance(obj, list):
        for item in obj[:50]:
            cid, cname = _extract_from_obj(item, depth + 1)
            if cid and not found_id:
                found_id = cid
            if cname and not found_name:
                found_name = cname
    return found_id, found_name


def _sync_external_cache(cid, cname):
    if cid and _valid_brand_id(cid) and not _BRAND_CACHE.get("brandId"):
        _BRAND_CACHE["brandId"] = str(cid).strip()
    if cname and not _BRAND_CACHE.get("brandName"):
        _BRAND_CACHE["brandName"] = str(cname).strip()

    try:
        import collectors.platforms.keeta.brand_id as _bid_mod
        for attr in ("_CACHE", "_BRAND_CACHE"):
            cache = getattr(_bid_mod, attr, None)
            if isinstance(cache, dict):
                if _BRAND_CACHE.get("brandId") and not _valid_brand_id(cache.get("brandId")):
                    cache["brandId"] = _BRAND_CACHE["brandId"]
                elif _BRAND_CACHE.get("brandId") and not cache.get("brandId"):
                    cache["brandId"] = _BRAND_CACHE["brandId"]
                if _BRAND_CACHE.get("brandName") and not cache.get("brandName"):
                    cache["brandName"] = _BRAND_CACHE["brandName"]
    except Exception:
        pass


def detect_brand(page):
    """Detect brandId and brandName from external helper, response cache, URLs, or storage."""
    if callable(_external_detect_brand):
        try:
            ext = _external_detect_brand(page)
            if isinstance(ext, dict):
                eid = ext.get("brandId")
                ename = ext.get("brandName")
                if eid and not _valid_brand_id(eid):
                    eid = None
                _sync_external_cache(eid, ename)
        except Exception:
            pass

    if not _BRAND_CACHE.get("brandId"):
        for ctx in [page] + list(getattr(page, "frames", [])):
            try:
                url = ctx.url or ""
                m = re.search(r"(?:brandId|brand_id|brand)[=/]([1-9]\d*)", url, re.I)
                if m:
                    _sync_external_cache(m.group(1), None)
                    break
            except Exception:
                continue

    if not _BRAND_CACHE.get("brandId") or not _BRAND_CACHE.get("brandName"):
        js = """
        () => {
            const out = { brandId: null, brandName: null };
            const idKeys = ['brandid', 'brand_id', 'merchantbrandid', 'merchant_brand_id'];
            const nameKeys = ['brandname', 'brand_name', 'merchantbrandname', 'merchant_brand_name'];
            function walk(obj, d = 0) {
                if (!obj || typeof obj !== 'object' || d > 5) return;
                for (const [k, v] of Object.entries(obj)) {
                    const kl = String(k).toLowerCase();
                    if ((typeof v === 'string' || typeof v === 'number') && String(v).trim()) {
                        const val = String(v).trim();
                        if (!out.brandId && idKeys.includes(kl) && /^[1-9]\\d*$/.test(val)) out.brandId = val;
                        if (!out.brandName && nameKeys.includes(kl) && val.length < 120) out.brandName = val;
                    } else if (v && typeof v === 'object') {
                        walk(v, d + 1);
                    }
                }
            }
            for (const st of [window.localStorage, window.sessionStorage]) {
                try {
                    for (let i = 0; i < st.length; i++) {
                        const raw = st.getItem(st.key(i));
                        if (!raw) continue;
                        if (raw.startsWith('{') || raw.startsWith('[')) {
                            try { walk(JSON.parse(raw)); } catch (_) {}
                        }
                    }
                } catch (_) {}
            }
            return out;
        }
        """
        for ctx in [page] + list(getattr(page, "frames", [])):
            try:
                res = ctx.evaluate(js)
                if isinstance(res, dict):
                    _sync_external_cache(res.get("brandId"), res.get("brandName"))
            except Exception:
                continue

    return {
        "brandId": _BRAND_CACHE.get("brandId") if _valid_brand_id(_BRAND_CACHE.get("brandId")) else None,
        "brandName": _BRAND_CACHE.get("brandName") or None,
    }


def get_brand_info(page=None):
    if page is not None and not _BRAND_CACHE.get("brandId"):
        return detect_brand(page)
    return {
        "brandId": _BRAND_CACHE.get("brandId") if _valid_brand_id(_BRAND_CACHE.get("brandId")) else None,
        "brandName": _BRAND_CACHE.get("brandName") or None,
    }


def _attach_brand_capture(page):
    """Capture brandId and brandName from portal responses into the cache, if present."""
    def _on_response(resp):
        try:
            if resp.request.resource_type not in ("xhr", "fetch"):
                return
            url = (resp.url or "").lower()
            if "mykeeta.com" not in url:
                return
            ct = (resp.headers or {}).get("content-type", "").lower()
            if "json" not in ct:
                return
            body = resp.text()
            if not body or "brand" not in body.lower():
                return
            cid, cname = None, None
            try:
                cid, cname = _extract_from_obj(json.loads(body))
            except Exception:
                m_id = re.search(r'["\']?brand_?id["\']?\s*[:=]\s*["\']?([1-9]\d*)["\']?', body, re.I)
                m_nm = re.search(r'["\']?brand_?name["\']?\s*[:=]\s*["\']([^"\']{1,100})["\']', body, re.I)
                if m_id:
                    cid = m_id.group(1)
                if m_nm:
                    cname = m_nm.group(1)
            if cid or cname:
                _sync_external_cache(cid, cname)
        except Exception:
            pass

    try:
        page.on("response", _on_response)
    except Exception:
        pass
def main():
    with sync_playwright() as p:
        ctx = attach_hub_chrome(p)
        if ctx:
            print("Using the open hub Chrome window (your existing logins).")
            page = ctx.new_page()
        else:
            ctx = launch_own_chrome(p)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _attach_brand_capture(page)
        print("Keeta collector running. Keep this Chrome open. Ctrl+C to stop.")
        brand = detect_brand(page)
        print(f"brandId={brand.get('brandId')} brandName={brand.get('brandName')}")
        if os.environ.get("TEST_PRODUCTS") == "1":   # TEST_PRODUCTS=1 python3 keeta_collector.py
            collect_products(page)
        if os.environ.get("TEST_MENU") == "1":      # TEST_MENU=1 python3 keeta_collector.py
            collect_menu(page)
        last_sections, last_refunds, last_branches, fails = 0, 0, 0, 0
        brand_logged = bool(brand.get("brandId") or brand.get("brandName"))
        while True:
            if time.time() - last_branches > getattr(config, "BRANCH_EVERY", 180):
                try:
                    collect_branches(page)
                except Exception as e:
                    print("branches error:", str(e).splitlines()[0])
                last_branches = time.time()
                  
            try:
                n = collect_orders(page)
                fails = 0
                print(f"[{time.strftime('%H:%M:%S')}] orders: {n}, items read: {len(state.items_cache)}")
            except Exception as e:
                fails += 1
                print("orders error:", str(e).splitlines()[0])
            if not brand_logged:
                brand = detect_brand(page)
                if brand.get("brandId") or brand.get("brandName"):
                    print(f"brandId={brand.get('brandId')} brandName={brand.get('brandName')}")
                    brand_logged = True
            # refunds come right after orders
            if time.time() - last_refunds > config.REFUND_EVERY:
                try:
                    order_branch = getattr(state, "order_branch", {}) or {}
                    res = collect_refunds(page, platform="keeta", order_branch=order_branch)
                    if isinstance(res, tuple):
                        print(f"[{time.strftime('%H:%M:%S')}] refunds: {res[0]} ({res[1]} new)")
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
                    _attach_brand_capture(new)
                    page.close()
                    page = new
                except Exception as e:
                    print(str(e)[:80])
                fails = 0
            if time.time() - last_sections > config.SECTION_EVERY:
                print("Collecting sidebar sections...")
                collect_sections(page)
                last_sections = time.time()
            time.sleep(config.POLL)