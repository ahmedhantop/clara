// Report center, Profit, Clients, Order monitor, Order photos. Reads window.hubData (set by hub.js).
import { db, auth } from "./firebase-config.js";
import { doc, setDoc, getDoc, getDocs, collection, serverTimestamp }
  from "https://www.gstatic.com/firebasejs/10.14.0/firebase-firestore.js";

const $ = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined) e.textContent = x; return e; };
const fmt = (n, d = 0) => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const sar = n => fmt(n) + ' ر.س';
const APPN = { keeta: ['كيتا', '#f5c451'], hungerstation: ['هنقرستيشن', '#ff7a14'], jahez: ['جاهز', '#ef4358'], ninja: ['نينجا', '#8564e8'] };
const D = () => window.hubData || { orders: [], refunds: [], userDocs: [], branchDocs: [], isAdmin: false };
const pid = o => o.portalId || String(o.store || '').toLowerCase();
const DAY = 864e5, LATE_MIN = 20;
const F = { client: 'all', period: '7', app: 'all' };

function startOf(p) {
  const n = new Date(), d = new Date(n.getFullYear(), n.getMonth(), n.getDate()).getTime();
  return p === '1' ? d : p === '7' ? d - 6 * DAY : p === '30' ? d - 29 * DAY : 0;
}
function tsOf(o) { if (o.__ts === undefined) o.__ts = D().parseOrderTime(o.when); return o.__ts; }
function pick(list, period = F.period) {
  const s = startOf(period);
  return list.filter(o => (F.client === 'all' || pid(o) === F.client) &&
    (F.app === 'all' || String(o.store || '').toLowerCase() === F.app) &&
    (!s || tsOf(o) === null || tsOf(o) >= s));
}

// ---------- building blocks ----------
function head(box, title, sub, again) {
  const h = $('div', 'ex-head'), l = $('div'), t = $('div', 'ex-tools');
  l.append($('h2', '', title), $('p', '', sub));
  const rf = $('button', 'ex-btn', 'تحديث'); rf.onclick = again;
  t.append($('span', 'ex-badge', 'بيانات حية'), rf);
  h.append(l, t); box.appendChild(h);
}
function filters(box, again) {
  const H = D(), f = $('div', 'ex-filters');
  const clients = [...new Set(H.orders.map(pid))].sort();
  const sel = (label, opts, val, on) => {
    const w = $('label'); w.append($('span', '', label));
    const s = document.createElement('select');
    opts.forEach(([k, t]) => s.appendChild(new Option(t, k))); s.value = val;
    s.onchange = () => { on(s.value); again(); };
    w.append(s); return w;
  };
  f.append(sel('العميل', [['all', 'جميع العملاء'], ...clients.map(c => [c, c])], F.client, v => F.client = v),
           sel('الفترة', [['1', 'اليوم'], ['7', '7 أيام'], ['30', '30 يوماً'], ['0', 'الكل']], F.period, v => F.period = v),
           sel('التطبيق', [['all', 'الكل'], ...Object.entries(APPN).map(([k, v]) => [k, v[0]])], F.app, v => F.app = v));
  f.append($('div', 'note', 'الفلاتر تطبق على جميع المؤشرات'));
  box.appendChild(f);
}
function kpi(t, v, s, c, sc) {
  const k = $('div', 'ex-kpi'); k.style.setProperty('--c', c); if (sc) k.style.setProperty('--s', sc);
  k.append($('div', 't', t), $('div', 'v', v), $('div', 's', s)); return k;
}
function card(title, sub) {
  const c = $('div', 'ex-card'), h = $('div', 'ex-card-h'), b = $('div', 'ex-card-b');
  h.append($('h3', '', title)); if (sub) h.append($('p', '', sub)); c.append(h, b); return [c, b];
}
function table(parent, heads, rows) {
  const sc = $('div', 'ex-scroll'), t = $('table', 'ex-table'), tr = $('tr');
  heads.forEach(h => tr.appendChild($('th', '', h)));
  const th = $('thead'); th.appendChild(tr); t.appendChild(th);
  const tb = $('tbody');
  if (!rows.length) { const r = $('tr'), c = $('td', '', 'لا توجد بيانات لهذا الاختيار'); c.colSpan = heads.length; r.appendChild(c); tb.appendChild(r); }
  rows.forEach(r => {
    const x = $('tr');
    r.forEach(c => {
      if (c instanceof Node) { const td = $('td'); td.appendChild(c); x.appendChild(td); }
      else if (Array.isArray(c)) x.appendChild($('td', c[1], c[0]));
      else x.appendChild($('td', '', String(c)));
    });
    tb.appendChild(x);
  });
  t.appendChild(tb); sc.appendChild(t); parent.appendChild(sc);
}
function appCell(k) {
  const a = APPN[k] || [k, '#888'], s = $('span', 'app'), d = $('span', 'dot');
  d.style.setProperty('--c', a[1]); s.append(d, $('span', '', a[0])); return s;
}
const pill = (t, c) => $('span', 'ex-pill ' + c, t);

// ---------- finance numbers ----------
function financeByApp(list) {
  const H = D(), m = {};
  list.filter(o => H.group(o.status) !== 'cancelled').forEach(o => {
    const k = String(o.store || '').toLowerCase();
    const x = m[k] || (m[k] = { n: 0, sales: 0, comm: 0, deliv: 0, bank: 0, transfer: 0, cost: 0, fin: 0 });
    const f = H.orderMoney(o);
    x.n++; x.sales += f.amount; x.comm += f.commission; x.deliv += f.delivery; x.bank += f.payment;
    if (f.earn > 0) { x.fin++; x.transfer += f.earn; x.cost += f.cost; }
  });
  return m;
}
const APP_ORDER = ['keeta', 'hungerstation', 'jahez', 'ninja'];
function financeRows(list) {
  const m = financeByApp(list);
  return APP_ORDER.filter(k => m[k]).map(k => [k, m[k]]);
}
function itemRows(list) {
  const H = D(), m = {};
  list.filter(o => H.group(o.status) !== 'cancelled').forEach(o => (o.items || []).forEach(it => {
    const q = H.qtyOf(it), key = `${o.store}|${it.name}`;
    const x = m[key] || (m[key] = { name: it.name, app: o.store, qty: 0, sales: 0, cost: 0, hasCost: false });
    x.qty += q; x.sales += q * (Number(it.price) || 0);
    const c = H.costForLine(o.store, it.name);
    if (c !== undefined) { x.cost += c * q; x.hasCost = true; }
  }));
  return Object.values(m).sort((a, b) => b.sales - a.sales);
}

// ---------- Profit & accounts ----------
function renderProfit(box) {
  box.innerHTML = '';
  const again = () => renderProfit(box);
  head(box, 'الحسابات والأرباح', 'حساب آلي من الطلبات والتسويات وتكلفة الأصناف', again);
  filters(box, again);
  const list = pick(D().orders), rows = financeRows(list);
  const T = rows.reduce((t, [, x]) => { for (const k in x) t[k] = (t[k] || 0) + x[k]; return t; }, {});
  const k = $('div', 'ex-kpis');
  k.append(kpi('المبيعات', sar(T.sales), 'شامل الضريبة', '#38a8ff'),
           kpi('رسوم التطبيقات', sar((T.comm || 0) + (T.deliv || 0) + (T.bank || 0)), 'عمولة + توصيل + بنك', '#f4a342', '#ff7a93'),
           kpi('صافي التحويل', sar(T.transfer), 'بعد الاستقطاعات', '#3ddc97'),
           kpi('صافي الربح التقديري', sar((T.transfer || 0) - (T.cost || 0)), 'بعد Food Cost', '#3ddc97'));
  box.appendChild(k);
  const [c, b] = card('قائمة الربح حسب التطبيق', 'حساب آلي من الطلبات والتسويات وتكلفة الأصناف');
  b.style.padding = 0;
  table(b, ['التطبيق', 'المبيعات', 'العمولة', 'التوصيل', 'البنك', 'صافي التحويل', 'Food Cost', 'الربح'],
    rows.map(([a, x]) => [appCell(a), sar(x.sales), sar(x.comm), sar(x.deliv), sar(x.bank), sar(x.transfer), sar(x.cost), [sar(x.transfer - x.cost), 'good']]));
  box.appendChild(c);
  const missing = rows.reduce((t, [, x]) => t + (x.n - x.fin), 0);
  if (missing) box.appendChild($('p', 'ex-msg err', `${missing} طلب بلا تفاصيل تحويل (أرباح المنصة)، لذلك لم تدخل في صافي التحويل والربح.`));
}

// ---------- Order monitor ----------
function renderMonitor(box) {
  box.innerHTML = '';
  const again = () => renderMonitor(box), H = D();
  head(box, 'الطلبات', 'كل طلب يُفكك إلى أصنافه ويُسجل على الفرع والتطبيق', again);
  filters(box, again);
  const t0 = startOf('1'), now = Date.now();
  const today = pick(H.orders, '0').filter(o => tsOf(o) !== null && tsOf(o) >= t0);
  const yest = pick(H.orders, '0').filter(o => tsOf(o) !== null && tsOf(o) >= t0 - DAY && tsOf(o) < t0);
  const delta = yest.length ? (today.length - yest.length) / yest.length * 100 : null;
  const recent = pick(H.orders, '7');
  const live = recent.filter(o => H.group(o.status) === 'progress');
  const late = live.filter(o => tsOf(o) !== null && now - tsOf(o) > LATE_MIN * 60000);
  const valid = today.filter(o => H.group(o.status) !== 'cancelled');
  const avg = valid.length ? valid.reduce((t, o) => t + (Number(o.amount) || 0), 0) / valid.length : 0;
  const k = $('div', 'ex-kpis');
  k.append(kpi('طلبات اليوم', fmt(today.length), delta === null ? 'لا مقارنة' : `${delta >= 0 ? '↑' : '↓'} ${fmt(Math.abs(delta), 1)}% عن أمس`, '#38a8ff'),
           kpi('طلبات حية', fmt(live.length), `${late.length} تحتاج متابعة`, '#f4a342', '#ff7a93'),
           kpi('متوسط الطلب', fmt(avg, 2) + ' ر.س', 'طلبات اليوم', '#3ddc97'),
           kpi(`متأخرة > ${LATE_MIN} دقيقة`, fmt(late.length), 'قيد التنفيذ ولم تكتمل', '#ef4358', '#ff7a93'));
  box.appendChild(k);
  const [c, b] = card('مراقبة الطلبات والأصناف', 'أحدث 50 طلباً حسب الفلاتر');
  b.style.padding = 0;
  const st = { completed: ['مكتمل', 'ok'], progress: ['قيد التنفيذ', 'warn'], cancelled: ['ملغي', 'bad'] };
  const rows = pick(H.orders).sort((a, b2) => (tsOf(b2) || 0) - (tsOf(a) || 0)).slice(0, 50).map(o => {
    const g = H.group(o.status), its = o.items || [];
    return ['#' + String(o.id).slice(-6), appCell(String(o.store || '').toLowerCase()), H.restOf(o) || '-', H.branchOf(o) || '-',
      its.length ? its[0].name + (its.length > 1 ? ` +${its.length - 1}` : '') : '-', pill(st[g][0], st[g][1]), sar(o.amount)];
  });
  table(b, ['رقم الطلب', 'التطبيق', 'البراند', 'الفرع', 'الصنف', 'الحالة', 'القيمة'], rows);
  box.appendChild(c);
}

// ---------- Clients & permissions ----------
function renderClients(box) {
  box.innerHTML = '';
  const again = () => renderClients(box), H = D();
  head(box, 'العملاء والصلاحيات', 'حسابات المنصات والفروع والمستخدمون المرتبطون بها', again);
  if (!H.isAdmin) { box.appendChild($('p', 'ex-msg err', 'هذه الصفحة للمدير فقط.')); return; }
  filters(box, again);
  const q = $('input', 'ex-search'); q.placeholder = 'ابحث عن عميل أو مستخدم';
  const add = $('button', 'ex-btn primary', '+ إضافة عميل'); add.onclick = () => { location.hash = '#connect'; };
  const top = $('div', 'ex-row'); top.append(add, q); q.style.flex = '1'; q.style.marginBottom = '0'; box.appendChild(top);
  const ids = new Set([...H.branchDocs.map(b => b.portalId), ...H.orders.map(pid), ...H.userDocs.map(u => u.portalId)].filter(Boolean));
  const list = pick(H.orders), recent = pick(H.orders, '7');
  const accounts = [...ids].sort().map(id => {
    const br = H.branchDocs.filter(b => b.portalId === id && b.storeId !== 'unassigned');
    const mine = list.filter(o => pid(o) === id), valid = mine.filter(o => H.group(o.status) !== 'cancelled');
    const plat = (br[0] && br[0].platform) || (mine[0] && String(mine[0].store).toLowerCase()) || id.split('_')[0];
    return { id, plat, users: H.userDocs.filter(u => u.portalId === id), branches: br.length, n: mine.length,
      sales: valid.reduce((t, o) => t + (Number(o.amount) || 0), 0),
      refunds: H.refunds.filter(r => pid(r) === id).reduce((t, r) => t + (Number(r.refund_amount) || 0), 0),
      active: recent.some(o => pid(o) === id) };
  });
  const k = $('div', 'ex-kpis');
  k.append(kpi('حسابات المنصات', fmt(accounts.length), 'عملاء مرتبطون', '#38a8ff'),
           kpi('الحسابات النشطة', fmt(accounts.filter(a => a.active).length), 'طلبات خلال 7 أيام', '#3ddc97'),
           kpi('الفروع المرتبطة', fmt(accounts.reduce((t, a) => t + a.branches, 0)), 'من قائمة فروع المنصات', '#8564e8'),
           kpi('المستخدمون', fmt(H.userDocs.length), 'بصلاحيات مستقلة', '#f4a342', '#ff7a93'));
  box.appendChild(k);
  const [c, b] = card('الحسابات والعملاء', 'كل حساب منصة له فروعه ومستخدموه');
  b.style.padding = 0; box.appendChild(c);
  const [c2, b2] = card('نموذج الصلاحيات', 'المستخدم يرى فقط الحساب والفروع المحددة له');
  b2.style.padding = 0; box.appendChild(c2);
  const draw = () => {
    const t = q.value.trim().toLowerCase();
    b.innerHTML = ''; b2.innerHTML = '';
    table(b, ['الحساب', 'التطبيق', 'المستخدمون', 'الفروع', 'الطلبات', 'المبيعات', 'الاسترداد', 'الحالة'],
      accounts.filter(a => !t || a.id.toLowerCase().includes(t) || a.users.some(u => String(u.email).toLowerCase().includes(t)))
        .map(a => [a.id, appCell(a.plat), a.users.map(u => u.email).join('، ') || '-', fmt(a.branches), fmt(a.n), sar(a.sales), sar(a.refunds),
                   pill(a.active ? 'نشط' : 'بلا نشاط', a.active ? 'ok' : 'warn')]));
    table(b2, ['المستخدم', 'التطبيق', 'الحساب', 'الفروع'],
      H.userDocs.filter(u => !t || String(u.email).toLowerCase().includes(t))
        .map(u => [u.email || '-', appCell(String(u.platform || u.portal || '')), u.portalId || '-',
                   u.allBranches === false ? `${(u.branchIds || []).length} فرع` : 'كل الفروع']));
  };
  q.oninput = draw; draw();
}

// ---------- exports ----------
const dl = (name, blob) => { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); };
function csv(name, heads, rows) {
  const q = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';
  dl(name + '.csv', new Blob(['\ufeff' + [heads, ...rows].map(r => r.map(q).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' }));
}
async function xlsx(name, sheets) {
  if (!window.XLSX) {
    try { await new Promise((res, rej) => { const s = document.createElement('script');
      s.src = 'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js'; s.onload = res; s.onerror = rej; document.head.appendChild(s); }); }
    catch (e) { alert('تعذر تحميل مكتبة Excel. تحقق من الاتصال.'); return; }
  }
  const wb = XLSX.utils.book_new();
  sheets.forEach(([n, h, r]) => XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([h, ...r]), n));
  XLSX.writeFile(wb, name + '.xlsx');
}
function printDoc(title, blocks) {
  const w = window.open('', '_blank');
  if (!w) { alert('اسمح بالنوافذ المنبثقة ثم أعد المحاولة'); return; }
  const esc = s => String(s ?? '').replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  w.document.write(`<html dir="rtl"><head><meta charset="utf-8"><title>${esc(title)}</title><style>body{font-family:Tahoma,Arial,sans-serif;padding:20px}
table{border-collapse:collapse;width:100%;font-size:12px;margin:10px 0 24px}th,td{border:1px solid #ccc;padding:6px 8px;text-align:start}th{background:#eee}</style></head>
<body><h2>${esc(title)}</h2>${blocks.map(b => `<h3>${esc(b.title)}</h3><table><thead><tr>${b.heads.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${b.rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`).join('')}</body></html>`);
  w.document.close(); w.focus(); setTimeout(() => w.print(), 400);
}

// ---------- Report center ----------
const FIN_HEADS = ['التطبيق', 'الطلبات', 'المبيعات', 'العمولة', 'التوصيل', 'البنك', 'صافي التحويل', 'Food Cost', 'الربح'];
const finData = list => financeRows(list).map(([a, x]) => [(APPN[a] || [a])[0], x.n, +x.sales.toFixed(2), +x.comm.toFixed(2), +x.deliv.toFixed(2),
  +x.bank.toFixed(2), +x.transfer.toFixed(2), +x.cost.toFixed(2), +(x.transfer - x.cost).toFixed(2)]);
const itemData = list => itemRows(list).map(x => [x.name, (APPN[String(x.app).toLowerCase()] || [x.app])[0], x.qty, +x.sales.toFixed(2),
  x.hasCost ? +x.cost.toFixed(2) : '', x.hasCost ? +(x.sales - x.cost).toFixed(2) : '']);
const ITEM_HEADS = ['الصنف', 'التطبيق', 'الكمية', 'المبيعات', 'التكلفة', 'الربح'];
const SCHEDS = [{ id: 'daily', title: 'ملخص يومي للإدارة', meta: 'كل يوم · 08:00 صباحاً · PDF' },
                { id: 'weekly', title: 'تسوية الحسابات الأسبوعية', meta: 'كل أحد · Excel + PDF' }];
const ICON = '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></svg>';

async function renderRep(box) {
  box.innerHTML = '';
  const again = () => renderRep(box);
  head(box, 'التقارير', 'تنزيل وطباعة التقارير حسب الفلاتر المختارة', again);
  filters(box, again);
  const list = pick(D().orders), when = new Date().toISOString().slice(0, 10);
  const g = $('div', 'ex-reps');
  const rep = (title, sub, label, fn) => {
    const c = $('div', 'ex-rep'); c.innerHTML = ICON;
    const a = $('a', '', label); a.onclick = fn; c.append($('h4', '', title), $('p', '', sub), a); g.appendChild(c);
  };
  rep('التقرير المالي Excel', 'المبيعات والاستقطاعات والمحوّلات والربح', 'تنزيل التقرير',
      () => xlsx('financial-' + when, [['المالي', FIN_HEADS, finData(list)]]));
  rep('التقرير التنفيذي PDF', 'مؤشرات الأداء والمخططات والتحليل', 'طباعة / حفظ PDF',
      () => printDoc('التقرير التنفيذي ' + when, [{ title: 'الأداء المالي حسب التطبيق', heads: FIN_HEADS, rows: finData(list) }]));
  rep('تقرير الأصناف', 'الكمية والمبيعات والتكلفة والربحية', 'تنزيل التقرير',
      () => csv('items-' + when, ITEM_HEADS, itemData(list)));
  rep('مقارنة التطبيقات', 'الحصة ومتوسط الطلب والرسوم', 'طباعة / حفظ PDF', () => {
    const fr = financeRows(list), tot = fr.reduce((t, [, x]) => t + x.sales, 0) || 1;
    printDoc('مقارنة التطبيقات ' + when, [{ title: 'التطبيقات', heads: ['التطبيق', 'الحصة %', 'الطلبات', 'المبيعات', 'متوسط الطلب', 'الرسوم'],
      rows: fr.map(([a, x]) => [(APPN[a] || [a])[0], (x.sales / tot * 100).toFixed(1), x.n, x.sales.toFixed(2), (x.n ? x.sales / x.n : 0).toFixed(2), (x.comm + x.deliv + x.bank).toFixed(2)]) }]);
  });
  box.appendChild(g);

  const [c, b] = card('جدولة التقارير', 'إرسال يومي أو أسبوعي أو شهري');
  b.style.padding = 0; box.appendChild(c);
  let saved = {};
  try { (await getDocs(collection(db, 'report_schedules'))).forEach(d => { saved[d.id] = d.data(); }); } catch (e) { /* admin only */ }
  SCHEDS.forEach(s => {
    const st = saved[s.id] || {}, on = !!st.enabled, row = $('div', 'ex-sched'), l = $('div');
    l.append($('b', '', s.title), $('small', '', st.meta || s.meta));
    const act = $('div', 'ex-tools');
    const tg = $('button', 'ex-btn', on ? 'مفعّل' : 'متوقف'); tg.style.color = on ? '#3ddc97' : '#8b98b3';
    tg.onclick = async () => { try { await setDoc(doc(db, 'report_schedules', s.id), { enabled: !on, meta: st.meta || s.meta, title: s.title }, { merge: true }); renderRep(box); }
                               catch (e) { alert('للمدير فقط'); } };
    const ed = $('button', 'ex-btn', 'تعديل');
    ed.onclick = async () => { const m = prompt('وصف الجدولة', st.meta || s.meta); if (m) { try { await setDoc(doc(db, 'report_schedules', s.id), { meta: m, enabled: on, title: s.title }, { merge: true }); renderRep(box); } catch (e) { alert('للمدير فقط'); } } };
    act.append(tg, ed); row.append(l, act); b.appendChild(row);
  });
  b.appendChild($('p', 'ex-msg err', 'الجدولة تحفظ الإعداد فقط؛ الإرسال التلقائي يحتاج مهمة مجدولة على الخادم.'));
}

// ---------- Order photos ----------
const P = { digits: '', matches: [], sel: null, img: null, existing: null, msg: '', err: false };
const proofId = o => `${pid(o)}_${o.id}`.replace(/[\/\s]+/g, '_');
function shrink(file, max = 1000) {
  return new Promise((res, rej) => {
    const img = new Image(), url = URL.createObjectURL(file);
    img.onload = () => {
      const r = Math.min(1, max / Math.max(img.width, img.height)), c = document.createElement('canvas');
      c.width = Math.round(img.width * r); c.height = Math.round(img.height * r);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
      let q = .75, d = c.toDataURL('image/jpeg', q);
      while (d.length > 700000 && q > .3) { q -= .1; d = c.toDataURL('image/jpeg', q); }
      res(d);
    };
    img.onerror = rej; img.src = url;
  });
}
function renderProof(box) {
  if (box.dataset.built) return;
  box.dataset.built = '1';
  const reset = () => { Object.assign(P, { digits: '', matches: [], sel: null, img: null, existing: null, msg: '', err: false }); box.dataset.built = ''; box.innerHTML = ''; renderProof(box); };
  head(box, 'تصوير الطلبات', 'توثيق الطلب خلال ثوانٍ', reset);
  filters(box, () => {});
  const H = D();
  const top = $('div', 'ex-card'), tb = $('div', 'ex-card-b'); top.appendChild(tb);
  tb.append($('p', '', 'يدخل العامل آخر 4 أرقام؛ يحدد النظام الطلب والفرع والتطبيق ثم تُلتقط الصورة وتُحفظ مع السجل.'));
  const row = $('div', 'ex-row'), inp = $('input', 'ex-digits'); inp.maxLength = 4; inp.inputMode = 'numeric'; inp.placeholder = '0000'; inp.value = P.digits;
  const go = $('button', 'ex-btn primary', 'البحث عن الطلب');
  row.append(inp, go); tb.appendChild(row);
  const res = $('div'); tb.appendChild(res); box.appendChild(top);
  const grid = $('div', 'ex-grid'), [cc, cb] = card('التقاط وحفظ الإثبات'), [oc, ob] = card('الطلب المطابق');
  grid.append(oc, cc); box.appendChild(grid);
  const sayMsg = () => { const m = $('div', 'ex-msg' + (P.err ? ' err' : ''), P.msg); return m; };

  const drawOrder = () => {
    ob.innerHTML = '';
    if (!P.matches.length) { ob.appendChild($('p', '', 'ابحث برقم الطلب لعرض النتيجة.')); return; }
    P.matches.forEach(o => {
      const d = $('div', 'ex-pick' + (P.sel === o ? ' on' : ''));
      d.append(appCell(String(o.store || '').toLowerCase()),
        $('span', '', `#${o.id} · ${H.restOf(o) || ''} · ${H.branchOf(o) || '-'} · ${sar(o.amount)} · ${o.status || ''}`));
      d.onclick = async () => { P.sel = o; P.img = null; P.existing = null; try { const s = await getDoc(doc(db, 'order_proofs', proofId(o))); P.existing = s.exists() ? s.data() : null; } catch (e) {} drawAll(); };
      ob.appendChild(d);
    });
  };
  const drawCap = () => {
    cb.innerHTML = '';
    if (!P.sel) { cb.appendChild($('p', '', 'اختر الطلب أولاً.')); return; }
    if (P.existing && P.existing.image && !P.img) {
      cb.append($('p', 'ex-msg', `يوجد إثبات محفوظ (${P.existing.capturedBy || ''}). يمكنك استبداله.`));
      const im = $('img', 'ex-photo'); im.src = P.existing.image; cb.appendChild(im);
    }
    const f = document.createElement('input'); f.type = 'file'; f.accept = 'image/*'; f.setAttribute('capture', 'environment');
    f.onchange = async () => { if (!f.files[0]) return; try { P.img = await shrink(f.files[0]); P.msg = ''; } catch (e) { P.msg = 'تعذر قراءة الصورة'; P.err = true; } drawCap(); };
    cb.appendChild(f);
    if (P.img) {
      const im = $('img', 'ex-photo'); im.src = P.img; cb.appendChild(im);
      const sv = $('button', 'ex-btn primary', 'حفظ الإثبات'); sv.style.marginTop = '12px';
      sv.onclick = async () => {
        sv.disabled = true;
        try {
          await setDoc(doc(db, 'order_proofs', proofId(P.sel)), { orderId: String(P.sel.id), portalId: pid(P.sel), branchId: P.sel.branchId || '',
            store: P.sel.store || '', branch: H.branchOf(P.sel) || '', image: P.img, capturedAt: serverTimestamp(),
            capturedBy: auth.currentUser ? auth.currentUser.email : '' });
          P.existing = { image: P.img, capturedBy: auth.currentUser && auth.currentUser.email }; P.img = null; P.msg = 'تم حفظ الإثبات'; P.err = false;
        } catch (e) { P.msg = 'تعذر الحفظ: ' + (e.code || e.message); P.err = true; }
        drawCap();
      };
      cb.appendChild(sv);
    }
    cb.appendChild(sayMsg());
  };
  const drawAll = () => { drawOrder(); drawCap(); };
  const search = () => {
    P.digits = inp.value.replace(/\D/g, '').slice(-4);
    if (P.digits.length !== 4) { P.msg = 'أدخل 4 أرقام'; P.err = true; res.innerHTML = ''; res.appendChild(sayMsg()); return; }
    P.matches = pick(D().orders).filter(o => String(o.id).endsWith(P.digits)).sort((a, b) => (tsOf(b) || 0) - (tsOf(a) || 0)).slice(0, 8);
    P.sel = P.matches.length === 1 ? P.matches[0] : null; P.img = null; P.existing = null;
    P.msg = P.matches.length ? (P.matches.length > 1 ? 'عدة طلبات تطابق الأرقام، اختر الصحيح' : '') : 'لا يوجد طلب مطابق ضمن الفلاتر الحالية'; P.err = !P.matches.length;
    res.innerHTML = ''; res.appendChild(sayMsg());
    if (P.sel) getDoc(doc(db, 'order_proofs', proofId(P.sel))).then(s => { P.existing = s.exists() ? s.data() : null; drawCap(); }).catch(() => {});
    drawAll();
  };
  go.onclick = search; inp.onkeydown = e => { if (e.key === 'Enter') search(); };
  drawAll();
}

// ---------- register the screens ----------
const SCREENS = { repcenter: renderRep, profit: renderProfit, clients: renderClients, monitor: renderMonitor, proof: renderProof };
const prev = window.renderExecView;
window.renderExecView = view => {
  if (prev) prev(view);
  const fn = SCREENS[view], box = document.getElementById('view-' + view);
  if (fn && box) fn(box);
};
