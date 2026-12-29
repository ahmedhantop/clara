import json, os, time, threading
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)
orders = {}      # key: "store-id" (saved to orders.json, loaded below)
menu = {}        # key: store -> list of menu items (saved to menu.json, loaded below)
overview = {}    # key: store -> numbers from the portal's home page

# Optional Firestore Admin client (mirrors menu directly onto portals/{portalId}/branches/{branchId})
_FS_DB = None
_FS_SERVER_TS = None
try:
    import firebase_admin
    from firebase_admin import firestore as fs_admin

    if not firebase_admin._apps:
        cred_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or os.environ.get("FIREBASE_SERVICE_ACCOUNT")
        if cred_path and os.path.exists(cred_path):
            firebase_admin.initialize_app(firebase_admin.credentials.Certificate(cred_path))
        else:
            firebase_admin.initialize_app()
    _FS_DB = fs_admin.client()
    _FS_SERVER_TS = fs_admin.SERVER_TIMESTAMP
except Exception:
    _FS_DB = None
    _FS_SERVER_TS = None


def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    except Exception:
        return {}


SAVE_LOCK = threading.Lock()

def save_json(path, data):
    """Write then swap, so a crash never leaves half a file. Collectors send many orders at the same
    moment and Flask answers them side by side: one save at a time, each with its own temp file."""
    snapshot = dict(data) if isinstance(data, dict) else list(data)   # a copy: other requests may change it meanwhile
    with SAVE_LOCK:
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(snapshot, f, ensure_ascii=False)
            os.replace(tmp, path)
        except Exception as e:
            print(f"could not save {path}: {e}")
            try:
                os.remove(tmp)
            except OSError:
                pass


ORDERS_FILE = "orders.json"
orders.update(load_json(ORDERS_FILE))     # keep orders (and the menu "Sold" counts) across restarts


@app.route("/")
@app.route("/hub")
def hub():
    return render_template("hub.html")

@app.route("/old")
def index():
    return render_template("index.html")

# ---------- orders ----------
@app.route("/api/orders", methods=["GET"])
def get_orders():
    return jsonify(list(orders.values()))

@app.route("/api/orders", methods=["POST"])
def add_order():
    data = request.get_json()
    key = f"{data['store']}-{data['id']}"
    old = orders.get(key, {})
    if not data.get("items") and old.get("items"):
        data["items"] = old["items"]
    # keep the refund link if this order already has a refund
    ref = refunds.get(key)
    if ref:
        data["refunded"] = True
        data["refund_amount"] = ref.get("refund_amount", 0)
        data["refund_status"] = ref.get("status", "")
    orders[key] = data
    save_json(ORDERS_FILE, orders)
    return jsonify({"ok": True})

# ---------- refunds ----------
REFUNDS_FILE = "keeta_refunds.json"
refunds_store = load_json(REFUNDS_FILE)          # {"updated": "...", "items": {key: refund}}
refunds = refunds_store.setdefault("items", {})

@app.route("/api/refunds", methods=["GET"])
def get_refunds():
    store = request.args.get("store", "all")
    rows = [r for r in refunds.values() if store in ("all", r.get("store"))]
    rows.sort(key=lambda r: r.get("when", ""), reverse=True)
    return jsonify({"updated": refunds_store.get("updated"), "refunds": rows})

@app.route("/api/refunds", methods=["POST"])
def add_refund():
    data = request.get_json() or {}
    if not data.get("id"):
        return jsonify({"ok": False, "error": "missing id"}), 400
    data.setdefault("store", "keeta")
    key = f"{data['store']}-{data['id']}"
    refunds[key] = data
    refunds_store["updated"] = time.strftime("%H:%M:%S")
    save_json(REFUNDS_FILE, refunds_store)
    # mark the matching order as refunded
    if key in orders:
        orders[key].update({"refunded": True,
                            "refund_amount": data.get("refund_amount", 0),
                            "refund_status": data.get("status", "")})
    return jsonify({"ok": True})

@app.route("/api/refunds", methods=["DELETE"])
def delete_refunds():
    store = request.args.get("store")
    if not store:
        return jsonify({"ok": False, "error": "add ?store=..."}), 400
    gone = [k for k, r in refunds.items() if r.get("store") == store]
    for k in gone:
        del refunds[k]
    save_json(REFUNDS_FILE, refunds_store)
    return jsonify({"ok": True, "deleted": len(gone)})

# ---------- food cost per menu item (typed in on the Menu page) ----------
FOOD_FILE = "food_costs.json"
food_costs = load_json(FOOD_FILE)        # key: "store|item name" -> cost in SAR

@app.route("/api/food-cost", methods=["GET"])
def get_food_costs():
    return jsonify(food_costs)

@app.route("/api/food-cost", methods=["POST"])
def set_food_cost():
    d = request.get_json() or {}
    if not d.get("store") or not d.get("name"):
        return jsonify({"ok": False, "error": "store and name are required"}), 400
    key = f"{d['store']}|{d['name']}"
    cost = d.get("cost")
    if cost in (None, ""):
        food_costs.pop(key, None)             # cleared
    else:
        try:
            cost = round(float(cost), 2)
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "cost must be a number"}), 400
        if cost < 0:
            return jsonify({"ok": False, "error": "cost cannot be negative"}), 400
        food_costs[key] = cost
    save_json(FOOD_FILE, food_costs)
    return jsonify({"ok": True, "cost": food_costs.get(key)})

# ---------- overview ----------
@app.route("/api/overview", methods=["GET"])
def get_overview():
    return jsonify(overview)

@app.route("/api/overview", methods=["POST"])
def set_overview():
    data = request.get_json()
    overview[data["store"]] = data
    return jsonify({"ok": True})

# ---------- menu ----------
MENU_FILE = "menu.json"
menu.update(load_json(MENU_FILE))   # keep menus across Flask restarts

def _compact_menu_items(items, store, branch_name, branch_id):
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        out.append({
            "name": it.get("name", ""),
            "category": it.get("category", ""),
            "price": it.get("price"),
            "original": it.get("original"),
            "discount": it.get("discount"),
            "available": it.get("available"),
            "tag": it.get("tag", ""),
            "store": store,
            "branch": it.get("branch") or branch_name,
            "branchId": it.get("branchId") or branch_id,
        })
    return out

def _write_menu_to_branch_doc(portal_id, store, branch_name, branch_id, items):
    if _FS_DB is None:
        return False, "firestore_unavailable"
    bid = str(branch_id or "").strip()
    if not bid or bid.lower() == "unassigned":
        return False, "missing_branch_id"

    payload = {
        "branch": branch_name,
        "branchId": bid,
        "storeId": bid,
        "store": store,
        "portalId": portal_id,
        "menu_items": _compact_menu_items(items, store, branch_name, bid),
        "menu_count": len(items or []),
        "menu_updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if _FS_SERVER_TS is not None:
        payload["menu_updated_at"] = _FS_SERVER_TS

    branch_ref = (
        _FS_DB.collection("portals")
        .document(portal_id)
        .collection("branches")
        .document(bid)
    )
    branch_ref.set(payload, merge=True)
    return True, "branch_doc"

@app.route("/api/menu", methods=["GET"])
def get_menu():
    return jsonify([i for items in menu.values() for i in items])

@app.route("/api/menu", methods=["POST"])
def set_menu():
    data = request.get_json() or {}
    store = (data.get("store") or "").strip()
    if not store:
        return jsonify({"ok": False, "error": "missing store"}), 400

    items = [{**i, "store": store} for i in data.get("items", [])]
    menu[store] = items
    save_json(MENU_FILE, menu)

    branch_id = str(data.get("branchId") or data.get("storeId") or "").strip()
    branch_name = (data.get("branch") or "").strip()
    portal_id = (data.get("portalId") or store).strip()

    fs_ok, fs_mode = False, "disabled"
    try:
        fs_ok, fs_mode = _write_menu_to_branch_doc(portal_id, store, branch_name, branch_id, items)
    except Exception as e:
        print(f"firestore menu write error ({portal_id}/{branch_id}): {e}")
        fs_mode = "error"

    return jsonify({"ok": True, "count": len(items), "firestore": fs_ok, "mode": fs_mode})

# ---------- portal sections (any store) ----------
# keeta keeps its old file name so existing data is not lost
SECTION_FILES = {"keeta": "keeta_data.json"}
store_sections = {}

def sections_for(store):
    if store not in store_sections:
        store_sections[store] = load_json(SECTION_FILES.get(store, f"{store}_sections.json"))
    return store_sections[store]

@app.route("/api/<store>/sections", methods=["GET"])
def get_sections(store):
    return jsonify(sections_for(store))

@app.route("/api/<store>/sections", methods=["DELETE"])
def delete_section(store):
    """Remove one saved page, e.g. ?name=... for a page that should not have been collected."""
    name = request.args.get("name", "")
    data = sections_for(store)
    gone = [k for k in list(data) if k.strip() == name.strip() or (name.endswith("*") and k.strip().startswith(name[:-1].strip()))]
    for k in gone:
        del data[k]
    save_json(SECTION_FILES.get(store, f"{store}_sections.json"), data)
    return jsonify({"ok": True, "deleted": gone})

@app.route("/api/<store>/sections", methods=["POST"])
def set_section(store):
    d = request.get_json()
    data = sections_for(store)
    data[d["name"]] = d
    save_json(SECTION_FILES.get(store, f"{store}_sections.json"), data)
    return jsonify({"ok": True})

# ---------- keeta performance ----------
PERF_FILE = "keeta_perf.json"
perf = load_json(PERF_FILE)

@app.route("/api/keeta/performance", methods=["GET"])
def get_perf():
    return jsonify(perf)

@app.route("/api/keeta/performance", methods=["POST"])
def set_perf():
    global perf
    perf = request.get_json()
    save_json(PERF_FILE, perf)
    return jsonify({"ok": True})


if __name__ == "__main__":
    # on the server HUB_DEBUG=0 (no auto-reloader); on your Mac it stays as before
    app.run(host="127.0.0.1", port=5001, debug=os.environ.get("HUB_DEBUG", "1") == "1")