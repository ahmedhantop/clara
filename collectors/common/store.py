"""Everything that writes to Firestore.

Legacy flat collections (while DUAL_WRITE=1) and the new structure:
  portals/{portalId}/branches/{storeId}/{orders|refunds|products}/...
  portals/{portalId}/overview/current
"""
import os, re, json, hashlib, copy
import firebase_admin
from firebase_admin import credentials, firestore
from collectors.common import settings

if not firebase_admin._apps:
    firebase_admin.initialize_app(credentials.Certificate(os.path.expanduser("~/secrets/serviceAccountKey.json")))
db = firestore.client()
DUAL_WRITE = os.environ.get("DUAL_WRITE", "0") == "1"      # DUAL_WRITE=0 stops the old flat collections
_last = {}   # path -> hash of what was written, to skip repeat writes


# ---------- helpers ----------
def _fs_clean(o):
    """Firestore does not accept empty field names, so replace them."""
    if isinstance(o, dict):
        return {(str(k) or "_"): _fs_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_fs_clean(v) for v in o]
    return o


def _doc_id(x):
    x = re.sub(r"[/\s]+", "_", str(x)).strip("_")
    return x or hashlib.md5(str(x).encode()).hexdigest()[:12]


def _write(ref, data):
    """Write one document, skipping it when nothing changed since the last write."""
    data = _fs_clean(data)
    h = hashlib.md5(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    if _last.get(ref.path) == h:
        return
    ref.set({**data, "saved_at": firestore.SERVER_TIMESTAMP}, merge=True)
    _last[ref.path] = h


# ---------- branches: names -> store ids ----------
def norm_name(s):
    return re.sub(r"[\W_]+", "", str(s or "").lower())


def paren_part(s):
    m = re.search(r"[(（]([^()（）]+)[)）]\s*$", str(s or ""))
    return norm_name(m.group(1)) if m else ""


_BR = {"loaded": False, "names": {}, "paren": {}, "warned": set()}


def portal_ref():
    return db.collection("portals").document(settings.PORTAL_ID)


def branch_ref(sid):
    return portal_ref().collection("branches").document(str(sid))


def _register(name, sid):
    _BR["names"][norm_name(name)] = str(sid)
    p = paren_part(name)
    if p:
        _BR["paren"].setdefault(p, set()).add(str(sid))


def register_branch_alias(name, sid):
    if name and sid:
        _register(name, str(sid))


def load_branch_map():
    """Read the saved branches of this portal, so orders can be routed even before the next discovery."""
    try:
        for d in portal_ref().collection("branches").stream():
            x = d.to_dict() or {}
            if d.id != "unassigned" and x.get("name"):
                _register(x["name"], d.id)
    except Exception as e:
        print("load_branch_map failed:", str(e)[:100])
    _BR["loaded"] = True


def save_branches(branches):
    """branches = [(name, storeId)]. Writes portals/{pid} and portals/{pid}/branches/{storeId}."""
    pid, plat = settings.PORTAL_ID, settings.PLATFORM
    _write(portal_ref(), {"portalId": pid, "platform": plat, "branchCount": len(branches)})
    for name, sid in branches:
        sid = str(sid)
        _register(name, sid)
        _write(branch_ref(sid), {"storeId": sid, "name": name, "nameKey": norm_name(name),
                                 "portalId": pid, "platform": plat, "active": True})
    _BR["loaded"] = True
    return len(branches)


def branch_for(text):
    """The storeId for a branch name as the orders list shows it ('Beefo(الطايف)'), else 'unassigned'."""
    if not _BR["loaded"]:
        load_branch_map()
    n = norm_name(text)
    if n and n in _BR["names"]:
        return _BR["names"][n]
    p = paren_part(text)
    if p and len(_BR["paren"].get(p, ())) == 1:
        return next(iter(_BR["paren"][p]))
    if n and n not in _BR["warned"]:
        _BR["warned"].add(n)
        print(f"  store: no branch matches '{text}' -> unassigned")
    return "unassigned"


# ---------- legacy flat collections ----------
def _branch_hash(text):
    t = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    return hashlib.md5(f"{settings.PORTAL_ID}|{t}".encode("utf-8")).hexdigest()[:10] if t else ""


def _tag_legacy(path, data):
    data["portalId"] = settings.PORTAL_ID
    if path in ("/api/orders", "/api/refunds"):
        data["branchId"] = _branch_hash(data.get("branch") or data.get("restaurant"))
    elif path == "/api/menu":
        for it in data.get("items", []):
            it["portalId"] = settings.PORTAL_ID
            it["branchId"] = _branch_hash(it.get("branch"))
    elif path == "/api/products":
        data["branchId"] = _branch_hash(data.get("branch"))
        for it in data.get("items", []):
            it["portalId"] = settings.PORTAL_ID
            it["branchId"] = data["branchId"]


def _post_legacy(path, data):
    pid, plat = settings.PORTAL_ID, settings.PLATFORM
    try:
        if path == "/api/orders":
            col, doc = "orders", f"{pid}_{_doc_id(data['id'])}"
        elif path == "/api/refunds":
            col, doc = "refunds", f"{pid}_{_doc_id(data['id'])}"
        elif path == "/api/overview":
            col, doc = "overview", pid
        elif path == "/api/menu":
            col, doc = "menu", pid
        elif path == "/api/products":
            if not _branch_hash(data.get("branch")):
                return
            col, doc = "products", f"{pid}_{_branch_hash(data.get('branch'))}"
        elif path == f"/api/{plat}/performance":
            col, doc = f"{plat}_performance", ("latest" if settings.DEFAULT_ACC else pid)
        elif path == f"/api/{plat}/sections":
            slug = _doc_id(re.sub(r"\W+", "_", data["name"].lower()))
            col, doc = f"{plat}_sections", (slug if settings.DEFAULT_ACC else f"{pid}__{slug}")
        else:
            return
        _tag_legacy(path, data)
        _write(db.collection(col).document(doc), data)
    except Exception as e:
        print("Firestore write failed (flat):", str(e)[:120])


# ---------- new structure ----------
def _post_nested(path, data):
    pid = settings.PORTAL_ID
    data["portalId"] = pid
    ref = None

    if path in ("/api/orders", "/api/refunds"):
        text = data.get("branch") or data.get("restaurant")
        sid = branch_for(text)
        explicit_sid = str(data.get("branchId") or "").strip()
        if sid == "unassigned" and explicit_sid and explicit_sid != "unassigned":
            sid = explicit_sid
        if sid == "unassigned":
            _write(branch_ref("unassigned"), {
                "storeId": "unassigned",
                "name": "Unassigned",
                "portalId": pid,
                "platform": settings.PLATFORM,
                "active": True,
            })
        data["branchId"] = sid
        data["branchName"] = text or ""
        ref = branch_ref(sid).collection(path.split("/")[-1]).document(_doc_id(data["id"]))

    elif path in ("/api/products", "/api/menu"):
        items = data.get("items") or []
        by_branch = {}

        explicit_sid = str(data.get("storeId") or data.get("branchId") or "").strip()
        if explicit_sid and explicit_sid.lower() != "unassigned":
            b_name = str(data.get("branch") or (items[0].get("branch") if items else "") or "").strip()
            by_branch[explicit_sid] = (b_name, items)
        else:
            for it in items:
                raw_branches = []
                if it.get("branch"):
                    raw_branches.append(str(it.get("branch")).strip())
                if isinstance(it.get("branches"), list):
                    raw_branches.extend(str(b).strip() for b in it.get("branches") if str(b).strip())
                if not raw_branches:
                    fallback = str(it.get("restaurant") or data.get("branch") or "").strip()
                    if fallback:
                        raw_branches.append(fallback)

                targets = [(branch_for(b), b) for b in raw_branches] if raw_branches else []
                for sid, b_name in targets:
                    if not sid or sid.lower() == "unassigned":
                        continue
                    cur_name, cur_items = by_branch.setdefault(sid, (b_name, []))
                    cur_items.append(it)

        store_name = data.get("store") or settings.PLATFORM
        for sid, (b_name, b_items) in by_branch.items():
            resolved_name = b_name or data.get("branch") or ""
            prod_col = branch_ref(sid).collection("products")

            # Remove legacy single-doc snapshot if present
            try:
                prod_col.document("current").delete()
            except Exception:
                pass

            # Keep lightweight summary metadata on the branch doc (avoids 1 MB doc bloat)
            _write(branch_ref(sid), {
                "storeId": sid,
                "branchId": sid,
                "branch": resolved_name,
                "store": store_name,
                "portalId": pid,
                "productCount": len(b_items),
            })

            # Write each product as its own document under branches/{storeId}/products/{docId}
            for idx, it in enumerate(b_items):
                row = dict(it)
                row["portalId"] = pid
                row["branchId"] = sid
                row["storeId"] = sid
                if resolved_name and not row.get("branch"):
                    row["branch"] = resolved_name
                if not row.get("store"):
                    row["store"] = store_name
                item_key = (
                    row.get("id")
                    or row.get("productId")
                    or row.get("itemId")
                    or row.get("sku")
                    or f"{sid}_{row.get('category', '')}_{row.get('name', idx)}"
                )
                _write(prod_col.document(_doc_id(item_key)), row)
        return

    elif path == "/api/overview":
        ref = portal_ref().collection("overview").document("current")
    elif path == f"/api/{settings.PLATFORM}/addons":
        ref = portal_ref().collection("addons").document("current")        # the Add-ons tab reads this document
    else:
        return

    if ref is not None:
        _write(ref, data)


def post(path, data):
    """Save one record. Callers send the same paths as before (/api/orders, /api/products, ...)."""
    # orders / refunds / products now live only under portals/...; the rest is still read from the flat collections
    if False:  # legacy root-collection writes disabled; keep all data under portals/
        _post_legacy(path, copy.deepcopy(data))
    try:
        _post_nested(path, copy.deepcopy(data))
    except Exception as e:
        print("Firestore write failed (nested):", str(e)[:120])
