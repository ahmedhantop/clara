
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)
orders = {}      # key: "store-id"
menu = {}        # key: store -> list of menu items
overview = {}    # key: store -> numbers from the portal's home page

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/hub")
def hub():
    return render_template("hub.html")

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
    orders[key] = data
    return jsonify({"ok": True})

@app.route("/api/overview", methods=["GET"])
def get_overview():
    return jsonify(overview)

@app.route("/api/overview", methods=["POST"])
def set_overview():
    data = request.get_json()
    overview[data["store"]] = data
    return jsonify({"ok": True})

@app.route("/api/menu", methods=["GET"])
def get_menu():
    return jsonify([i for items in menu.values() for i in items])

@app.route("/api/menu", methods=["POST"])
def set_menu():
    data = request.get_json()
    store = data["store"]
    menu[store] = [{**i, "store": store} for i in data.get("items", [])]
    return jsonify({"ok": True, "count": len(menu[store])})
import json, os
DATA_FILE = "keeta_data.json"
sections = json.load(open(DATA_FILE)) if os.path.exists(DATA_FILE) else {}

@app.route("/api/keeta/sections", methods=["GET"])
def get_sections():
    return jsonify(sections)

@app.route("/api/keeta/sections", methods=["POST"])
def set_section():
    d = request.get_json()
    sections[d["name"]] = d
    json.dump(sections, open(DATA_FILE, "w"), ensure_ascii=False)
    return jsonify({"ok": True})

PERF_FILE = "keeta_perf.json"
perf = json.load(open(PERF_FILE)) if os.path.exists(PERF_FILE) else {}

@app.route("/api/keeta/performance", methods=["GET"])
def get_perf():
    return jsonify(perf)

@app.route("/api/keeta/performance", methods=["POST"])
def set_perf():
    global perf
    perf = request.get_json()
    json.dump(perf, open(PERF_FILE, "w"), ensure_ascii=False)
    return jsonify({"ok": True})
    
if __name__ == "__main__":
    app.run(port=5001, debug=True)
