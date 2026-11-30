
import os, re, sys, shutil, time

if not (os.path.exists("app.py") and os.path.exists("keeta_collector.py")):
    sys.exit("Run this from ~/company_hub (cd ~/company_hub first).")

FILES = {'refunds.py': '"""Refunds add-on: API + page. Registered from app.py with two lines."""\nimport json, os, time\nfrom flask import Blueprint, jsonify, request, render_template\n\nbp = Blueprint("refunds", __name__)\nFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keeta_refunds.json")\n\n\ndef _load():\n    try:\n        return json.load(open(FILE, encoding="utf-8"))\n    except Exception:\n        return {}\n\n\nrefunds = _load()\n\n\n@bp.route("/refunds")\ndef refunds_page():\n    return render_template("refunds.html")\n\n\n@bp.route("/api/refunds", methods=["GET"])\ndef get_refunds():\n    return jsonify(sorted(refunds.values(), key=lambda r: r.get("first_seen", ""), reverse=True))\n\n\n@bp.route("/api/refunds", methods=["POST"])\ndef set_refunds():\n    body = request.get_json(silent=True) or {}\n    for r in body.get("refunds", []):\n        if not r.get("id"):\n            continue\n        old = refunds.get(r["id"], {})\n        r["first_seen"] = old.get("first_seen") or time.strftime("%Y-%m-%d %H:%M:%S")\n        refunds[r["id"]] = r\n    json.dump(refunds, open(FILE, "w", encoding="utf-8"), ensure_ascii=False)\n    return jsonify({"ok": True, "count": len(refunds)})\n', 'refunds_collector.py': '"""Reads Keeta\'s \'Refund orders\' page. Called from keeta_collector.py."""\nimport re\n\n\ndef _sar(x):\n    m = re.search(r"SAR\\s*([\\d.,]+)", x or "")\n    return float(m.group(1).replace(",", "")) if m else None\n\n\ndef parse_refunds(lines):\n    starts = [i for i, l in enumerate(lines) if re.search(r"\\bID:\\s*\\d{6,}\\s*$", l)]\n    end_all = next((i for i, l in enumerate(lines)\n                    if l.startswith("Refund policy") or l.startswith("1. Verify")), len(lines))\n    out = []\n    for n, s in enumerate(starts):\n        e = min(starts[n + 1] if n + 1 < len(starts) else end_all, end_all)\n        blk = lines[s:e]\n        m = re.match(r"^(.*?)\\s*ID:\\s*(\\d{6,})\\s*$", blk[0])\n        branch, sid = (m.group(1).strip(), m.group(2)) if m else (blk[0], "")\n        order_no = next((l for l in blk[1:] if re.fullmatch(r"\\d{3,6}", l)), "")\n        if not order_no:\n            continue\n        status = next((l for l in blk if re.fullmatch(\n            r"(Completed|Cancelled|Canceled|In progress|Pending|Processing)", l)), "")\n        when = next((l for l in blk if "(GMT" in l and "appeal" not in l.lower()), "")\n        reason = next((l.split(":", 1)[1].strip() for l in blk if l.startswith("Refund reason:")), "")\n        if "Responsibility:" in blk:\n            k = blk.index("Responsibility:")\n            resp = blk[k + 1] if k + 1 < len(blk) else ""\n        else:\n            resp = next((l for l in blk if l in ("Store", "Keeta", "Customer", "Rider")), "")\n        amount, kind = 0.0, "Refund"\n        if "Refund amount" in blk:\n            v = _sar(blk[blk.index("Refund amount") - 1])\n            amount = v if v is not None else 0.0\n        elif "Compensation from Keeta:" in blk:\n            k = blk.index("Compensation from Keeta:")\n            amount = _sar(blk[k + 1] if k + 1 < len(blk) else "") or 0.0\n            kind = "Compensation"\n        item, note = "", ""\n        if "Partial refund details" in blk:\n            k = blk.index("Partial refund details")\n            if k + 3 < len(blk) and re.fullmatch(r"\\d+x", blk[k + 1]):\n                item, note = blk[k + 2], blk[k + 3]\n        am = re.search(r"appeal before (.+?)\\.", next((l for l in blk if "appeal before" in l), ""))\n        out.append({"id": f"{sid}-{order_no}", "order_no": order_no, "store_id": sid, "branch": branch,\n                    "status": status, "time": when, "reason": reason, "responsibility": resp,\n                    "kind": kind, "amount": amount, "item": item, "note": note,\n                    "can_appeal": "Appeal" in blk, "appeal_by": am.group(1) if am else ""})\n    return out\n\n\ndef collect(page, open_section, best_lines, save_debug, post):\n    pg, popup = open_section(page, "Refund orders")\n    if pg is None:\n        print("  refunds: not found in sidebar")\n        return\n    items = parse_refunds(best_lines(pg))\n    save_debug("refunds_last", pg)\n    if not items:\n        print("  refunds: none found (see keeta_snapshots/refunds_last.txt/.png)")\n    else:\n        post("/api/refunds", {"refunds": items})\n        total = sum(i["amount"] for i in items if i["kind"] == "Refund")\n        print(f"  refunds: {len(items)} read, SAR {total:.2f} refunded")\n    if popup:\n        pg.close()\n', 'templates/refunds.html': '<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="UTF-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n  <title>Refunds</title>\n  <link rel="stylesheet" href="{{ url_for(\'static\', filename=\'css/hub.css\') }}">\n  <link rel="stylesheet" href="{{ url_for(\'static\', filename=\'css/refunds.css\') }}">\n</head>\n<body>\n  <aside class="sidebar">\n    <div class="brand">Restaurant Hub</div>\n    <nav>\n      <a href="/hub#home">Home</a>\n      <a href="/hub#orders">Orders</a>\n      <a href="/refunds" class="active">Refunds</a>\n      <a href="/hub#menu">Menu</a>\n      <a href="/hub#reports">Reports</a>\n    </nav>\n    <a class="back" href="/">Old dashboard</a>\n  </aside>\n  <main>\n    <header class="topbar">\n      <h1>Refunds</h1>\n      <div class="filter" id="rf-filter"></div>\n    </header>\n    <div class="cards" id="rf-cards"></div>\n    <p class="muted" id="rf-empty" style="display:none">No refunds read yet. The collector checks every 5 minutes.</p>\n    <button class="markbtn" id="rf-mark">Mark all as seen</button>\n    <table class="orders">\n      <thead><tr><th>Order</th><th>Branch</th><th>Item</th><th>Reason</th><th>Responsibility</th><th>Time</th><th class="r">Amount</th></tr></thead>\n      <tbody id="rf-body"></tbody>\n    </table>\n  </main>\n  <script src="{{ url_for(\'static\', filename=\'js/refunds_widget.js\') }}"></script>\n  <script src="{{ url_for(\'static\', filename=\'js/refunds.js\') }}"></script>\n</body>\n</html>\n', 'static/css/refunds.css': '.markbtn { border: 1px solid #d3d9e0; background: #fff; border-radius: 20px; padding: 7px 16px; cursor: pointer; margin: 18px 0 14px; }\n.b-store { background: #fde8e8; color: #b42318; }\n.b-keeta { background: #e3f6ea; color: #1b7a43; }\ntr.fresh { background: #fff8e6; }\n.new-badge { background: #d92d20; color: #fff; border-radius: 6px; padding: 1px 7px; font-size: 11px; margin-left: 8px; }\n.neg { color: #b42318; font-weight: bold; }\n.pos { color: #1b7a43; font-weight: bold; }\n.card.alert { border-left: 4px solid #d92d20; }\n', 'static/js/refunds.js': "(function () {\n  const $ = id => document.getElementById(id);\n  function el(tag, cls, text) {\n    const e = document.createElement(tag);\n    if (cls) e.className = cls;\n    if (text !== undefined) e.textContent = text;\n    return e;\n  }\n  const money = n => 'SAR ' + Number(n || 0).toFixed(2);\n  const sum = a => a.reduce((t, r) => t + (Number(r.amount) || 0), 0);\n  function getSeen() {\n    try { return new Set(JSON.parse(localStorage.getItem('seenRefunds') || '[]')); } catch (e) { return new Set(); }\n  }\n  let list = [], filter = 'all';\n\n  function card(label, value, sub, alert) {\n    const c = el('div', 'card' + (alert ? ' alert' : ''));\n    c.append(el('div', 'label', label), el('div', 'value', String(value)));\n    if (sub) c.appendChild(el('div', 'sub', sub));\n    return c;\n  }\n\n  function render() {\n    const seen = getSeen();\n    const fresh = list.filter(r => !seen.has(r.id));\n    const ref = list.filter(r => r.kind === 'Refund');\n    const comp = list.filter(r => r.kind === 'Compensation');\n\n    const cards = $('rf-cards'); cards.innerHTML = '';\n    cards.append(\n      card('Refunded to customers', money(sum(ref)), ref.length + ' refund(s)'),\n      card('Keeta compensation', money(sum(comp)), comp.length + ' item(s)'),\n      card('Store responsibility', list.filter(r => r.responsibility === 'Store').length, 'can be appealed'),\n      card('New (unseen)', fresh.length, fresh.length ? money(sum(fresh)) + ' in new' : '', fresh.length > 0)\n    );\n\n    const opts = [['all', 'All', list.length], ['refund', 'Refunds', ref.length], ['comp', 'Compensation', comp.length],\n                  ['store', 'Store', list.filter(r => r.responsibility === 'Store').length], ['new', 'New', fresh.length]];\n    const f = $('rf-filter'); f.innerHTML = '';\n    opts.forEach(([k, label, n]) => {\n      const b = el('button', k === filter ? 'active' : '', label + ' ' + n);\n      b.onclick = () => { filter = k; render(); };\n      f.appendChild(b);\n    });\n\n    let rows = list;\n    if (filter === 'refund') rows = ref;\n    if (filter === 'comp') rows = comp;\n    if (filter === 'store') rows = list.filter(r => r.responsibility === 'Store');\n    if (filter === 'new') rows = fresh;\n\n    $('rf-empty').style.display = list.length ? 'none' : 'block';\n    $('rf-mark').style.display = fresh.length ? 'inline-block' : 'none';\n    const body = $('rf-body'); body.innerHTML = '';\n    rows.forEach(r => {\n      const isNew = !seen.has(r.id);\n      const tr = el('tr', isNew ? 'fresh' : '');\n      const c1 = el('td'); c1.appendChild(el('strong', '', '#' + r.order_no));\n      if (isNew) c1.appendChild(el('span', 'new-badge', 'NEW'));\n      const c3 = el('td', '', r.item || '-'); if (r.note) c3.appendChild(el('div', 'muted', r.note));\n      const c5 = el('td'); c5.appendChild(el('span', 'badge ' + (r.responsibility === 'Store' ? 'b-store' : 'b-keeta'), r.responsibility || '-'));\n      if (r.can_appeal && r.appeal_by) c5.appendChild(el('div', 'muted', 'appeal before ' + r.appeal_by));\n      const amt = el('td', 'r ' + (r.kind === 'Compensation' ? 'pos' : 'neg'),\n                     (r.kind === 'Compensation' ? '+' : '-') + money(r.amount));\n      tr.append(c1, el('td', '', r.branch), c3, el('td', '', r.reason), c5, el('td', '', r.time), amt);\n      body.appendChild(tr);\n    });\n  }\n\n  $('rf-mark').onclick = () => {\n    const s = getSeen(); list.forEach(r => s.add(r.id));\n    try { localStorage.setItem('seenRefunds', JSON.stringify([...s])); } catch (e) {}\n    window.dispatchEvent(new Event('refunds-seen'));\n    render();\n  };\n  window.addEventListener('refunds-seen', render);\n  async function load() {\n    try {\n      const r = await (await fetch('/api/refunds')).json();\n      if (Array.isArray(r)) { list = r; render(); }\n    } catch (e) { console.error('refunds load failed', e); }\n  }\n  load(); setInterval(load, 30000);\n})();\n", 'static/js/refunds_widget.js': '(function () {\n  if (window.__refundsWidget) return;\n  window.__refundsWidget = true;\n  const KEY = \'seenRefunds\';\n  const money = n => \'SAR \' + Number(n || 0).toFixed(2);\n  function getSeen() {\n    try { const v = localStorage.getItem(KEY); return v === null ? null : new Set(JSON.parse(v)); }\n    catch (e) { return new Set(); }\n  }\n  function setSeen(s) {\n    try { localStorage.setItem(KEY, JSON.stringify([...s])); } catch (e) {}\n    window.dispatchEvent(new Event(\'refunds-seen\'));\n  }\n\n  const css = document.createElement(\'style\');\n  css.textContent =\n    \'#rfw-pill{position:fixed;right:18px;bottom:18px;z-index:9999;background:#14213d;color:#fff;text-decoration:none;\' +\n    \'padding:10px 16px;border-radius:24px;font:14px Arial,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.25);display:flex;gap:10px;align-items:center}\' +\n    \'#rfw-pill.alert{background:#b42318}\' +\n    \'#rfw-count{background:#fff;color:#b42318;border-radius:10px;padding:1px 8px;font-weight:bold;font-size:12px}\' +\n    \'#rfw-toasts{position:fixed;top:16px;right:16px;z-index:9999;display:flex;flex-direction:column;gap:8px}\' +\n    \'.rfw-toast{background:#14213d;color:#fff;padding:12px 18px;border-radius:10px;font:14px Arial,sans-serif;\' +\n    \'border-left:5px solid #fca311;box-shadow:0 4px 14px rgba(0,0,0,.25)}\';\n  document.head.appendChild(css);\n\n  const pill = document.createElement(\'a\');\n  pill.id = \'rfw-pill\'; pill.href = \'/refunds\';\n  const label = document.createElement(\'span\');\n  const count = document.createElement(\'span\'); count.id = \'rfw-count\';\n  pill.append(document.createTextNode(\'🔔 \'), label, count);\n  const toasts = document.createElement(\'div\'); toasts.id = \'rfw-toasts\';\n  document.body.append(pill, toasts);\n\n  function toast(msg) {\n    const d = document.createElement(\'div\'); d.className = \'rfw-toast\'; d.textContent = msg;\n    toasts.appendChild(d); setTimeout(() => d.remove(), 9000);\n  }\n\n  let list = [], known = null;\n  function paint() {\n    const seen = getSeen() || new Set();\n    const fresh = list.filter(r => !seen.has(r.id)).length;\n    const total = list.filter(r => r.kind === \'Refund\').reduce((t, r) => t + (Number(r.amount) || 0), 0);\n    label.textContent = \'Refunds \' + money(total);\n    count.textContent = fresh + \' new\';\n    count.style.display = fresh ? \'inline-block\' : \'none\';\n    pill.classList.toggle(\'alert\', fresh > 0);\n  }\n  async function poll() {\n    let r;\n    try { r = await (await fetch(\'/api/refunds\')).json(); } catch (e) { return; }\n    if (!Array.isArray(r)) return;\n    list = r;\n    if (getSeen() === null) setSeen(new Set(list.map(x => x.id)));   // first run: existing refunds are not "new"\n    if (known !== null) {\n      list.filter(x => !known.has(x.id)).forEach(x =>\n        toast(\'New \' + String(x.kind).toLowerCase() + \': order #\' + x.order_no + \' · \' + money(x.amount) + \' · \' + x.branch));\n    }\n    known = new Set(list.map(x => x.id));\n    paint();\n  }\n  window.addEventListener(\'refunds-seen\', paint);\n  window.addEventListener(\'storage\', paint);\n  poll(); setInterval(poll, 30000);\n})();\n'}

def rd(p):
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None

def wr(p, s):
    d = os.path.dirname(p)
    if d: os.makedirs(d, exist_ok=True)
    open(p, "w", encoding="utf-8").write(s)

# ---- backup everything we touch ----
stamp = time.strftime("%Y%m%d-%H%M%S")
bdir = "backup_before_refunds_" + stamp
touched = ["app.py", "keeta_collector.py", "templates/hub.html", "templates/index.html",
           "static/css/hub.css", "static/js/hub.js", "static/js/dashboard.js"]
for p in touched:
    if os.path.exists(p):
        os.makedirs(os.path.join(bdir, os.path.dirname(p)), exist_ok=True)
        shutil.copy2(p, os.path.join(bdir, p))
print("Backup of your files saved in", bdir)

# ---- 1. remove the old refund patches ----
def clean(p, subs):
    s = rd(p)
    if s is None: return
    o = s
    for pat, rep in subs:
        s = re.sub(pat, rep, s, flags=re.S)
    if s != o:
        wr(p, s); print("  cleaned", p)

clean("app.py", [
    (r"\nREFUNDS_FILE = .*?(?=if __name__ == [\"']__main__[\"']:)", "\n"),
    (r"\nfrom refunds import bp as refunds_bp\napp\.register_blueprint\(refunds_bp\)\n", "\n"),
    (r"\n# REFUNDS_PATCHED\n", "\n"),
])
SINGLE = "REFUNDS (single-file)" in (rd("keeta_collector.py") or "")
if SINGLE:
    print("  keeta_collector.py already has refunds built in - leaving it unchanged")
if not SINGLE: clean("keeta_collector.py", [
    (r"\n?def parse_refunds\(lines\):.*?(?=def collect_sections\(page\):)", ""),
    (r"last_sections, fails, last_refunds = 0, 0, 0", "last_sections, fails = 0, 0"),
    (r"        if time\.time\(\) - last_refunds > 300:\n.*?last_refunds = time\.time\(\)\n", ""),
    (r"import refunds_collector\n", ""),
    (r"\n# REFUNDS_PATCHED\n", "\n"),
])
clean("templates/hub.html", [
    (r'\n      <a href="#refunds" data-view="refunds">.*?</a>', ""),
    (r'<button id="bell".*?</button>\n\s*', ""),
    (r'<section id="view-refunds".*?</section>\n\n    ', ""),
    (r'<div id="toasts"></div>\n  ', ""),
    (r"\n<!-- REFUNDS_PATCHED -->\n", "\n"),
])
clean("static/css/hub.css", [
    (r"\n\.bell \{.*?(?=\n/\* REFUNDS_PATCHED \*/)", ""),
    (r"\n/\* REFUNDS_PATCHED \*/\n", "\n"),
])
clean("static/js/hub.js", [
    (r"reports: 'Reports', refunds: 'Refunds' \};", "reports: 'Reports' };"),
    (r"\n  if \(view === 'refunds'\) renderRefunds\(\);", ""),
    (r"\n  await loadRefunds\(\);\n  if \(view === 'home'\) renderHome\(\);", ""),
    (r"\n  await loadRefunds\(\);", ""),
    (r"\n  setTimeout\(addRefundCards, 0\);", ""),
    (r"  drawRefundsReport\(box\);\n", ""),
    (r"// ---------- Refunds \+ notifications ----------.*?(?=// ---------- shell ----------)", ""),
    (r"\n// ---------- Refunds on Home ----------.*?(?=\n/\* DASH_REFUNDS_PATCHED \*/)", ""),
    (r"\n/\* (?:REFUNDS|DASH_REFUNDS|REPORTS_REFUNDS)_PATCHED \*/\n?", "\n"),
])
clean("static/js/dashboard.js", [
    (r"\n    drawRefundsOld\(\);", ""),
    (r"\n// ---------- Refunds on the original dashboard ----------.*?(?=\n/\* DASH_REFUNDS_PATCHED \*/)", ""),
    (r"\n/\* DASH_REFUNDS_PATCHED \*/\n?", "\n"),
])

# old patches must be gone before the new blueprint registers /api/refunds
if "api/refunds" in (rd("app.py") or ""):
    sys.exit("app.py still contains old refund routes. Restore it from " + bdir + " and tell me.")

# ---- 2. write the new files ----
for p, content in FILES.items():
    wr(p, content); print("  wrote", p)

# ---- 3. hooks (one line each) ----
def hook(p, old, new, check):
    s = rd(p)
    if s is None:
        print("  skipped", p, "(not found)"); return
    if check in s:
        print("  already hooked", p); return
    if old not in s:
        print("  NOT FOUND in", p, "->", old[:60], "  (tell me)"); return
    wr(p, s.replace(old, new, 1)); print("  hooked", p)

hook("app.py", 'if __name__ == "__main__":',
     'from refunds import bp as refunds_bp\napp.register_blueprint(refunds_bp)\n\nif __name__ == "__main__":',
     "register_blueprint(refunds_bp)")
if not SINGLE: hook("keeta_collector.py", "import os, re, time, requests\n",
     "import os, re, time, requests\nimport refunds_collector\n", "import refunds_collector")
if not SINGLE: hook("keeta_collector.py", "last_sections, fails = 0, 0",
     "last_sections, fails, last_refunds = 0, 0, 0", "last_refunds = 0")
if not SINGLE: hook("keeta_collector.py", "        if time.time() - last_sections > SECTION_EVERY:",
     "        if time.time() - last_refunds > 300:\n"
     "            try:\n"
     "                refunds_collector.collect(page, open_section, best_lines, save_debug, post)\n"
     "            except Exception as e:\n"
     "                print('refunds error:', str(e).splitlines()[0])\n"
     "            last_refunds = time.time()\n"
     "        if time.time() - last_sections > SECTION_EVERY:",
     "refunds_collector.collect(")
hook("templates/hub.html", '<a href="#orders" data-view="orders">Orders</a>',
     '<a href="#orders" data-view="orders">Orders</a>\n      <a href="/refunds">Refunds</a>', 'href="/refunds"')
WIDGET = '<script src="/static/js/refunds_widget.js"></script>\n'
for page in ("templates/hub.html", "templates/index.html"):
    hook(page, "</body>", WIDGET + "</body>", "refunds_widget.js")

