import { collection, collectionGroup, query, where, getDoc, onSnapshot, doc, setDoc, deleteDoc, serverTimestamp }
  from "https://www.gstatic.com/firebasejs/10.14.0/firebase-firestore.js";
  
import { initializeApp, deleteApp } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-app.js";
import { db, auth } from "./firebase-config.js";
import { getAuth, onAuthStateChanged, signInWithEmailAndPassword, signOut,
         createUserWithEmailAndPassword, deleteUser, sendPasswordResetEmail }
  from "https://www.gstatic.com/firebasejs/10.14.0/firebase-auth.js";

// ---------- language (English / العربية) ----------
// Everything is written in English in this file; when Arabic is chosen, every text on the page is shown
// through this dictionary (and the page turns right-to-left). Portal data (dish names, portal text) is
// left as it is.
const AR = {
    'Main price': 'السعر الأساسي',
    'products': 'منتجات الفروع',
    'Regist user':'انشاء مستخدم',
  'Item Sales': 'مبيعات الأصناف', 'Platform revenue': 'إيرادات المنصة', 'Net revenue': 'صافي الإيراد',
  'Real sales': 'المبيعات الفعلية', 'Total (GMV)': 'الإجمالي (GMV)', 'Promotions': 'العروض',
  'Discounts': 'الخصومات', 'Other offers': 'عروض أخرى', 'Vouchers': 'القسائم', 'Food cost': 'تكلفة الطعام',
  'All time': 'كل الفترات', '7 days': '7 أيام', 'This month': 'هذا الشهر',
  'Stores & branches review': 'مراجعة المتاجر والفروع', 'Export Excel': 'تصدير Excel',
  'Export CSV': 'تصدير CSV', 'Export PDF': 'تصدير PDF',
  'Restaurant Hub': 'مركز المطاعم', 'Home': 'الرئيسية', 'Orders': 'الطلبات', 'Refunds': 'المرتجعات',
  'Keeta data': 'بيانات كيتا', 'طط': 'القائمة', 'Reports': 'التقارير', 'Old dashboard': 'اللوحة القديمة',
  'All': 'الكل', 'Keeta': 'كيتا', 'HungerStation': 'هنقرستيشن', 'Jahez': 'جاهز', 'Ninja': 'نينجا',
  "Today's overview": 'نظرة عامة على اليوم', 'Portal figures': 'أرقام المنصات',
  'In progress': 'قيد التنفيذ', 'Completed': 'مكتملة', 'Cancelled': 'ملغاة', 'Status': 'الحالة', 'Order': 'الطلب',
  'Store': 'المتجر', 'Items': 'الأصناف', 'Total': 'الإجمالي', 'Portal': 'المنصة', 'Branch': 'الفرع',
  'Sales (SAR)': 'المبيعات (ر.س)', 'Food cost': 'تكلفة الطعام', 'Cost of one portion (SAR)': 'تكلفة الحصة الواحدة (ر.س)',
  'Save': 'حفظ', 'Saving…': 'جارٍ الحفظ…', 'Cancel': 'إلغاء', 'Remove cost': 'حذف التكلفة', 'Clear': 'مسح',
  'No matches.': 'لا توجد نتائج.', 'Enter a number of 0 or more.': 'أدخل رقمًا يساوي 0 أو أكثر.',
  'Enter the cost of one portion.': 'أدخل تكلفة الحصة الواحدة.',
  'Only Keeta data is collected so far. Select All or Keeta.': 'يتم جمع بيانات كيتا فقط حتى الآن. اختر الكل أو كيتا.',
  'Portal figures cover the whole portal, not only the chosen store / branch.': 'أرقام المنصة تخص المنصة كاملة، وليس المتجر أو الفرع المختار فقط.',
  'No orders.': 'لا توجد طلبات.', 'Order time': 'وقت الطلب', 'Refunded': 'مسترجع', 'Customer note: ': 'ملاحظة العميل: ',
  'No item details for this order.': 'لا توجد تفاصيل أصناف لهذا الطلب.', 'Refund orders': 'طلبات الاسترجاع',
  'Refunded (SAR)': 'المسترجع (ر.س)', 'Pending': 'قيد المراجعة', 'Approved': 'مقبول', 'Rejected': 'مرفوض',
  'Order total': 'إجمالي الطلب', 'Refund': 'الاسترجاع', 'Refund #': 'استرجاع #', 'Reason: ': 'السبب: ', 'Reason': 'السبب',
  'Text read from the portal': 'النص المقروء من المنصة', 'All text': 'كل النص',
  'No section data yet. The collector reads sections every 15 minutes.': 'لا توجد بيانات بعد. يقرأ الجامع الصفحات كل 15 دقيقة.',
  'No menu items for this store / branch.': 'لا توجد أصناف لهذا المتجر / الفرع.',
  'Item': 'الصنف', 'Category': 'التصنيف', 'Price': 'السعر', 'Order price': 'سعر الطلب', 'Promotion': 'العرض الترويجي',
  'Sold': 'المباع', 'Cost of sales': 'تكلفة المبيعات', 'Available': 'متاح', 'Off': 'متوقف', 'Other': 'أخرى', '+ Add': '+ إضافة',
  'Add the food cost of one portion': 'أضف تكلفة الحصة الواحدة', 'Change the food cost': 'تعديل تكلفة الطعام',
  'What one portion costs you to make (type it in)': 'كم تكلفك الحصة الواحدة (اكتبها)',
  'Portions sold in the collected orders (cancelled orders not counted)': 'الحصص المباعة في الطلبات المجمعة (بدون الملغاة)',
  'Food cost × Sold': 'تكلفة الطعام × المباع',
  'What the dish was sold for in the orders (lines without add-ons or sizes)': 'سعر بيع الصنف في الطلبات (بدون إضافات أو أحجام)',
  'Menu price − order price when they differ, else 0 (per portion)': 'سعر القائمة − سعر الطلب عند الاختلاف، وإلا 0 (لكل حصة)',
  'Promotions over all portions sold (menu price − order price)': 'العروض الترويجية لكل الحصص المباعة (سعر القائمة − سعر الطلب)',
  'Your numbers  ·  ': 'أرقامك  ·  ', 'No orders for this selection yet.': 'لا توجد طلبات لهذا الاختيار بعد.',
  'Average order (SAR)': 'متوسط الطلب (ر.س)', 'Refunds (SAR)': 'المرتجعات (ر.س)', 'Cost of sales (SAR)': 'تكلفة المبيعات (ر.س)',
  'Sales minus food cost (SAR)': 'المبيعات ناقص تكلفة الطعام (ر.س)', 'Top dishes': 'الأصناف الأكثر مبيعًا',
  'Portal pages': 'صفحات المنصة', 'Performance': 'الأداء', 'By store': 'حسب المتجر', 'By branch': 'حسب الفرع', 'Dish': 'الصنف',
  'No performance data yet. The collector reads it every 15 minutes.': 'لا توجد بيانات أداء بعد. يقرأها الجامع كل 15 دقيقة.',
  'No figures were read for this tab and period.': 'لم تُقرأ أرقام لهذا التبويب وهذه الفترة.',
  'Avg price': 'متوسط السعر', 'Exposure': 'الظهور', 'Conversion': 'التحويل', 'Add to cart': 'الإضافة للسلة', 'Volume': 'الحجم',
  'Business': 'الأعمال', 'Customers': 'العملاء', 'Promotions': 'العروض', 'Services': 'الخدمات',
  'Today': 'اليوم', 'Yesterday': 'أمس', 'Last 7 days': 'آخر 7 أيام', 'Last 30 days': 'آخر 30 يومًا', 'Current': 'الحالي',
  'My promotions': 'عروضي', 'Reviews': 'التقييمات', 'TOP programme': 'برنامج TOP', 'Store status': 'حالة المتجر',
  'All stores': 'كل المتاجر', 'All branches': 'كل الفروع', 'All portals': 'كل المنصات', 'Search stores': 'ابحث عن متجر',
  'Search branches': 'ابحث عن فرع', 'No store': 'بدون متجر', 'No branch': 'بدون فرع',
  'No stores in the collected data yet.': 'لا توجد متاجر في البيانات بعد.', 'No branches in the collected data yet.': 'لا توجد فروع في البيانات بعد.',
  'No portal figures yet for this selection.': 'لا توجد أرقام منصة لهذا الاختيار بعد.',
  'No refunds collected yet. The collector checks every 5 minutes.': 'لا توجد مرتجعات بعد. يتحقق الجامع كل 5 دقائق.',
  'No refunds in this tab.': 'لا توجد مرتجعات في هذا التبويب.', 'When': 'الوقت', 'Average': 'المتوسط',
  'all sold dishes have a food cost': 'كل الأصناف المباعة لها تكلفة طعام', 'excluding cancelled': 'بدون الملغاة', 'Recommended': 'مُوصى به', 'Bestseller': 'الأكثر مبيعًا', 'New': 'جديد', 'Popular': 'رائج',
  'Customer': 'العميل', 'Payment': 'الدفع', 'Close': 'إغلاق',
  // money cards on Home
  'Gross sales': 'قيمة المبيعات الإجمالية', 'Net sales': 'صافي المبيعات', 'Total commission': 'إجمالي العمولة',
  'Payment / OLP fees': 'رسوم الدفع / OLP', 'Payment / OLP fees with VAT': 'رسوم الدفع / OLP بضريبتها',
  'Delivery fees': 'رسوم التوصيل', 'Delivery fees with VAT': 'رسوم التوصيل بضريبتها',
  'Total commissions, fees & expenses': 'إجمالي العمولات / الرسوم والمصاريف',
  'Total commissions, fees & expenses with VAT': 'إجمالي العمولات / الرسوم والمصاريف بضريبتها',
  'Total promotions value': 'إجمالي قيمة العروض الترويجية',
  'gross sales − all fees with VAT': 'المبيعات الإجمالية − كل الرسوم بضريبتها', '× 1.15 (VAT 15%)': '× 1.15 (ضريبة 15٪)',
  'no fee details in the orders read yet': 'لا توجد تفاصيل رسوم في الطلبات المقروءة بعد',
  'no dish sold below its menu price yet': 'لم يُبع أي صنف بأقل من سعر القائمة بعد',
  'commission + payment/OLP + delivery': 'العمولة + الدفع/OLP + التوصيل',
  'est. earnings': 'الأرباح التقديرية', 'valid orders': 'الطلبات الصحيحة', 'open stores': 'المتاجر المفتوحة',
  'Food cost dialog': 'تكلفة الطعام', 'Language': 'اللغة', 'Select Language': 'اختر اللغة', 'Click to change the name': 'اضغط لتغيير الاسم',
  'Notifications': 'الإشعارات', 'No new notifications.': 'لا توجد إشعارات جديدة.', 'New order': 'طلب جديد',
  'Previous': 'السابق', 'Next': 'التالي', 'Pages': 'الصفحات', 'Rows per page': 'عدد السطور في الصفحة',
  'Products': 'المنتجات', 'Add-ons': 'الإضافات', 'Add-on': 'الإضافة', 'Group': 'المجموعة',
  'Loading products…': 'جارٍ تحميل المنتجات…', 'Loading add-ons…': 'جارٍ تحميل الإضافات…',
  'No products have been collected yet.': 'لم يتم جمع أي منتجات بعد.',
  'No products match these filters.': 'لا توجد منتجات تطابق هذه الفلاتر.',
  'Search by item name or category': 'ابحث باسم الصنف أو التصنيف', 'Restaurant': 'المطعم', 'All restaurants': 'كل المطاعم',
  'Search restaurants': 'ابحث عن مطعم', 'All categories': 'كل التصنيفات', 'Search categories': 'ابحث عن تصنيف', 'No categories yet.': 'لا توجد تصنيفات بعد.',
  'Price (SAR)': 'السعر (ر.س)', 'Lowest price': 'أقل سعر', 'Highest price': 'أعلى سعر', 'Min': 'من', 'Max': 'إلى', 'Discounted only': 'المخفّض فقط',
  'Default order': 'الترتيب الأصلي', 'Name: A to Z': 'الاسم: أبجديًا', 'Sort by': 'الترتيب', 'Delivery app': 'تطبيق التوصيل', 'Price: low to high': 'السعر: من الأقل للأعلى', 'Price: high to low': 'السعر: من الأعلى للأقل',
  'Clear all filters': 'مسح كل الفلاتر', 'Remove this filter': 'إزالة هذا الفلتر',
  'No add-ons have been collected for Ninja yet.': 'لم يتم جمع إضافات نينجا بعد.',
  'Could not load the products. Check your connection and permissions.': 'تعذّر تحميل المنتجات. تأكد من الاتصال والصلاحيات.',
  'Could not load the add-ons. Check your connection and permissions.': 'تعذّر تحميل الإضافات. تأكد من الاتصال والصلاحيات.',
  'Refund request': 'طلب استرجاع', 'Orders in progress': 'طلبات قيد التنفيذ', 'Refunds pending': 'مرتجعات قيد المراجعة',
};
const P_AR = n => AR[n] || n;
const AR_PATTERNS = [
  [/^SAR (-?[\d,]+(?:\.\d+)?)$/, m => `${m[1]} ر.س`],
  [/^All (\d+)$/, m => `الكل ${m[1]}`],
  // Products page
  [/^(\d+) products$/, m => `عدد المنتجات: ${m[1]}`],
  [/^(\d+) of (\d+) products$/, m => `${m[1]} من أصل ${m[2]} منتج`],
  [/^(\d+) branches chosen$/, m => `${m[1]} فروع مختارة`],
  [/^From ([\d.]+) SAR$/, m => `من ${m[1]} ر.س`],
  [/^Up to ([\d.]+) SAR$/, m => `حتى ${m[1]} ر.س`],
  [/^(\d+) to (\d+) of (\d+)$/, m => `${m[1]} إلى ${m[2]} من أصل ${m[3]}`],
  [/^(\d+) of (\d+) branches$/, m => `الفروع: ${m[1]} من ${m[2]}`],
  [/^Show (\d+) branch(?:es)?$/, m => `عرض ${m[1]} فرع`],
  [/^No products have been collected for (Keeta|HungerStation|Jahez|Ninja) yet\.$/, m => `لم يتم جمع منتجات ${P_AR(m[1])} بعد.`],
  [/^(\d+)% off$/, m => `خصم ${m[1]}٪`],
  [/^(Keeta|HungerStation|Jahez|Ninja): (.+)$/, m => `${P_AR(m[1])}: ${trAr(m[2])}`],
  [/^(Keeta|HungerStation|Jahez|Ninja) · (.+)$/, m => `${P_AR(m[1])} · ${trAr(m[2])}`],
  [/^no menu items yet\. The collector reads the menu every 15 minutes\.$/, () => 'لا توجد أصناف بعد. يقرأ الجامع القائمة كل 15 دقيقة.'],
  [/^updated (.+?)  ·  (\d+) figures?$/, m => `تحديث ${m[1]}  ·  ${m[2]} رقم`],
  [/^(.+)  ·  updated (.+)$/, m => `${m[1]}  ·  تحديث ${m[2]}`],
  [/^(\d+) orders, cancelled left out$/, m => `${m[1]} طلب، بدون الملغاة`],
  [/^from (\d+) of (\d+) orders with fee details$/, m => `من ${m[1]} من ${m[2]} طلب فيها تفاصيل الرسوم`],
  [/^menu price − order price, (\d+) order line\(s\)$/, m => `سعر القائمة − سعر الطلب، ${m[1]} سطر`],
  [/^commission \+ payment\/OLP \+ delivery \+ other fees \((.+)\)$/, m => `العمولة + الدفع/OLP + التوصيل + رسوم أخرى (${trAr(m[1])})`],
  [/^(\d+) sold item\(s\) have no food cost yet$/, m => `${m[1]} صنف مباع بدون تكلفة طعام`],
  [/^(\d+) sold dish\(es\) have no food cost yet$/, m => `${m[1]} صنف مباع بدون تكلفة طعام`],
  [/^(\d+) refund\(s\)$/, m => `${m[1]} مرتجع`],
  [/^(\d+) item\(s\)$/, m => `${m[1]} صنف`],
  [/^busy (\d+) · closed (\d+)$/, m => `مشغول ${m[1]} · مغلق ${m[2]}`],
  [/^(.+) change$/, m => `${m[1]} تغيّر`],
  [/^from (.+)$/, m => `من ${trAr(m[1])}`],
  [/^Sold: (\d+)$/, m => `المباع: ${m[1]}`],
  [/^(.+) over (\d+) portion\(s\) sold$/, m => `${trAr(m[1])} على ${m[2]} حصة مباعة`],
  [/^Refunded (SAR [\d.,]+)(.*)$/, m => `مسترجع ${trAr(m[1])}${m[2]}`],
  [/^No (Keeta|HungerStation|Jahez|Ninja) data yet\. .*$/, m => `لا توجد بيانات ${P_AR(m[1])} بعد. يقرأ الجامع هذه الصفحات كل 15 دقيقة.`],
  [/^No (Keeta|HungerStation|Jahez|Ninja) figures yet\. .*$/, m => `لا توجد أرقام ${P_AR(m[1])} بعد. يقرأ الجامع لوحة المنصة كل 30 ثانية.`],
  [/^(Keeta|HungerStation|Jahez|Ninja) is not collected yet\.$/, m => `${P_AR(m[1])} لا يتم جمعها بعد.`],
  [/^The dashboard server answered (\d+)\.$/, m => `رد خادم اللوحة بالرمز ${m[1]}.`],
  [/^(\d+) order\(s\) don't say which store or branch they're from, so they aren't counted here: $/,
   m => `${m[1]} طلب لا يُعرف متجرها أو فرعها، فلم تُحسب هنا: `],
];
function trAr(text) {
  const t = text.trim();
  if (!t) return text;
  let out = AR[t];
  if (out === undefined) {
    for (const [rx, fn] of AR_PATTERNS) { const m = t.match(rx); if (m) { out = fn(m); break; } }
  }
  if (out === undefined) return text;
  return text.slice(0, text.indexOf(t)) + out + text.slice(text.indexOf(t) + t.length);
}
let LANG = 'en';
try { LANG = localStorage.getItem('hub_lang') === 'ar' ? 'ar' : 'en'; } catch (e) {}
const SKIP_TR = 'pre, textarea, script, style, input, [data-no-tr]';
let translating = false;
function trNode(n) {
  if (n.nodeType === 3) {
    const p = n.parentElement;
    if (!p || p.closest(SKIP_TR)) return;
    if (n.__en === undefined || (n.nodeValue !== n.__shown)) n.__en = n.nodeValue;   // new text written by the page
    const v = LANG === 'ar' ? trAr(n.__en) : n.__en;
    if (n.nodeValue !== v) n.nodeValue = v;
    n.__shown = v;
  } else if (n.nodeType === 1) {
    if (n.matches(SKIP_TR) && !n.matches('input')) return;
    for (const a of ['title', 'placeholder', 'aria-label']) {
      if (!n.hasAttribute(a)) continue;
      const key = '__en_' + a, cur = n.getAttribute(a);
      if (n[key] === undefined || cur !== n[key + '_shown']) n[key] = cur;
      const v = LANG === 'ar' ? trAr(n[key]) : n[key];
      if (cur !== v) n.setAttribute(a, v);
      n[key + '_shown'] = v;
    }
    n.childNodes.forEach(trNode);
  }
}

function applyLang() {
  document.documentElement.lang = LANG;
  document.documentElement.dir = LANG === 'ar' ? 'rtl' : 'ltr';
  translating = true; trNode(document.body); translating = false;
  const sel = document.getElementById('lang-select');
  if (sel) [...sel.options].forEach(o => { if (o.value) o.textContent = (o.value === LANG ? '✓ ' : '') + (o.value === 'ar' ? 'العربية' : 'English'); });
}
function setLang(l) {
  LANG = l;
  try { localStorage.setItem('hub_lang', l); } catch (e) {}
  applyLang();
}
new MutationObserver(muts => {
  if (translating) return;
  translating = true;
  muts.forEach(m => {
    if (m.type === 'childList') m.addedNodes.forEach(trNode);
    else trNode(m.target.nodeType === 3 ? m.target : m.target);
  });
  translating = false;
}).observe(document.documentElement, { childList: true, subtree: true, characterData: true,
                                       attributes: true, attributeFilter: ['title', 'placeholder', 'aria-label'] });
document.addEventListener('DOMContentLoaded', () => {
  const sel = document.getElementById('lang-select');
  if (sel) sel.onchange = () => { if (sel.value) setLang(sel.value); sel.selectedIndex = 0; };
  applyLang();
});

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
function group(status) {
  const s = (status || '').toLowerCase();
  if (s.includes('cancel') || s.includes('reject') || s.includes('refund')) return 'cancelled';
  if (s.includes('complete') || s.includes('delivered')) return 'completed';
  return 'progress';
}
function refundGroup(status) {
  const s = (status || '').toLowerCase();
  if (s.includes('reject') || s.includes('declin') || s.includes('fail')) return 'cancelled';
  if (s.includes('approv') || s.includes('complete') || s.includes('success') || s.includes('refunded')) return 'completed';
  return 'progress';
}
const sar = n => 'SAR ' + (Number(n) || 0).toFixed(2);
const EXEC_VIEWS = ['dash', 'analysis', 'repcenter', 'profit', 'clients', 'monitor', 'proof', 'deletedata'];
let userDocs = [];
const TITLES = { repcenter: 'Report center', profit: 'Profit & accounts', clients: 'Clients & permissions',
  monitor: 'Order monitor', proof: 'Order photos', deletedata: 'Delete data', dash: 'Dashboard', analysis: 'Item analysis', home: 'Home', orders: 'Orders', refunds: 'Refunds',  menu: 'Item Sales', products: 'products', reports: 'Reports',register: 'Regist user' };

let store = 'all', tab = 'all', view = 'home';
let orders = [], overview = {}, sections = {}, perf = {}, menuItems = [];
let allSections = {};
let foodCost = {};                      // "portal|item name" -> food cost (SAR), typed in on the Menu page
const costKey = i => `${i.store}|${i.name}`;
const norm = t => String(t || '').toLowerCase().replace(/\s+/g, ' ').trim();
const qtyOf = it => { const q = Number(it && it.qty); return Number.isInteger(q) && q >= 1 && q <= 500 ? q : 1; };
function soldCounts() {
  const counts = {};
  byStore(orders).filter(o => group(o.status) !== 'cancelled').forEach(o =>
    (o.items || []).forEach(it => {
      const k = `${o.store}|${norm(it.name)}`;
      counts[k] = (counts[k] || 0) + qtyOf(it);
    }));
  return counts;
}
function orderPrices() {
  const out = {};
  byStore(orders).filter(o => group(o.status) !== 'cancelled').forEach(o =>
    (o.items || []).forEach(it => {
      const p = Number(it.price);
      if (!(p > 0) || (it.options || []).length) return;
      const k = `${o.store}|${norm(it.name)}`, q = qtyOf(it);
      const d = out[k] = out[k] || { qty: 0, byPrice: {} };
      d.qty += q; d.byPrice[p.toFixed(2)] = (d.byPrice[p.toFixed(2)] || 0) + q;
    }));
  return out;
}
const menuRef = i => (Number(i.original) > Number(i.price) ? Number(i.original) : Number(i.price));
function sameDish(menuName, lineName) {
  if (menuName === lineName) return true;
  if (menuName.length < 6) return false;
  if (lineName.startsWith(menuName)) return !/^\s*\(/.test(lineName.slice(menuName.length));
  return menuName.startsWith(lineName) && lineName.length >= 6;
}
function positiveDiff(menuPrice, orderPrice) {
  const m = Number(menuPrice) || 0;
  const o = Number(orderPrice) || 0;
  if (!(m > 0) || !(o > 0)) return 0;
  const diff = +(m - o).toFixed(2);
  return diff > 0 ? diff : 0;
}

function commissionFor(item, prices) {
  const n = norm(item.name), pre = `${item.store}|`, menu = menuRef(item);
  if (!n || !(menu > 0)) return null;
  const byPrice = {};
  let qty = 0;
  Object.entries(prices).forEach(([k, d]) => {
    if (!k.startsWith(pre) || !sameDish(n, k.slice(pre.length))) return;
    qty += d.qty;
    Object.entries(d.byPrice).forEach(([p, q]) => {
      byPrice[p] = (byPrice[p] || 0) + q;
    });
  });
  if (!qty) return null;

  const typical = Number(Object.entries(byPrice).sort((a, b) => b[1] - a[1])[0][0]);
  const each = positiveDiff(menu, typical);

  let total = 0;
  Object.entries(byPrice).forEach(([p, q]) => {
    total += positiveDiff(menu, Number(p)) * q;
  });

  return { orderPrice: typical, each, total: +total.toFixed(2), qty };
}

function soldFor(item, counts) {
  const n = norm(item.name);
  if (!n) return 0;
  const exact = counts[`${item.store}|${n}`];
  if (exact !== undefined) return exact;
  let total = 0;
  const pre = `${item.store}|`;
  for (const [k, q] of Object.entries(counts)) {
    if (!k.startsWith(pre)) continue;
    const name = k.slice(pre.length);
    if (n.length >= 6 && (name.startsWith(n) || n.startsWith(name))) total += q;
  }
  return total;
}
async function saveFoodCost(item, value) {
  const clear = value === '' || value === null;
  const key = costKey(item);
  const id = encodeURIComponent(key).replace(/%/g, '_');
  try {
    if (clear) await deleteDoc(doc(db, 'food_costs', id));
    else await setDoc(doc(db, 'food_costs', id),
      { store: item.store, name: item.name, cost: Number(value) });
  } catch (e) {
    return { ok: false, error: "Couldn't save. Check your connection and that you are signed in." };
  }
  if (clear) delete foodCost[key]; else foodCost[key] = Number(value);
  return { ok: true };
}
// ---------- food cost dialog ----------
function openCostDialog(item, sold) {
  closeCostDialog();
  const current = foodCost[costKey(item)];
  const twins = menuItems.filter(m => m.store !== item.store && norm(m.name) === norm(item.name))
                         .filter((m, i, a) => a.findIndex(x => x.store === m.store) === i);
  const back = el('div', 'modal-back'); back.id = 'cost-dialog';
  const box = el('div', 'modal'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true');
  box.appendChild(el('h3', '', 'Food cost'));
  const nm = el('div', 'modal-item', item.name); nm.dir = 'auto'; box.appendChild(nm);
  box.appendChild(el('div', 'modal-meta', [STORE_NAMES[item.store] || item.store, item.branch, 'Price ' + sar(item.price)].filter(Boolean).join(' · ')));
  const lab = el('label', 'modal-label', 'Cost of one portion (SAR)');
  const input = el('input', 'modal-input'); input.type = 'number'; input.min = '0'; input.step = '0.01'; input.placeholder = '0.00';
  input.id = 'cost-dialog-input'; lab.htmlFor = input.id;
  if (current !== undefined) input.value = Number(current).toFixed(2);
  const err = el('div', 'modal-error');
  const preview = el('div', 'modal-preview');
  const drawPreview = () => {
    const v = Number(input.value);
    const ok = input.value.trim() !== '' && !isNaN(v) && v >= 0;
    preview.textContent = `Sold: ${sold}` + (ok ? `  ·  Cost of sales: ${sar(v * sold)}` : '') +
      (ok && Number(item.price) > 0 ? `  ·  Food cost is ${Math.round(v / Number(item.price) * 100)}% of the price` : '');
  };
  input.oninput = () => { err.textContent = ''; input.classList.remove('bad'); drawPreview(); };
  box.append(lab, input, err, preview);
  let twinBox = null;
  if (twins.length) {
    const row = el('label', 'modal-check');
    twinBox = el('input'); twinBox.type = 'checkbox'; twinBox.checked = true;
    row.append(twinBox, document.createTextNode(` Use the same cost on ${twins.map(t => STORE_NAMES[t.store] || t.store).join(', ')}`));
    box.appendChild(row);
  }
  const btns = el('div', 'modal-buttons');
  const save = el('button', 'btn-primary', 'Save');
  const cancel = el('button', 'btn', 'Cancel');
  const finish = async value => {
    save.disabled = true; save.textContent = 'Saving…';
    const targets = [item, ...(twinBox && twinBox.checked ? twins : [])];
    for (const t of targets) {
      const r = await saveFoodCost(t, value);
      if (!r.ok) { err.textContent = r.error; save.disabled = false; save.textContent = 'Save'; return; }
    }
    closeCostDialog(); renderMenu();
  };
  save.onclick = () => {
    const raw = input.value.trim(), v = Number(raw);
    if (raw === '') { err.textContent = 'Enter the cost of one portion.'; input.classList.add('bad'); input.focus(); return; }
    if (isNaN(v) || v < 0) { err.textContent = 'Enter a number of 0 or more.'; input.classList.add('bad'); input.focus(); return; }
    finish(v.toFixed(2));
  };
  cancel.onclick = closeCostDialog;
  if (current !== undefined) {
    const remove = el('button', 'btn-link danger', 'Remove cost');
    remove.onclick = () => finish('');
    btns.appendChild(remove);
  }
  btns.append(cancel, save);
  box.appendChild(btns);
  back.appendChild(box);
  back.onclick = e => { if (e.target === back) closeCostDialog(); };
  box.onkeydown = e => {
    if (e.key === 'Enter') { e.preventDefault(); save.click(); }
    if (e.key === 'Escape') closeCostDialog();
  };
  document.body.appendChild(back);
  drawPreview();
  input.focus(); input.select();
}
function closeCostDialog() {
  const d = document.getElementById('cost-dialog');
  if (d) d.remove();
}
const OTHER_STORES = ['hungerstation', 'ninja', 'jahez'];
const STORE_NAMES = { keeta: 'Keeta', hungerstation: 'HungerStation', ninja: 'Ninja', jahez: 'Jahez' };
let refunds = [], refundsUpdated = null, refundTab = 'all';
let menuCat = 'All', perfTab = 'Business', perfPeriod = 'Today';
try { store = localStorage.getItem('hubStore') || 'all'; } catch (e) {}

// ---------- portal > store > branch filter ----------
let restFilter = 'all', branchFilter = 'all';
try {
  restFilter = localStorage.getItem('hubRest') || 'all';
  branchFilter = localStorage.getItem('hubBranch') || 'all';
} catch (e) {}
// ---------- pages under a long table (Products) ----------
const PAGE_SIZES = [10, 20, 50], pageAt = {};
let pageSize = 20;
try { const n = Number(localStorage.getItem('hubPageSize')); if (PAGE_SIZES.includes(n)) pageSize = n; } catch (e) {}
// Puts one page of `rows` in `tbody` and returns the bar with the page buttons. `key` names the table. A new `sig`
// (another filter or tab) goes back to page 1; a live refresh keeps the page.
function paged(key, sig, rows, tbody, makeRow) {
  const at = pageAt[key] && pageAt[key].sig === sig ? pageAt[key] : (pageAt[key] = { sig, page: 1 });
  const bar = el('nav', 'pager');
  bar.setAttribute('aria-label', 'Pages');
  const draw = moved => {
    const pages = Math.max(1, Math.ceil(rows.length / pageSize));
    at.page = Math.min(Math.max(1, at.page), pages);
    const from = (at.page - 1) * pageSize, part = rows.slice(from, from + pageSize);
    tbody.innerHTML = '';
    part.forEach(r => tbody.appendChild(makeRow(r)));
    bar.innerHTML = '';
    bar.hidden = rows.length <= PAGE_SIZES[0];
    if (bar.hidden) return;
    const go = n => { at.page = n; draw(true); };
    const step = (label, n) => { const b = el('button', 'pager-step', label); b.type = 'button'; b.disabled = n < 1 || n > pages; b.onclick = () => go(n); return b; };
    const nums = el('div', 'pager-nums');
    nums.appendChild(step('Previous', at.page - 1));
    let last = 0;
    for (let n = 1; n <= pages; n++) {
      if (n !== 1 && n !== pages && Math.abs(n - at.page) > 1) continue;
      if (n - last > 1) nums.appendChild(el('span', 'pager-gap', '…'));
      const b = el('button', n === at.page ? 'active' : '', String(n)); b.type = 'button';
      if (n === at.page) b.setAttribute('aria-current', 'page');
      b.onclick = () => go(n); nums.appendChild(b); last = n;
    }
    nums.appendChild(step('Next', at.page + 1));
    const size = el('label', 'pager-size'), sel = document.createElement('select');
    PAGE_SIZES.forEach(n => sel.appendChild(new Option(n, n))); sel.value = pageSize;
    sel.onchange = () => {
      pageSize = Number(sel.value); at.page = Math.floor(from / pageSize) + 1;
      try { localStorage.setItem('hubPageSize', pageSize); } catch (e) {}
      draw(true);
    };
    size.append(el('span', '', 'Rows per page'), sel);
    bar.append(el('span', 'pager-info', `${from + 1} to ${from + part.length} of ${rows.length}`), nums, size);
    if (moved) {
      const table = tbody.closest('table');
      if (table.getBoundingClientRect().top < 0) table.scrollIntoView({ block: 'start' });
      bar.querySelector('[aria-current]').focus({ preventScroll: true });
    }
  };
  draw(false);
  return bar;
}

const CITY_SPLIT = /\s+[-–]\s*/;
function rawRest(r) {
  let s = String(r.restaurant || '').trim();
  if (!s && r.branch) s = String(r.branch).split(/\s+[-–]\s+/)[0];
  s = s.replace(/\s*[-–]\s*#\s*\d+\s*$/, '').trim();
  return s.split(CITY_SPLIT)[0].trim();
}
let restAlias = {};
function editsApart(a, b) {
  if (a === b) return 0;
  if (Math.abs(a.length - b.length) > 1) return 2;
  let i = 0; while (i < a.length && a[i] === b[i]) i++;
  const rest = (x, y) => a.slice(x) === b.slice(y);
  return rest(i + 1, i + 1) || rest(i + 1, i) || rest(i, i + 1) ? 1 : 2;
}
let official = {};
const squash = t => String(t || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
function matchOfficial(list, text) {
  const t = String(text || '').replace(/\s*[-–]\s*#\s*\d+\s*$/, '').trim();
  if (!t) return '';
  const q = squash(t), first = squash(t.split(/\s*[-–]\s*/)[0]);
  return list.find(o => q.startsWith(squash(o)))
      || list.find(o => squash(o).length >= 6 && editsApart(squash(o), first) <= 1) || '';
}
function buildRestAlias() {
  official = {};
  [...orders, ...refunds, ...menuItems].forEach(r => {
    const m = String(r.restaurant || '').match(/^(.*?)\s*[-–]\s*#\s*\d+\s*$/);
    if (!m) return;
    const p = (r.store || '').toLowerCase(); official[p] = official[p] || [];
    if (!official[p].includes(m[1].trim())) official[p].push(m[1].trim());
  });
  Object.values(official).forEach(l => l.sort((x, y) => y.length - x.length));
  const count = {};
  [...orders, ...refunds, ...menuItems].forEach(r => {
    const n = ownRest(r); if (!n) return;
    count[n] = (count[n] || 0) + (Object.values(official).some(l => l.includes(n)) ? 1e6 : 1);
  });
  const names = Object.keys(count).sort((x, y) => count[y] - count[x] || x.localeCompare(y));
  restAlias = {};
  names.forEach((n, i) => {
    const main = names.slice(0, i).find(m => !restAlias[m] && squash(m).length >= 6 && editsApart(squash(m), squash(n)) <= 1);
    if (main) restAlias[n] = main;
  });
}
function ownRest(r) {
  const list = official[(r.store || '').toLowerCase()];
  if (!list || !list.length) return rawRest(r);
  return matchOfficial(list, r.restaurant) || matchOfficial(list, r.branch) || '';
}
function restOf(r) { const n = ownRest(r); return restAlias[n] || n; }
function branchOf(r) {
  if (r.branchId && r.branchId !== 'unassigned' && BRANCH_NAME[String(r.branchId)]) return BRANCH_NAME[String(r.branchId)];
  const b = String(r.branch || '').trim();
  if (b) return b;
  const s = String(r.restaurant || '').trim();
  return CITY_SPLIT.test(s) ? s : '';
}
let period = 'all';
try { period = localStorage.getItem('hubPeriod') || 'all'; } catch (e) {}
function periodStart() {
  const n = new Date(), d = new Date(n.getFullYear(), n.getMonth(), n.getDate()).getTime();
  if (period === 'day') return d;
  if (period === 'week') return d - 6 * 864e5;
  if (period === 'month') return new Date(n.getFullYear(), n.getMonth(), 1).getTime();
  return 0;
}
function inPeriod(list) {
  if (period === 'all') return list;
  const s = periodStart();
  return list.filter(r => {
    if (!r.when) return true;
    if (r.__ts === undefined) r.__ts = parseOrderTime(r.when);
    return r.__ts === null || r.__ts >= s;
  });
}
function byPortal(list) {
  return inPeriod(store === 'all' ? list : list.filter(o => (o.store || '').toLowerCase() === store));
}
function periodBar() {
  const w = el('div', 'period-bar');
  w.style.cssText = 'display:flex;gap:6px;margin-inline-start:auto';
  [['all', 'All time'], ['day', 'Today'], ['week', '7 days'], ['month', 'This month']].forEach(([k, label]) => {
    const b = el('button', 'dd-clear' + (k === period ? ' active' : ''), label);
    if (k === period) b.style.cssText = 'background:#111c3a;color:#fff';
    b.onclick = () => { period = k; try { localStorage.setItem('hubPeriod', k); } catch (e) {} render(); };
    w.appendChild(b);
  });
  return w;
}
// ---------- branch multi-select ----------
const branchSet = new Set();
function branchMatch(r) {
  if (!branchSet.size) return true;
  const b = branchOf(r);
  if (b) return branchSet.has(b);
  if (Array.isArray(r.branches) && r.branches.some(x => branchSet.has(x))) return true;
  return !!restOf(r) && [...branchSet].some(n => restOf({ branch: n }) === restOf(r));
}
function branchMulti(options, { chosen = branchSet, needOne = false, text = {} } = {}) {
  const T = { count: (n, all) => `${n}/${all} branches`, search: 'Search branch name', all: 'Select all',
              showAll: 'Show all branches', confirm: n => `Confirm (${n})`, ...text };
  const valid = options.filter(Boolean);
  const draft = new Set(chosen.size ? valid.filter(b => chosen.has(b)) : valid);
  const wrap = el('div', 'dd' + (chosen.size ? ' dd-on' : ''));
  const btn = el('button', 'dd-btn'); btn.type = 'button';
  btn.append(el('span', 'dd-val', T.count(draft.size, valid.length)), el('span', 'dd-caret', '▾'));
  const confirmBtn = el('button', 'bm-confirm'); confirmBtn.type = 'button';

  const buildPanel = () => {
    const panel = el('div', 'dd-panel bm-panel');
    const q = el('input', 'dd-search'); q.placeholder = T.search; q.dir = 'auto';
    const allRow = el('label', 'bm-row');
    const allCb = document.createElement('input'); allCb.type = 'checkbox';
    allRow.append(allCb, el('span', '', T.all));
    const list = el('div', 'bm-list');
    const foot = el('div', 'bm-foot');
    const showAll = el('button', 'bm-all', T.showAll); showAll.type = 'button';
    foot.append(showAll, confirmBtn);

    const shown = () => valid.filter(b => !q.value.trim() || b.toLowerCase().includes(q.value.trim().toLowerCase()));
    const sync = () => {
      const sh = shown();
      allCb.checked = sh.length > 0 && sh.every(b => draft.has(b));
      confirmBtn.textContent = T.confirm(draft.size);
      confirmBtn.disabled = needOne && !draft.size;
    };
    const draw = () => {
      list.innerHTML = '';
      shown().forEach(b => {
        const row = el('label', 'bm-row');
        const cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = draft.has(b);
        cb.onchange = () => { if (cb.checked) draft.add(b); else draft.delete(b); sync(); };
        const t = el('span', '', b); t.dir = 'auto';
        row.append(cb, t); list.appendChild(row);
      });
      if (!valid.length) list.appendChild(el('div', 'dd-empty', 'No branches in the collected data yet.'));
      sync();
    };
    allCb.onchange = () => { shown().forEach(b => allCb.checked ? draft.add(b) : draft.delete(b)); draw(); };
    q.oninput = draw;
    confirmBtn.onclick = () => {
      chosen.clear();
      if (draft.size && draft.size < valid.length) draft.forEach(b => chosen.add(b));
      openDD = null; render();
    };
    showAll.onclick = () => { chosen.clear(); openDD = null; render(); };
    panel.append(q, allRow, list, foot);
    draw();
    setTimeout(() => q.focus(), 0);
    return panel;
  };

  btn.onclick = e => {
    e.stopPropagation();
    if (openDD === 'branches') { openDD = null; buildPlaceFilter(); return; }
    document.querySelectorAll('#place-filter .dd-panel').forEach(x => x.remove());
    openDD = 'branches';
    wrap.classList.add('open');
    wrap.appendChild(buildPanel());
  };
  wrap.appendChild(btn);
  return wrap;
}
function branchPickerInto(bar, options) {
  const dds = bar.querySelectorAll('.dd');
  if (dds[1]) dds[1].replaceWith(branchMulti(options));
}

function inBranch(r) {
  if (!branchMatch(r)) return false;
  if (branchFilter === 'all' || branchOf(r) === branchFilter) return true;
  if (Array.isArray(r.branches) && r.branches.includes(branchFilter)) return true;
  return !branchOf(r) && !!restOf(r) && restOf({ branch: branchFilter }) === restOf(r);
}
function byPlace(list) {
  return list.filter(r => (restFilter === 'all' || restOf(r) === restFilter) && inBranch(r));
}
function byStore(list) { return byPlace(byPortal(list)); }
function placeOptions() {
  const recs = [...byPortal(orders), ...byPortal(refunds), ...byPortal(menuItems)];
  const sort = a => [...new Set(a.filter(Boolean))].sort((x, y) => x.localeCompare(y, 'ar'));
  const rests = sort(recs.map(restOf));
  const fromDocs = branchDocs.filter(b => b.storeId !== 'unassigned' && (store === 'all' || b.platform === store)).map(b => b.name);
  const branches = fromDocs.length ? sort(fromDocs)
    : sort(recs.filter(r => restFilter === 'all' || restOf(r) === restFilter).map(branchOf));
  return { rests, branches };
}
function setPlace(rest, branch) {
  restFilter = rest; branchFilter = branch; branchSet.clear(); menuCat = 'All';
  try { localStorage.setItem('hubRest', rest); localStorage.setItem('hubBranch', branch); } catch (e) {}
  render();
}
let openDD = null;
function buildPlaceFilter() {
  let bar = document.getElementById('place-filter');
  if (!bar) {
    bar = el('div', 'place-filter'); bar.id = 'place-filter';
    document.querySelector('.topbar').insertAdjacentElement('afterend', bar);
    document.addEventListener('click', e => {
      if (openDD && !e.target.closest('.dd')) { openDD = null; buildPlaceFilter(); }
    });
  }
  bar.classList.toggle('pf', view === 'products');
  bar.style.display = (view === 'keeta' || view === 'register' || EXEC_VIEWS.includes(view)) ? 'none' : '';
  if (openDD) return;
  if (view === 'products') { buildProductFilter(bar); return; }
  const { rests, branches } = placeOptions();
  bar.innerHTML = '';
  bar.append(
    dropdown('rest', 'All stores', 'Search stores', restFilter, rests, 'No stores in the collected data yet.',
             v => setPlace(v, 'all')),
    dropdown('branch', 'All branches', 'Search branches', branchFilter, branches, 'No branches in the collected data yet.',
             v => setPlace(restFilter, v)));
    if (restFilter !== 'all' || branchFilter !== 'all') {
      const clr = el('button', 'dd-clear', 'Clear');
      clr.onclick = () => setPlace('all', 'all');
      bar.appendChild(clr);
    }
      branchPickerInto(bar, branches);
  if (view !== 'home') bar.appendChild(periodBar());
  }
function dropdown(key, allLabel, searchLabel, current, options, emptyText, onPick) {
  const wrap = el('div', 'dd' + (current !== 'all' ? ' dd-on' : ''));
  const btn = el('button', 'dd-btn');
  const val = el('span', 'dd-val', current === 'all' ? allLabel : current); val.dir = 'auto';
  btn.append(val, el('span', 'dd-caret', '▾'));
  btn.onclick = e => {
    e.stopPropagation();
    if (openDD === key) { openDD = null; buildPlaceFilter(); return; }
    document.querySelectorAll('#place-filter .dd-panel').forEach(p => p.remove());
    document.querySelectorAll('#place-filter .dd.open').forEach(d => d.classList.remove('open'));
    openDD = key;
    const panel = el('div', 'dd-panel');
    const input = el('input', 'dd-search'); input.placeholder = searchLabel; input.dir = 'auto';
    const list = el('div', 'dd-list');
    const draw = () => {
      list.innerHTML = '';
      const q = input.value.trim().toLowerCase();
      const shown = options.filter(o => !q || o.toLowerCase().includes(q));
      [['all', allLabel], ...shown.map(o => [o, o])].forEach(([v, label]) => {
        if (q && v === 'all') return;
        const it = el('div', 'dd-item' + (v === current ? ' active' : ''), label); it.dir = 'auto';
        it.onclick = ev => { ev.stopPropagation(); openDD = null; onPick(v); };
        list.appendChild(it);
      });
      if (!options.length) list.appendChild(el('div', 'dd-empty', emptyText));
      else if (q && !shown.length) list.appendChild(el('div', 'dd-empty', 'No matches.'));
    };
    input.oninput = draw;
    input.onclick = ev => ev.stopPropagation();
    panel.append(input, list);
    wrap.classList.add('open'); wrap.appendChild(panel);
    draw(); input.focus();
  };
  wrap.appendChild(btn);
  return wrap;
}
// ---------- Products page: stores and branches ----------
// Only the Products page uses this. The other pages keep restOf() and their own filter.
let productStore = 'all', productCat = 'all', productSale = false, productSort = '';
let productQuery = '', productMin = '', productMax = '';   // as typed
const productBranches = new Set();
function clearProductPlace() { productStore = 'all'; productCat = 'all'; productBranches.clear(); }
function clearProductFilters() { clearProductPlace(); productSale = false; productQuery = productMin = productMax = ''; }
const ownStoreName = r => r.ownStore === undefined ? r.restaurant : r.ownStore;
// The brand inside a portal name: "Beefo | Try the new ... (city)", "Burger Diwany - Mecca - Al-Awali" -> what comes first.
const BRAND_MARK = /\s+[-–]\s*|\s*\||\s*[(（]/;
function brandPart(t) { return String(t || '').trim().split(BRAND_MARK)[0].trim(); }
// Spelling, letter case and word order do not make another brand ("Diwaniya Burger" = "Burger Diwany").
const brandKey = t => (String(t || '').toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).sort().join('');
function sameBrand(a, b) {
  if (a === b) return true;
  const len = Math.min(a.length, b.length), max = len >= 12 ? 2 : len >= 6 ? 1 : 0;
  if (!max || Math.abs(a.length - b.length) > max) return false;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++)
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    prev = cur;
  }
  return prev[b.length] <= max;
}
let brandNames = [], storeLabel = {}, branchStore = {};   // names the portals write, spelling -> shown name, branch id -> store
function knownBrand(text) {
  const t = String(text || '').trim(), low = t.toLowerCase();
  const hit = brandNames.find(b => low.startsWith(b.toLowerCase()) && !/[\p{L}\p{N}]/u.test(low.charAt(b.length)));
  return hit ? t.slice(0, hit.length) : '';
}
// A branch name that is only a place ("Naseem") is not a brand.
function brandInBranch(text) { return knownBrand(text) || (BRAND_MARK.test(String(text || '').trim()) ? brandPart(text) : ''); }
function buildProductStores() {
  const recs = [...orders, ...refunds];
  brandNames = [...new Set([...recs, ...menuItems].map(r => brandPart(ownStoreName(r))).filter(Boolean))].sort((a, b) => b.length - a.length);
  const places = {};                                    // spelling -> the branches that use it
  const note = (name, place) => { if (name) { const p = places[name] = places[name] || new Set(); if (place) p.add(place); } };
  brandNames.forEach(n => note(n));
  recs.forEach(r => note(brandPart(r.restaurant) || brandInBranch(r.branch), r.branchId));
  branchDocs.forEach(b => note(brandInBranch(b.name), b.storeId));
  const groups = {};
  Object.entries(places).forEach(([name, p]) => {
    const k = brandKey(name), g = groups[k] = groups[k] || { k, n: 0, names: [] };
    g.n += p.size; g.names.push([name, p.size]);
  });
  const brands = [];
  Object.values(groups).sort((a, b) => b.n - a.n || a.k.localeCompare(b.k)).forEach(g => {
    const same = brands.find(b => b.keys.some(k => sameBrand(k, g.k)));
    if (same) { same.keys.push(g.k); same.names.push(...g.names); return; }
    brands.push({ keys: [g.k], names: [...g.names], label: g.names.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0][0] });
  });
  storeLabel = {};
  brands.forEach(b => b.names.forEach(([name]) => { storeLabel[name] = b.label; }));
  const sold = {};                                      // branch id -> brands of its own menu
  menuItems.forEach(i => { const n = brandPart(ownStoreName(i)); if (n && i.branchId) (sold[i.branchId] = sold[i.branchId] || new Set()).add(storeLabel[n] || n); });
  branchStore = {};
  branchDocs.forEach(b => {
    const only = sold[b.storeId] && sold[b.storeId].size === 1 ? [...sold[b.storeId]][0] : '';
    const n = knownBrand(b.name) || only || brandInBranch(b.name);
    if (n) branchStore[b.storeId] = storeLabel[n] || n;
  });
}
function productStoreOf(i) {
  const own = brandPart(ownStoreName(i));
  return own ? (storeLabel[own] || own) : (branchStore[i.branchId] || '');
}
// The chosen store: the item names it, and its branch does not belong to another one.
function inProductStore(i) {
  return productStore === 'all' ||
    (productStoreOf(i) === productStore && (!branchStore[i.branchId] || branchStore[i.branchId] === productStore));
}
function inProductPlace(i) {
  return inProductStore(i) && (!productBranches.size || productBranches.has(branchOf(i)));
}
// Ninja dishes learned from orders have no category ("From orders" in older rows): the type comes from the name.
const DISH_TYPES = [                      // first match wins: "Shrimp Sauce" is a sauce, "Burger & Wings Combo" an offer
  ['Add-on choices', /\(\d{6,}\)\s*$|^\d{6,}\s*\(/],
  ['Sauces', /\bsauce|صوص/i],
  ['Offers', /\b(offer|combo|meal|box|gatherings?)\b|عرض|كومبو|وجبة|بوكس|جمعات/i],
  ['Beverages', /\b(pepsi|cola|coke|7 ?up|sprite|mirinda|miranda|fanta|mountain dew|citrus|water|juice)\b|بيبسي|كولا|ميرندا|فانتا|سبرايت|عصير/i],
  ['Fries', /\bfries\b|بطاطس|فرايز/i],
  ['Sandwiches', /\bsandwich|ساندويتش/i],
  ['Burger', /\bburger\b|برجر/i],
  ['Bites', /\bbites\b|بايتس/i],
  ['Strips', /\bstrips\b|ستربس/i],
  ['Wings', /\bwings\b|وينجز|وينغز/i],
  ['Shrimp', /\bshrimp\b|شرمب/i],
  ['Bao', /\bbao\b|باو/i],
  ['Mac and Cheese', /\bmac (and|&) cheese\b/i],
  ['Dessert', /\b(cake|cookies?|brownie)\b|كيك/i],
];
const productCategory = i => {
  const own = String(i.category || '').trim();
  if (own && own !== 'From orders') return own;
  const type = i.store === 'ninja' && DISH_TYPES.find(([, words]) => words.test(i.name || ''));
  return type ? type[0] : 'Other';
};
// Search ignores letter case, Arabic marks and the ways to write alef, taa marbuta and yaa.
function plainText(t) {
  return String(t || '').normalize('NFKD').replace(/[\u0300-\u036f\u0640\u064b-\u065f\u0670]/g, '').toLowerCase()
    .replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d));
}
const productText = new WeakMap();
function productMatches(i, words) {
  let t = productText.get(i);
  if (t === undefined) productText.set(i, t = plainText(`${i.name || ''} ${productCategory(i)}`));
  return words.every(w => t.includes(w));
}
function typedPrice(t) { const n = parseFloat(plainText(t).replace(/[,٫]/, '.')); return Number.isFinite(n) ? n : null; }
function filteredProducts(list) {
  const words = plainText(productQuery).split(/\s+/).filter(Boolean), min = typedPrice(productMin), max = typedPrice(productMax);
  const price = i => Number(i.price) || 0;
  const rows = list.filter(i => inProductPlace(i) && (productCat === 'all' || productCategory(i) === productCat) &&
    (!productSale || mainPrice(i) > 0) && (min === null || price(i) >= min) && (max === null || price(i) <= max) &&
    (!words.length || productMatches(i, words)));
  const byName = new Intl.Collator('ar', { numeric: true }).compare;
  if (productSort === 'name') rows.sort((a, b) => byName(a.name || '', b.name || ''));
  if (productSort === 'low') rows.sort((a, b) => price(a) - price(b));
  if (productSort === 'high') rows.sort((a, b) => price(b) - price(a));
  return rows;
}
function buildProductFilter(bar) {
  const was = bar.contains(document.activeElement) ? document.activeElement : null;   // a live refresh must not stop the typing
  const caret = was && was.tagName === 'INPUT' && was.type !== 'checkbox' ? [was.selectionStart, was.selectionEnd] : null;
  bar.innerHTML = '';
  if (store === 'ninja' && ninjaProductsSubTab === 'addons') { bar.style.display = 'none'; return; }
  const sort = a => [...new Set(a.filter(Boolean))].sort((x, y) => x.localeCompare(y, 'ar'));
  const docs = branchDocs.filter(b => b.storeId !== 'unassigned' && (store === 'all' || b.platform === store));
  const items = byPortal(branchProducts);
  const stores = sort([...items.map(productStoreOf), ...docs.map(b => branchStore[b.storeId])]);
  const branches = sort([...docs.filter(b => productStore === 'all' || branchStore[b.storeId] === productStore).map(b => b.name),
                         ...items.filter(inProductStore).map(branchOf)]);
  const cats = sort(items.filter(inProductPlace).map(productCategory));
  if (productCat !== 'all' && loaded.has('products') && !cats.includes(productCat)) productCat = 'all';

  const field = (label, ...parts) => { const f = el('div', 'pf-field'); f.append(el('span', 'pf-label', label), ...parts); return f; };
  const typed = (id, type, hint, value, set, name = hint) => {
    const i = el('input', 'pf-input'); i.id = id; i.type = type; i.value = value; i.placeholder = hint; i.dir = 'auto'; i.autocomplete = 'off';
    i.setAttribute('aria-label', name);
    i.oninput = () => { set(i.value); renderProducts(); };
    return i;
  };
  const search = typed('pf-search', 'search', 'Search by item name or category', productQuery, v => { productQuery = v; });
  const min = typed('pf-min', 'text', 'Min', productMin, v => { productMin = v; }, 'Lowest price');
  const max = typed('pf-max', 'text', 'Max', productMax, v => { productMax = v; }, 'Highest price');
  min.inputMode = max.inputMode = 'decimal';
  const prices = el('div', 'pf-prices'); prices.append(min, max);
  const order = el('select', 'pf-input'); order.id = 'pf-sort'; order.setAttribute('aria-label', 'Sort by');
  [['', 'Default order'], ['name', 'Name: A to Z'], ['low', 'Price: low to high'], ['high', 'Price: high to low']].forEach(([v, t]) => order.appendChild(new Option(t, v)));
  order.value = productSort;
  order.onchange = () => { productSort = order.value; renderProducts(); };
  const sale = el('label', 'pf-check'), box = el('input'); box.id = 'pf-sale'; box.type = 'checkbox'; box.checked = productSale;
  box.onchange = () => { productSale = box.checked; renderProducts(); };
  sale.append(box, el('span', '', 'Discounted only'));

  const fields = el('div', 'pf-fields');
  fields.append(
    field('Restaurant', dropdown('rest', 'All restaurants', 'Search restaurants', productStore, stores, 'No stores in the collected data yet.',
      v => { clearProductPlace(); productStore = v; render(); })),
    field('Branch', branchMulti(branches, { chosen: productBranches, needOne: true, text: {
      count: (n, all) => n === all ? 'All branches' : `${n} of ${all} branches`, search: 'Search branches', all: 'All', showAll: 'All branches',
      confirm: n => `Show ${n} ${n === 1 ? 'branch' : 'branches'}` } })),
    field('Category', dropdown('cat', 'All categories', 'Search categories', productCat, cats, 'No categories yet.',
      v => { productCat = v; render(); })),
    field('Price (SAR)', prices), field('Sort by', order));
  const top = el('div', 'pf-top'); top.append(search, sale);
  bar.append(top, fields);
  const now = was && was.id && document.getElementById(was.id);
  if (now) { now.focus({ preventScroll: true }); if (caret) now.setSelectionRange(...caret); }
}
// What is filtered now, above the table: one button per filter that removes it.
function productChips() {
  const on = [];
  if (productQuery.trim()) on.push([`“${productQuery.trim()}”`, () => { productQuery = ''; }]);
  if (productStore !== 'all') on.push([productStore, () => { productStore = 'all'; }]);
  if (productBranches.size) on.push([productBranches.size === 1 ? [...productBranches][0] : `${productBranches.size} branches chosen`, () => productBranches.clear()]);
  if (productCat !== 'all') on.push([productCat, () => { productCat = 'all'; }]);
  if (typedPrice(productMin) !== null) on.push([`From ${typedPrice(productMin)} SAR`, () => { productMin = ''; }]);
  if (typedPrice(productMax) !== null) on.push([`Up to ${typedPrice(productMax)} SAR`, () => { productMax = ''; }]);
  if (productSale) on.push(['Discounted only', () => { productSale = false; }]);
  const chips = on.map(([label, off]) => {
    const b = el('button', 'pf-chip'), t = el('span', '', label); t.dir = 'auto'; b.type = 'button'; b.title = 'Remove this filter';
    b.append(t, el('span', 'pf-x', '×')); b.onclick = () => { off(); render(); };
    return b;
  });
  if (chips.length) {
    const all = el('button', 'pf-clear', 'Clear all filters'); all.type = 'button';
    all.onclick = () => { clearProductFilters(); render(); }; chips.push(all);
  }
  return chips;
}
function visibleOrders() { return byStore(orders); }
function card(label, value, sub) {
  const c = el('div', 'card');
  c.appendChild(el('div', 'label', label));
  c.appendChild(el('div', 'value', String(value)));
  if (sub) c.appendChild(el('div', 'sub', sub));
  return c;
}
function onlyStores(box, allowed) {
  if (store !== 'all' && !allowed.includes(store)) {
    box.appendChild(el('p', 'muted', 'No data is collected for this store yet. Select All, ' + allowed.join(' or ') + '.'));
    return true;
  }
  return false;
}
function onlyKeeta(box) {
  if (store !== 'all' && store !== 'keeta') {
    box.appendChild(el('p', 'muted', 'Only Keeta data is collected so far. Select All or Keeta.'));
    return true;
  }
  return false;
}

// ---------- Home ----------
const EPAY_RX = /رسوم\s*الدفع\s*ال[اإ]?لكترون[يى]|online\s*payment\s*fee|e-?payment\s*fee|payment\s*processing\s*fee|OLP/i;
const VAT = 1.15;
function feeKind(label) {
  if (/قسيم|قسائم|voucher|coupon/i.test(label)) return 'voucher';
  if (/عمول|commission/i.test(label)) return 'commission';
  if (EPAY_RX.test(label)) return 'payment';
  if (/توصيل|delivery/i.test(label)) return 'delivery';
  return 'other';
}
function promotionsOf(list) {
  const menus = {};
  menuItems.forEach(i => { if (menuRef(i) > 0 && norm(i.name)) (menus[i.store] = menus[i.store] || []).push([norm(i.name), menuRef(i)]); });
  let total = 0, lines = 0;
  list.forEach(o => (o.items || []).forEach(it => {
    const p = Number(it.price), ln = norm(it.name);
    if (!(p > 0) || (it.options || []).length) return;
    const hit = (menus[o.store] || []).find(([n]) => n === ln) || (menus[o.store] || []).find(([n]) => sameDish(n, ln));
    if (!hit || hit[1] - p < 0.01) return;
    total += (hit[1] - p) * qtyOf(it); lines++;
  }));
  return { total, lines };
}
function renderFeeCards(after, list) {
  let fbox = document.getElementById('fee-cards');
  if (!fbox) {
    fbox = el('div', 'cards fee-cards'); fbox.id = 'fee-cards';
    after.insertAdjacentElement('afterend', fbox);
  }
  fbox.innerHTML = '';
  const valid = list.filter(o => group(o.status) !== 'cancelled');
  const gross = valid.reduce((t, o) => t + (Number(o.amount) || 0), 0);
  const sum = { commission: 0, payment: 0, delivery: 0, other: 0, voucher: 0 };
  
  const withFees = valid.filter(o => o.fees && Object.keys(o.fees).length);
  withFees.forEach(o => Object.entries(o.fees).forEach(([k, v]) => { sum[feeKind(k)] += Math.abs(Number(v) || 0); }));

  const allFees = sum.commission + sum.payment + sum.delivery + sum.voucher + sum.other;
  const allFeesVat = (allFees - sum.voucher) * VAT + sum.voucher; 
  const promo = promotionsOf(valid);
  const feeNote = withFees.length ? `from ${withFees.length} of ${valid.length} orders with fee details`
                                  : 'no fee details in the orders read yet';
  const c = (label, value, sub) => { const k = card(label, sar(value), sub); k.dir = 'auto'; return k; };
  fbox.append(
    c('Gross sales', gross, `${valid.length} orders, cancelled left out`),
    c('Net sales', gross - allFeesVat, 'gross sales − all fees with VAT'),
    c('Total commission', sum.commission, feeNote),
    c('Payment / OLP fees', sum.payment, feeNote),
    c('Payment / OLP fees with VAT', sum.payment * VAT, '× 1.15 (VAT 15%)'),
    c('Delivery fees', sum.delivery, feeNote),
    c('Delivery fees with VAT', sum.delivery * VAT, '× 1.15 (VAT 15%)'),
    c('Vouchers', sum.voucher, feeNote),
    c('Total commissions, fees & expenses', allFees,
      'commission + payment/OLP + delivery' + (sum.other ? ` + other fees (${sar(sum.other)})` : '')),
    c('Total commissions, fees & expenses with VAT', allFeesVat, '× 1.15 (VAT 15%)'),
    c('Total promotions value', promo.total,
      promo.lines ? `menu price − order price, ${promo.lines} order line(s)` : 'no dish sold below its menu price yet')
  );
}

function renderHomeOld() {
  const list = visibleOrders();
  const valid = list.filter(o => group(o.status) !== 'cancelled');
  const sales = valid.reduce((t, o) => t + (Number(o.amount) || 0), 0);
  const box = document.getElementById('home-cards');
  box.innerHTML = '';
  box.append(
    card('Orders', list.length),
    card('Sales (SAR)', sales.toFixed(2), 'excluding cancelled'),
    card('In progress', list.filter(o => group(o.status) === 'progress').length),
    card('Completed', list.filter(o => group(o.status) === 'completed').length),
    card('Cancelled', list.filter(o => group(o.status) === 'cancelled').length)
  );
  renderFeeCards(box, list);
  const pbox = document.getElementById('portal-cards');
  pbox.innerHTML = '';
  if (restFilter !== 'all' || branchFilter !== 'all')
    pbox.appendChild(el('p', 'muted place-note', 'Portal figures cover the whole portal, not only the chosen store / branch.'));
  const known = new Set([...Object.keys(overview), ...OTHER_STORES.filter(s => Object.keys(allSections[s] || {}).length)]);
  const stores = [...known].filter(s => store === 'all' || s === store);
  let shown = 0;
  stores.forEach(s => {
    const o = overview[s] || {};
    const name = STORE_NAMES[s] || s;
    if (s === 'keeta') {
      pbox.append(
        card(`${name}: est. earnings`, o.earnings ?? '-', o.earnings_change ? `${o.earnings_change} change` : ''),
        card(`${name}: valid orders`, o.valid_orders ?? '-', o.orders_change ? `${o.orders_change} change` : ''),
        card(`${name}: open stores`, o.open_stores ?? '-', `busy ${o.busy_stores ?? 0} · closed ${o.closed_stores ?? 0}`)
      );
      shown += 3;
      return;
    }
    let figs = (o.metrics || []).filter(m => !JUNK.test(m.label));
    let from = 'dashboard';
    if (!figs.length) {
      const sec = allSections[s] || {};
      const pick = Object.keys(sec).find(n => /dashboard|performance|sales|overview|الرئيسية|المبيعات|الأداء/i.test(n)
                                              && (sec[n].metrics || []).length)
                || Object.keys(sec).find(n => REPORT_NAME.test(n) && (sec[n].metrics || []).length && !isMenu(n));
      if (pick) { figs = sec[pick].metrics.filter(m => !JUNK.test(m.label)); from = pick; }
    }
    figs.slice(0, 8).forEach(m => pbox.append(
      card(`${name}: ${m.label}`, m.value, m.change ? `${m.change} change` : (from !== 'dashboard' ? `from ${from}` : ''))));
    shown += Math.min(figs.length, 8);
  });
  if (!shown) pbox.appendChild(el('p', 'muted', store === 'all' || store === 'keeta'
    ? 'No portal figures yet for this selection.'
    : OTHER_STORES.includes(store)
      ? `No ${STORE_NAMES[store]} figures yet. Its collector reads the portal dashboard every 30 seconds.`
      : `${STORE_NAMES[store] || store} is not collected yet.`));
  let rv = document.getElementById('review-box');
  if (!rv) { rv = el('div'); rv.id = 'review-box'; document.getElementById('portal-cards').insertAdjacentElement('afterend', rv); }
  rv.innerHTML = '';
  renderReview(rv, list);
    }
function renderReview(box, list) {
  box.appendChild(el('h2', '', 'Stores & branches review'));
  const g = {};
  list.filter(o => group(o.status) !== 'cancelled').forEach(o => {
    const m = orderMoney(o);
    const k = [STORE_NAMES[o.store] || o.store, restOf(o) || '-', branchOf(o) || '-'].join('||');
    const x = g[k] || (g[k] = { n: 0, amount: 0, real: 0, earn: 0, cost: 0, net: 0 });
    x.n++; x.amount += m.amount; x.real += m.real; x.earn += m.earn; x.cost += m.cost;
    if (m.earn > 0) x.net += m.net;
  });
  const rows = Object.entries(g).sort((a, b) => b[1].amount - a[1].amount)
    .map(([k, x]) => [...k.split('||'), x.n, x.amount.toFixed(2), x.real.toFixed(2), x.earn.toFixed(2), x.cost.toFixed(2), x.net.toFixed(2)]);
  if (!rows.length) { box.appendChild(el('p', 'muted', 'No orders for this selection yet.')); return; }
  box.appendChild(reportTable(['Portal', 'Store', 'Branch', 'Orders', 'GMV', 'Real sales', 'Platform revenue', 'Food cost', 'Net revenue'], rows, 3));
}

// ---------- Orders ----------
function orderMoney(o) {
  const amount = Number(o.amount) || 0, earn = Number(o.earnings) || 0;
  const f = { commission: 0, payment: 0, delivery: 0, voucher: 0, other: 0 };
  Object.entries(o.fees || {}).forEach(([k, v]) => { f[feeKind(k)] += Math.abs(Number(v) || 0); });
  const promoTotal = earn > 0 ? Math.max(0, +(amount - f.commission - f.payment - earn).toFixed(2)) : 0;
  const promoItems = Math.max(0, +(promoTotal - f.delivery - f.voucher).toFixed(2));
  let cost = 0, missing = 0;
  (o.items || []).forEach(it => {
    const q = qtyOf(it), c = costForLine(o.store, it.name);
    if (c === undefined) missing += q; else cost += c * q;
  });
  return { amount, earn, ...f, promoTotal, promoItems, real: +(amount - promoItems).toFixed(2),
           cost: +cost.toFixed(2), missing, net: +(earn - cost).toFixed(2) };
}
const ORDER_HEADS = ['Status', 'Order', 'Portal', 'Branch', 'Items', 'Total (GMV)', 'Promotions', 'Discounts',
  'Other offers', 'Real sales', 'Platform revenue', 'Food cost', 'Net revenue'];
const ORDER_TIPS = {
  'Promotions': 'Discount on promo items (menu price − sold price)',
  'Discounts': 'Delivery fee discount funded by the merchant',
  'Other offers': 'Vouchers (القسيمة)',
  'Real sales': 'Total − promo items',
  'Platform revenue': 'What the portal pays you (Earnings)',
  'Food cost': 'Sum of the food cost of each item, from Item Sales',
  'Net revenue': 'Platform revenue − food cost' };
function latestTimeValue(vals) {
  let bestLabel = '', bestTs = -Infinity;
  for (const raw of vals) {
    const lbl = String(raw || '').trim();
    if (!lbl) continue;
    const ts = parseOrderTime(lbl);
    if (ts !== null && Number.isFinite(ts)) {
      if (ts >= bestTs) { bestTs = ts; bestLabel = lbl; }
    } else if (!bestLabel) {
      bestLabel = lbl;
    }
  }
  return bestLabel;
}
function orderStatusTimes(o) {
  return {
    received:  latestTimeValue([o.receivedAt, o.received_at, o.createdAt, o.created_at, o.when]),
    accepted:  latestTimeValue([o.acceptedAt, o.accepted_at, o.acceptTime, o.accept_time]),
    progress:  latestTimeValue([o.inProgressAt, o.in_progress_at, o.preparingAt, o.preparing_at, o.readyAt, o.ready_at, o.pickedUpAt, o.picked_up_at]),
    completed: latestTimeValue([o.completedAt, o.completed_at, o.completeTime, o.complete_time, o.deliveredAt, o.delivered_at, o.deliverTime, o.deliver_time])
  };
}

function renderOrders() {
  const STATUS_COLS = ['Received', 'Accepted', 'In progress', 'Completed'];
  const heads = [...ORDER_HEADS, ...STATUS_COLS];
  const list = visibleOrders();
  const head = document.querySelector('#view-orders thead tr');
  if (head && head.children.length !== heads.length) {
    head.innerHTML = '';
    heads.forEach((h, i) => {
      const th = el('th', i >= 6 ? 'r' : '', h);
      if (ORDER_TIPS[h]) th.title = ORDER_TIPS[h];
      head.appendChild(th);
    });
  }
  document.querySelectorAll('#tabs button').forEach(b => {
    const t = b.dataset.tab;
    b.classList.toggle('active', t === tab);
    b.querySelector('span').textContent = t === 'all' ? list.length : list.filter(o => group(o.status) === t).length;
  });
  const body = document.getElementById('orders-body');
  body.innerHTML = '';
  const orderTs = o => {
    if (o.__ts === undefined) o.__ts = parseOrderTime(o.when);
    return o.__ts === null ? 0 : o.__ts;
  };
  const rows = (tab === 'all' ? list : list.filter(o => group(o.status) === tab))
    .slice()
    .sort((a, b) => {
      const pa = group(a.status) === 'progress' ? 0 : 1;
      const pb = group(b.status) === 'progress' ? 0 : 1;
      if (pa !== pb) return pa - pb;
      const d = orderTs(b) - orderTs(a);
      if (d) return d;
      return String(b.id).localeCompare(String(a.id));
    });

  if (!rows.length) {
    const tr = el('tr'); const td = el('td', 'muted', 'No orders.'); td.colSpan = heads.length;
    tr.appendChild(td); body.appendChild(tr); return;
  }
  const T = { amount: 0, promo: 0, delivery: 0, voucher: 0, real: 0, earn: 0, cost: 0, net: 0 };
  rows.forEach(o => {
    const m = orderMoney(o), fin = m.earn > 0, g = group(o.status), st = orderStatusTimes(o);
    const tr = el('tr');
    const t1 = el('td'); t1.appendChild(el('span', 'badge b-' + g, o.status || g));
    if (o.refunded) t1.appendChild(el('span', 'badge b-refund', 'Refunded'));
    tr.appendChild(t1);
    tr.appendChild(el('td', '', '#' + String(o.id).slice(-4) + '  ' + o.id));
    tr.appendChild(el('td', '', STORE_NAMES[o.store] || o.store || ''));
    const bt = el('td', 'branch', branchOf(o) || restOf(o) || '-'); bt.dir = 'auto'; tr.appendChild(bt);
    tr.appendChild(el('td', '', (o.items || []).length ? (o.items.length + ' item(s)') : '-'));
    const cell = (v, cls = 'r', tip) => { const td = el('td', cls, v); if (tip) td.title = tip; tr.appendChild(td); };
    cell(sar(m.amount));
    cell(fin ? sar(m.promoItems) : '-');
    cell(fin ? sar(m.delivery) : '-');
    cell(fin ? sar(m.voucher) : '-');
    cell(sar(m.real));
    cell(fin ? sar(m.earn) : '-');
    cell((o.items || []).length ? sar(m.cost) + (m.missing ? ' *' : '') : '-', 'r',
         m.missing ? `${m.missing} item(s) have no food cost yet` : '');
    cell(fin && (o.items || []).length ? sar(m.net) : '-', 'r net' + (m.net < 0 ? ' neg' : ''));
    cell(st.received);
    cell(st.accepted);
    cell(st.progress);
    cell(st.completed);
    tr.onclick = () => openPanel(o);
    body.appendChild(tr);
    if (g !== 'cancelled') {
      T.amount += m.amount; T.promo += m.promoItems; T.delivery += m.delivery; T.voucher += m.voucher;
      T.real += m.real; T.earn += m.earn; T.cost += m.cost; if (fin) T.net += m.net;
    }
  });
  const ft = el('tr', 'totals');
  [['Total (not cancelled)', 5], [sar(T.amount)], [sar(T.promo)], [sar(T.delivery)], [sar(T.voucher)],
   [sar(T.real)], [sar(T.earn)], [sar(T.cost)], [sar(T.net)], ['', '', '', '']].forEach(([v, span], i) => {
    const td = el('td', i ? 'r' : '', v); if (span) td.colSpan = span; td.style.fontWeight = '700'; ft.appendChild(td);
  });
  body.appendChild(ft);
}
function addBreakdown(p, o) {
  const m = orderMoney(o);
  if (!m.amount || !m.earn) return;
  const box = el('div', 'breakdown');
  box.style.cssText = 'margin-top:14px;border-top:1px solid #e3e6ea;padding-top:10px';
  const row = (label, value, opts = {}) => {
    const r = el('div', 'line');
    r.style.cssText = `display:flex;justify-content:space-between;padding:4px 0;${opts.sub ? 'font-size:12px;color:#777;padding-inline-start:14px;' : ''}${opts.strong ? 'font-weight:700;font-size:16px;' : ''}${opts.color ? 'color:' + opts.color + ';' : ''}`;
    const v = el('span', '', value); v.dir = 'ltr'; v.style.unicodeBidi = 'isolate';
    r.append(el('span', '', label), v);
    box.appendChild(r);
  };
  row('Subtotal (VAT incl.)', sar(m.amount));
  if (m.promoTotal > 0) {
    row('Promotion funded by merchant', '-' + sar(m.promoTotal));
    if (m.promoItems > 0) row('Promo items', '-' + sar(m.promoItems), { sub: true });
    if (m.delivery > 0) row('Delivery fee discount', '-' + sar(m.delivery), { sub: true });
    if (m.voucher > 0) row('Voucher (القسيمة)', '-' + sar(m.voucher), { sub: true });
  }
  row('Real sales (total − promo items)', sar(m.real), { strong: true });
  if (m.commission > 0) row('Commission', '-' + sar(m.commission));
  if (m.payment > 0) row('Online payment fee', '-' + sar(m.payment));
  row('Platform revenue', sar(m.earn), { strong: true, color: '#1e9e4a' });
  if ((o.items || []).length) {
    row('Food cost' + (m.missing ? ` (${m.missing} item(s) without cost)` : ''), '-' + sar(m.cost));
    row('Net revenue', sar(m.net), { strong: true, color: m.net < 0 ? '#d62f2f' : '#1e9e4a' });
  }
  p.appendChild(box);
}
// ---------- order timer buttons (In progress orders) ----------
const LATE_MIN = 20;
const MONTHS = { jan:0, feb:1, mar:2, apr:3, may:4, jun:5, jul:6, aug:7, sep:8, oct:9, nov:10, dec:11 };
function parseOrderTime(s) {
  s = String(s || '').replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d));
  const g = s.match(/GMT\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?/i);
  const off = g ? (g[1] === '-' ? -1 : 1) * (Number(g[2]) * 60 + Number(g[3] || 0)) : null;
  const t = s.match(/(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AP]M)?/i);
  if (!t) return null;
  let hh = +t[1];
  const mi = +t[2], ss = +(t[3] || 0);
  if (t[4]) { const pm = /p/i.test(t[4]); if (pm && hh < 12) hh += 12; if (!pm && hh === 12) hh = 0; }
  let y, mo, d, m;
  if ((m = s.match(/(\d{4})[-\/.](\d{1,2})[-\/.](\d{1,2})/))) { y = +m[1]; mo = +m[2] - 1; d = +m[3]; }
  else if ((m = s.match(/(\d{1,2})[-\/.](\d{1,2})[-\/.](\d{4})/))) { d = +m[1]; mo = +m[2] - 1; y = +m[3]; }
  else if ((m = s.match(/(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?,?\s+(\d{4})/))) { d = +m[1]; mo = MONTHS[m[2].toLowerCase()]; y = +m[3]; }
  else if ((m = s.match(/([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})/))) { mo = MONTHS[m[1].toLowerCase()]; d = +m[2]; y = +m[3]; }
  else { const n = new Date(); y = n.getFullYear(); mo = n.getMonth(); d = n.getDate(); }
  if (mo === undefined) return null;
  let ts = off === null ? new Date(y, mo, d, hh, mi, ss).getTime() : Date.UTC(y, mo, d, hh, mi, ss) - off * 60000;
  if (ts > Date.now() + 60000) ts -= 24 * 3600 * 1000;
  return ts;
}
let timerInt = null;
function addTimerButtons(p, o) {
  clearInterval(timerInt);
  if (group(o.status) !== 'progress') return;
  const box = el('div', 'timer-box');
  box.style.cssText = 'display:flex;gap:8px;margin:10px 0';
  const mk = (bg) => {
    const b = el('button', '');
    b.type = 'button';
    b.style.cssText = `flex:1;padding:10px;border:0;border-radius:8px;color:#fff;font-weight:600;cursor:default;background:${bg}`;
    return b;
  };
  const ok = mk('#1e9e4a'), late = mk('#d62f2f');
  box.append(ok, late);
  p.appendChild(box);
  const draw = () => {
    const ts = parseOrderTime(o.when);
    if (ts === null) {
      ok.textContent = 'On time'; late.textContent = 'Late';
      ok.style.opacity = late.style.opacity = '0.25';
      box.title = 'Order time could not be read: ' + (o.when || '-');
      return;
    }
    const min = Math.max(0, Math.floor((Date.now() - ts) / 60000));
    const isLate = min > LATE_MIN;
    ok.textContent = 'On time' + (isLate ? '' : ` · ${min} min`);
    late.textContent = 'Late' + (isLate ? ` · ${min} min` : '');
    ok.style.opacity = isLate ? '0.25' : '1';
    late.style.opacity = isLate ? '1' : '0.25';
  };
  draw();
  timerInt = setInterval(() => { if (!box.isConnected) clearInterval(timerInt); else draw(); }, 30000);
}

function openPanel(o) {
  const p = document.getElementById('panel');
  p.innerHTML = '';
  const x = el('button', 'close', '×'); x.onclick = closePanel;
  p.appendChild(x);
  p.appendChild(el('h3', '', '#' + String(o.id).slice(-4)));
  p.appendChild(el('div', 'meta', `${o.store} · ${o.id} · ${o.status || ''}`));
  addTimerButtons(p, o);
  if (o.refunded) p.appendChild(el('div', 'note refund-note',
    `Refunded ${sar(o.refund_amount)}${o.refund_status ? ' · ' + o.refund_status : ''}`));
  if (o.note) p.appendChild(el('div', 'note', 'Customer note: ' + o.note));
  if (!(o.items || []).length) p.appendChild(el('p', 'muted', 'No item details for this order.'));
  (o.items || []).forEach(it => {
    const l = el('div', 'line');
    l.append(el('span', 'q', it.qty + 'x'), el('span', 'n', it.name), el('span', 'p', sar(it.price)));
    p.appendChild(l);
    if (it.promo) p.appendChild(el('div', 'promo', it.promo));
    (it.options || []).forEach(op => p.appendChild(el('div', 'opt', op.qty + 'x  ' + op.name)));
  });
  const t = el('div', 'total');
  t.append(el('span', '', 'Total'), el('span', '', sar(o.amount)));
  p.appendChild(t);
  addBreakdown(p, o);
  showPanel();
}
function showPanel() {
  document.getElementById('panel').classList.add('show');
  document.getElementById('overlay').classList.add('show');
}
function closePanel() {
  document.getElementById('panel').classList.remove('show');
  document.getElementById('overlay').classList.remove('show');
}
document.getElementById('overlay').onclick = closePanel;

// ---------- Refunds ----------
function renderRefunds() {
  const box = document.getElementById('view-refunds');
  box.innerHTML = '';
  const list = byStore(refunds);
  const total = list.reduce((t, r) => t + (Number(r.refund_amount) || 0), 0);
  const count = g => list.filter(r => refundGroup(r.status) === g).length;

  box.appendChild(el('h2', '', 'Refund orders' + (refundsUpdated ? '  ·  updated ' + refundsUpdated : '')));
  const cards = el('div', 'cards');
  cards.append(
    card('Refunds', list.length),
    card('Refunded (SAR)', total.toFixed(2)),
    card('Pending', count('progress')),
    card('Approved', count('completed')),
    card('Rejected', count('cancelled'))
  );
  box.appendChild(cards);

  const tabs = el('div', 'tabs refund-tabs');
  [['all', 'All', list.length], ['progress', 'Pending', count('progress')],
   ['completed', 'Approved', count('completed')], ['cancelled', 'Rejected', count('cancelled')]].forEach(([k, label, n]) => {
    const b = el('button', k === refundTab ? 'active' : '', label + ' ');
    b.appendChild(el('span', '', String(n)));
    b.onclick = () => { refundTab = k; renderRefunds(); };
    tabs.appendChild(b);
  });
  box.appendChild(tabs);

  const rows = refundTab === 'all' ? list : list.filter(r => refundGroup(r.status) === refundTab);
  const table = el('table', 'orders');
  const hr = el('tr');
  ['Status', 'Order', 'Portal', 'Branch', 'Reason', 'When'].forEach(h => hr.appendChild(el('th', '', h)));
  hr.appendChild(el('th', 'r', 'Order total'));
  hr.appendChild(el('th', 'r', 'Refund'));
  const thead = el('thead'); thead.appendChild(hr); table.appendChild(thead);
  const tbody = el('tbody');
  if (!rows.length) {
    const tr = el('tr');
    const td = el('td', 'muted', list.length ? 'No refunds in this tab.' : 'No refunds collected yet. The collector checks every 5 minutes.');
    td.colSpan = 8; tr.appendChild(td); tbody.appendChild(tr);
  }
  rows.forEach(r => {
    const tr = el('tr');
    const s = el('td'); s.appendChild(el('span', 'badge b-' + refundGroup(r.status), r.status || 'Refund'));
    tr.appendChild(s);
    tr.appendChild(el('td', '', '#' + String(r.id).slice(-4) + '  ' + r.id));
    tr.appendChild(el('td', '', STORE_NAMES[r.store] || r.store || ''));
    const rb = el('td', 'branch', branchOf(r) || restOf(r) || '-'); rb.dir = 'auto'; tr.appendChild(rb);
    tr.appendChild(el('td', 'reason', r.reason || '-'));
    tr.appendChild(el('td', '', r.when || '-'));
    tr.appendChild(el('td', 'r', sar(r.order_amount)));
    tr.appendChild(el('td', 'r refund-amt', sar(r.refund_amount)));
    tr.onclick = () => openRefund(r);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  box.appendChild(table);
}
function openRefund(r) {
  const p = document.getElementById('panel');
  p.innerHTML = '';
  const x = el('button', 'close', '×'); x.onclick = closePanel;
  p.appendChild(x);
  p.appendChild(el('h3', '', 'Refund #' + String(r.id).slice(-4)));
  p.appendChild(el('div', 'meta', `${r.store || ''} · ${r.id} · ${r.status || ''}`));
  
  if (r.reason) p.appendChild(el('div', 'note', 'Reason: ' + r.reason));
  if (r.when) p.appendChild(el('div', 'meta', r.when));
  const order = orders.find(o => String(o.id) === String(r.id) && (o.store || '') === (r.store || ''));
  (order && order.items || []).forEach(it => {
    const l = el('div', 'line');
    l.append(el('span', 'q', it.qty + 'x'), el('span', 'n', it.name), el('span', 'p', sar(it.price)));
    p.appendChild(l);
    (it.options || []).forEach(op => p.appendChild(el('div', 'opt', op.qty + 'x  ' + op.name)));
  });
  const t1 = el('div', 'total');
  t1.append(el('span', '', 'Order total'), el('span', '', sar(r.order_amount)));
  const t2 = el('div', 'total refund-total');
  t2.append(el('span', '', 'Refunded'), el('span', '', sar(r.refund_amount)));
  p.append(t1, t2);
  if ((r.raw || []).length) {
    const d = el('details', 'raw');
    d.appendChild(el('summary', '', 'Text read from the portal'));
    d.appendChild(el('pre', '', r.raw.join('\n')));
    p.appendChild(d);
  }
  showPanel();
}

// ---------- Section cards (Keeta data / Reports) ----------
function drawSection(box, s, showText = false, noTitle = false) {
  if (!noTitle) box.appendChild(el('h2', '', `${s.name}  ·  updated ${s.updated}`));
  const cards = el('div', 'cards');
  (s.metrics || []).filter(m => !JUNK.test(m.label)).slice(0, 24).forEach(m => cards.appendChild(card(m.label, m.value, m.change ? m.change + ' change' : '')));
  box.appendChild(cards);
  if (showText) {
    const d = el('details', 'raw');
    d.appendChild(el('summary', '', 'All text'));
    d.appendChild(el('pre', '', (s.lines || []).join('\n')));
    box.appendChild(d);
  }
}
const REPORT_NAME = /report|statistic|performance|sales|finance|operation|تقرير|التقارير|إحصائي|المبيعات|الأداء|المالية|العمليات/i;
const ORDER_PAGE_NAME = /^#?\s*\d{4,}$/;
function drawOther(box, st, pick, alone, collapsed = false) {
  const sec = allSections[st] || {};
  const names = Object.keys(sec).filter(n => !ORDER_PAGE_NAME.test(n.trim())).filter(pick);
  if (!names.length) {
    if (alone) box.appendChild(el('p', 'muted',
      `No ${STORE_NAMES[st]} data yet. Its collector reads these portal pages every 15 minutes.`));
    return;
  }
  names.forEach(n => {
    const s = { ...sec[n], name: (alone ? '' : STORE_NAMES[st] + ' · ') + n };
    if (!collapsed) return drawSection(box, s, true);
    const figs = (s.metrics || []).filter(m => !JUNK.test(m.label)).length;
    const d = el('details', 'portal-page');
    const sum = el('summary');
    const title = el('span', 'pp-title', s.name.replace(/^ · /, '')); title.dir = 'auto';
    sum.append(title, el('span', 'pp-meta', `updated ${s.updated || '-'}  ·  ${figs} figure${figs === 1 ? '' : 's'}`));
    d.appendChild(sum);
    const inner = el('div', 'pp-body');
    drawSection(inner, s, true, true);
    d.appendChild(inner);
    box.appendChild(d);
  });
}
const isMenu = n => /menu|القائمة|المنيو/i.test(n);
function renderKeeta() {
  const box = document.getElementById('keeta-sections');
  box.innerHTML = '';
  const names = Object.keys(sections);
  if (!names.length) { box.appendChild(el('p', 'muted', 'No section data yet. The collector reads sections every 15 minutes.')); return; }
  names.forEach(n => drawSection(box, sections[n]));
}

function dedupeDishes(list) {
  const m = new Map();
  list.forEach(i => { const k = `${i.store}|${norm(i.name)}`; if (!m.has(k)) m.set(k, i); });
  return [...m.values()];
}

// ---------- Menu ----------
function renderMenu() {
  const box = document.getElementById('view-menu');
  box.innerHTML = '';
  const collected = ['keeta', ...OTHER_STORES];
  if (store !== 'all' && !collected.includes(store)) {
    box.appendChild(el('p', 'muted', `${STORE_NAMES[store] || store} is not collected yet.`));
    return;
  }
  const inRest = byPortal(menuItems).filter(r => restFilter === 'all' || restOf(r) === restFilter);
  const list = inRest.filter(inBranch);
  if (list.length) renderMenuTable(box, dedupeDishes(list), store === 'all');
  else if (menuItems.length && (restFilter !== 'all' || branchFilter !== 'all'))
    box.appendChild(el('p', 'muted', 'No menu items for this store / branch.'));
  (store === 'all' ? collected : [store]).forEach(st => {
    if (menuItems.some(i => i.store === st)) return;
    box.appendChild(el('p', 'muted', `${STORE_NAMES[st]}: no menu items yet. The collector reads the menu every 15 minutes.`));
    if (st !== 'keeta') drawOther(box, st, isMenu, false);
  });
}
function download(name, blob) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function exportCSV(name, heads, rows) {
  const q = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';
  download(name + '.csv', new Blob(['\ufeff' + [heads, ...rows].map(r => r.map(q).join(',')).join('\r\n')],
    { type: 'text/csv;charset=utf-8' }));
}
async function exportXLSX(name, heads, rows) {
  if (!window.XLSX) {
    try {
      await new Promise((res, rej) => { const s = document.createElement('script');
        s.src = 'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';
        s.onload = res; s.onerror = rej; document.head.appendChild(s); });
    } catch (e) { alert('Could not load the Excel library. Check your connection.'); return; }
  }
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([heads, ...rows]), 'Item Sales');
  XLSX.writeFile(wb, name + '.xlsx');
}
function exportPDF(title, heads, rows) {
  const w = window.open('', '_blank');
  if (!w) { alert('Allow pop-ups for this site, then try again.'); return; }
  const esc = s => String(s ?? '').replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  w.document.write(`<html dir="${LANG === 'ar' ? 'rtl' : 'ltr'}"><head><meta charset="utf-8"><title>${esc(title)}</title>
<style>body{font-family:Arial,sans-serif;padding:16px}table{border-collapse:collapse;width:100%;font-size:12px}
th,td{border:1px solid #ccc;padding:5px 7px;text-align:start}th{background:#eee}</style></head><body>
<h2>${esc(title)}</h2><table><thead><tr>${heads.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead>
<tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></body></html>`);
  w.document.close(); w.focus(); setTimeout(() => w.print(), 400);
}

function mainPrice(i) { 
  const c = Number(i.price) || 0, o = Number(i.original) || 0; 
  return o > 0 && o - c > 0.004 ? o : 0; 
}

function renderMenuTable(box, list, showStore) {
  const cats = ['All', ...new Set(list.map(i => i.category || 'Other'))];
  if (!cats.includes(menuCat)) menuCat = 'All';
  const chips = el('div', 'tabs');
  cats.forEach(c => {
    const n = c === 'All' ? list.length : list.filter(i => (i.category || 'Other') === c).length;
    const b = el('button', c === menuCat ? 'active' : '', `${c} ${n}`);
    b.onclick = () => { menuCat = c; renderMenu(); };
    chips.appendChild(b);
  });
  box.appendChild(chips);
  const counts = soldCounts();
  let rows = menuCat === 'All' ? list : list.filter(i => (i.category || 'Other') === menuCat);
  rows = [...rows].sort((a, b) => {
    const ha = foodCost[costKey(a)] !== undefined ? 1 : 0, hb = foodCost[costKey(b)] !== undefined ? 1 : 0;
    return ha - hb || soldFor(b, counts) - soldFor(a, counts);
  });
  const heads = ['Item', ...(showStore ? ['Portal'] : []), 'Category', 'Branch', 'Price', 'Food cost', 'Sold', 'Cost of sales'];
  const data = rows.map(i => {
    const q = soldFor(i, counts), c = foodCost[costKey(i)];
    return [i.name, ...(showStore ? [STORE_NAMES[i.store] || i.store || ''] : []), i.category || '', i.branch || '',
      Number(i.price) || 0, c === undefined ? '' : c, q, c === undefined ? '' : +(c * q).toFixed(2)];
  });
  const bar = el('div', 'export-bar'); bar.style.cssText = 'display:flex;gap:8px;margin:10px 0';
  [['Excel', () => exportXLSX('item-sales', heads, data)], ['CSV', () => exportCSV('item-sales', heads, data)],
   ['PDF', () => exportPDF('Item Sales', heads, data)]].forEach(([l, fn]) => {
    const b = el('button', 'btn', 'Export ' + l); b.onclick = fn; bar.appendChild(b);
  });
  box.appendChild(bar);

  const table = el('table', 'orders');
  const head = el('tr');
  heads.forEach((h, i) => head.appendChild(el('th', i >= heads.length - 4 ? 'r' : '', h)));
  const thead = el('thead'); thead.appendChild(head); table.appendChild(thead);
  const tbody = el('tbody');
  let totSold = 0, totCost = 0, missing = 0;
  rows.forEach(i => {
    const q = soldFor(i, counts), c = foodCost[costKey(i)];
    totSold += q; if (c === undefined) { if (q) missing++; } else totCost += c * q;
    const tr = el('tr');
    const n = el('td'); n.appendChild(el('strong', '', i.name));
    if (i.tag) n.appendChild(el('span', 'tag', i.tag));
    tr.appendChild(n);
    if (showStore) tr.appendChild(el('td', '', STORE_NAMES[i.store] || i.store || ''));
    tr.appendChild(el('td', '', i.category || ''));
    tr.appendChild(el('td', '', i.branch || ''));
    const mp = mainPrice(i);
    tr.appendChild(el('td', 'r was', mp ? sar(mp) : ''));
    tr.appendChild(el('td', 'r', sar(i.price)));
    const cTd = el('td', 'r');
    const cBtn = el('button', 'cost-btn' + (c === undefined ? ' empty' : ''), c === undefined ? '+ Add' : sar(c));
    cBtn.onclick = e => { e.stopPropagation(); openCostDialog(i, q); };
    cTd.appendChild(cBtn);
    tr.append(cTd, el('td', 'r sold', String(q)), el('td', 'r cost-of-sales', c === undefined ? '-' : sar(c * q)));
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  const ft = el('tr', 'totals');
  const label = el('td', '', 'Total'); label.colSpan = heads.length - 3;
  if (missing) label.appendChild(el('span', 'muted cost-note', `${missing} sold item(s) have no food cost yet`));
  ft.append(label, el('td', 'r', String(totSold)), el('td', 'r', sar(totCost)));
  const tfoot = el('tfoot'); tfoot.appendChild(ft); table.appendChild(tfoot);
  box.appendChild(table);
}

const TAB_ORDER = ['Business', 'Customers', 'Promotions', 'Services', 'Items'];
const PERIOD_ORDER = ['Today', 'Yesterday', 'Last 7 days', 'Last 30 days', 'Current'];
const JUNK = /^(percentage change|\d+ in total|ratings distribution|id:)/i;
function ordered(keys, order) {
  return [...keys].sort((a, b) => {
    const ia = order.indexOf(a), ib = order.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });
}

// ---------- Reports ----------
function costForLine(st, name) {
  const direct = foodCost[`${st}|${name}`];
  if (direct !== undefined) return direct;
  const n = norm(name);
  const m = menuItems.find(i => i.store === st && foodCost[costKey(i)] !== undefined && norm(i.name).length >= 6 &&
                                (n.startsWith(norm(i.name)) || norm(i.name).startsWith(n)));
  return m ? foodCost[costKey(m)] : undefined;
}
function placeLabel() {
  const parts = [store === 'all' ? 'All portals' : (STORE_NAMES[store] || store)];
  if (restFilter !== 'all') parts.push(restFilter);
  if (branchFilter !== 'all') parts.push(branchFilter);
  return parts.join(' · ');
}
function reportTable(heads, rows, rightFrom) {
  const t = el('table', 'orders report-table');
  const hr = el('tr');
  heads.forEach((h, i) => hr.appendChild(el('th', i >= rightFrom ? 'r' : '', h)));
  const th = el('thead'); th.appendChild(hr); t.appendChild(th);
  const tb = el('tbody');
  rows.forEach(r => {
    const tr = el('tr');
    r.forEach((v, i) => { const td = el('td', i >= rightFrom ? 'r' : '', String(v)); td.dir = 'auto'; tr.appendChild(td); });
    tb.appendChild(tr);
  });
  t.appendChild(tb);
  return t;
}
function renderOwnReport(box) {
  const title = el('h2', '', 'Your numbers  ·  ');
  const scope = el('span', 'report-scope');
  placeLabel().split(' · ').forEach((part, i) => {
    if (i) scope.appendChild(document.createTextNode('  ·  '));
    scope.appendChild(el('bdi', '', part));
  });
  title.appendChild(scope);
  box.appendChild(title);
  const list = byStore(orders);
  if (restFilter !== 'all' || branchFilter !== 'all') {
    const unplaced = byPortal(orders).filter(o => restFilter !== 'all' ? !restOf(o) : (!branchOf(o) && !restOf(o)));
    if (unplaced.length) {
      const per = {};
      unplaced.forEach(o => { const k = STORE_NAMES[o.store] || o.store; per[k] = (per[k] || 0) + 1; });
      box.appendChild(el('p', 'note place-gap', `${unplaced.length} order(s) don't say which store or branch they're from, so they aren't counted here: ` +
        Object.entries(per).map(([k, n]) => `${k} ${n}`).join(', ') + '.'));
    }
  }
  if (!list.length) box.appendChild(el('p', 'muted', 'No orders for this selection yet.'));
  const valid = list.filter(o => group(o.status) !== 'cancelled');
  const sales = valid.reduce((t, o) => t + (Number(o.amount) || 0), 0);
  const cancelled = list.length - valid.length;
  const refs = byStore(refunds);
  const refundSum = refs.reduce((t, r) => t + (Number(r.refund_amount) || 0), 0);
  const dishes = {};
  let costOfSales = 0, noCost = 0;
  valid.forEach(o => (o.items || []).forEach(it => {
    const q = qtyOf(it), k = `${o.store}|${it.name}`;
    const d = dishes[k] || (dishes[k] = { store: o.store, name: it.name, qty: 0, sales: 0, cost: 0, unit: undefined });
    d.qty += q; d.sales += q * (Number(it.price) || 0);
    const c = costForLine(o.store, it.name);
    if (c === undefined) noCost += q; else { d.unit = c; d.cost += c * q; costOfSales += c * q; }
  }));
  const cards = el('div', 'cards');
  cards.append(
    card('Orders', list.length),
    card('Sales (SAR)', sales.toFixed(2), 'excluding cancelled'),
    card('Average order (SAR)', valid.length ? (sales / valid.length).toFixed(2) : '0.00'),
    card('Cancelled', cancelled, list.length ? `${Math.round(cancelled / list.length * 100)}% of orders` : ''),
    card('Refunds (SAR)', refundSum.toFixed(2), `${refs.length} refund(s)`),
    card('Cost of sales (SAR)', costOfSales.toFixed(2), noCost ? `${noCost} sold dish(es) have no food cost yet` : 'all sold dishes have a food cost'));
  if (costOfSales > 0)
    cards.appendChild(card('Sales minus food cost (SAR)', (sales - costOfSales).toFixed(2), `food cost is ${Math.round(costOfSales / sales * 100)}% of sales`));
  box.appendChild(cards);
  const byBranch = restFilter !== 'all';
  const keyOf = r => byBranch ? (branchOf(r) || 'No branch') :
    ((store === 'all' ? (STORE_NAMES[r.store] || r.store) + ' · ' : '') + (restOf(r) || 'No store'));
  const groups = {};
  list.forEach(o => {
    const g = groups[keyOf(o)] || (groups[keyOf(o)] = { orders: 0, sales: 0, valid: 0, cancelled: 0, refunds: 0 });
    g.orders++;
    if (group(o.status) === 'cancelled') g.cancelled++; else { g.valid++; g.sales += Number(o.amount) || 0; }
  });
  refs.forEach(r => { const g = groups[keyOf(r)]; if (g) g.refunds += Number(r.refund_amount) || 0; });
  const rows = Object.entries(groups).sort((a, b) => b[1].sales - a[1].sales)
    .map(([k, g]) => [k, g.orders, g.sales.toFixed(2), g.valid ? (g.sales / g.valid).toFixed(2) : '0.00', g.cancelled, g.refunds.toFixed(2)]);
  if (rows.length > 1 || (rows.length === 1 && !/^No (branch|store)$/.test(rows[0][0]))) {
    box.appendChild(el('h2', '', byBranch ? 'By branch' : 'By store'));
    box.appendChild(reportTable([byBranch ? 'Branch' : 'Store', 'Orders', 'Sales (SAR)', 'Average', 'Cancelled', 'Refunds (SAR)'], rows, 1));
  }
  const top = Object.values(dishes).sort((a, b) => b.qty - a.qty).slice(0, 10);
  if (top.length) {
    box.appendChild(el('h2', '', 'Top dishes'));
    box.appendChild(reportTable(['Dish', ...(store === 'all' ? ['Portal'] : []), 'Sold', 'Sales (SAR)', 'Food cost', 'Cost of sales (SAR)'],
      top.map(d => [d.name, ...(store === 'all' ? [STORE_NAMES[d.store] || d.store] : []), d.qty, d.sales.toFixed(2),
                    d.unit === undefined ? '-' : sar(d.unit), d.unit === undefined ? '-' : d.cost.toFixed(2)]), 1));
  }
}
function renderReports() {
  const box = document.getElementById('view-reports');
  box.innerHTML = '';
  renderOwnReport(box);
  const portalHead = el('h2', 'portal-head', 'Portal pages');
  box.appendChild(portalHead);
  if (restFilter !== 'all' || branchFilter !== 'all')
    box.appendChild(el('p', 'muted', "These are the portals' own figures for the whole portal; they don't follow the store / branch filter."));
  const notMenu = n => !isMenu(n);
  if (OTHER_STORES.includes(store)) return drawOther(box, store, notMenu, true, true);
  if (onlyKeeta(box)) return;
  renderKeetaReports(box);
  if (store === 'all') OTHER_STORES.forEach(st => drawOther(box, st, notMenu, false, true));
}
function renderKeetaReports(box) {
  const data = perf.data || {};
  const tabsList = ordered(Object.keys(data), TAB_ORDER);
  box.appendChild(el('h2', '', 'Performance' + (perf.updated ? '  ·  updated ' + perf.updated : '')));
  if (!tabsList.length) {
    box.appendChild(el('p', 'muted', 'No performance data yet. The collector reads it every 15 minutes.'));
  } else {
    if (!data[perfTab]) perfTab = tabsList[0];
    const periods = ordered(Object.keys(data[perfTab]), PERIOD_ORDER);
    if (!data[perfTab][perfPeriod]) perfPeriod = periods[0];
    const t1 = el('div', 'tabs');
    tabsList.forEach(n => {
      const b = el('button', n === perfTab ? 'active' : '', n);
      b.onclick = () => { perfTab = n; renderReports(); };
      t1.appendChild(b);
    });
    box.appendChild(t1);
    const t2 = el('div', 'tabs subtabs');
    periods.forEach(n => {
      const b = el('button', n === perfPeriod ? 'active' : '', n);
      b.onclick = () => { perfPeriod = n; renderReports(); };
      t2.appendChild(b);
    });
    box.appendChild(t2);
    const cur = (data[perfTab] || {})[perfPeriod];
    const cards = el('div', 'cards');
    if (!cur || !cur.metrics.length) cards.appendChild(el('p', 'muted', 'No figures were read for this tab and period.'));
    else cur.metrics.filter(m => !JUNK.test(m.label)).forEach(m => cards.appendChild(card(m.label, m.value, m.change ? m.change + ' change' : '')));
    box.appendChild(cards);
    if (cur && cur.table && cur.table.length) {
      const t = el('table', 'orders');
      const hr = el('tr');
      ['Item', 'Exposure', 'Conversion', 'Add to cart', 'Volume'].forEach(h => hr.appendChild(el('th', '', h)));
      hr.appendChild(el('th', 'r', 'Avg price'));
      const th = el('thead'); th.appendChild(hr); t.appendChild(th);
      const tb = el('tbody');
      cur.table.forEach(r => {
        const tr = el('tr');
        tr.appendChild(el('td', '', r.name));
        tr.appendChild(el('td', '', `${r.exposure} (${r.exposure_chg})`));
        tr.appendChild(el('td', '', `${r.conv} (${r.conv_chg})`));
        tr.appendChild(el('td', '', `${r.cart} (${r.cart_chg})`));
        tr.appendChild(el('td', '', `${r.volume} (${r.volume_chg})`));
        tr.appendChild(el('td', 'r', r.avg_price));
        tb.appendChild(tr);
      });
      t.appendChild(tb);
      box.appendChild(t);
    }
  }
  ['My promotions', 'Reviews', 'TOP programme', 'Store status'].forEach(n => {
    if (sections[n]) drawSection(box, sections[n]);
  });
}

// ---------- shell ----------
function setBadge(id, n) {
  const b = document.getElementById(id);
  if (!b) return;
  const show = n > 0;
  b.textContent = show ? (n > 99 ? '99+' : String(n)) : '';
  b.classList.toggle('show', show);
  b.style.display = show ? 'block' : 'none';
}
function updateBadges() {
  const live = visibleOrders().filter(o => group(o.status) === 'progress');
  const pend = byStore(refunds).filter(r => refundGroup(r.status) === 'progress');
  setBadge('orders-badge', live.length);
  setBadge('refunds-badge', pend.length);
  setBadge('notif-badge', live.length + pend.length);
  notifItems = { live, pend };
  if (document.getElementById('notif-panel').classList.contains('show')) drawNotifs();
}
let notifItems = { live: [], pend: [] };
function drawNotifs() {
  const box = document.getElementById('notif-panel');
  box.innerHTML = '';
  const { live, pend } = notifItems;
  if (!live.length && !pend.length) { box.appendChild(el('div', 'notif-empty', 'No new notifications.')); return; }
  const group_ = (title, list, kind) => {
    if (!list.length) return;
    box.appendChild(el('div', 'notif-head', title));
    list.slice(0, 25).forEach(x => {
      const row = el('button', 'notif-item');
      row.type = 'button';
      const top = el('div', 'notif-title');
      top.append(el('span', '', kind === 'order' ? 'New order' : 'Refund request'), el('span', 'notif-id', ` #${x.id}`));
      row.append(top, el('div', 'notif-meta',
        `${STORE_NAMES[x.store] || x.store || ''} · ${restOf(x) || branchOf(x) || ''}`.replace(/ · $/, '')),
        el('div', 'notif-amt', sar(kind === 'order' ? x.amount : (x.refund_amount || x.amount))));
      row.onclick = () => { closeNotifs(); kind === 'order' ? openPanel(x) : openRefund(x); };
      box.appendChild(row);
    });
  };
  group_('Orders in progress', live, 'order');
  group_('Refunds pending', pend, 'refund');
}
const DEFAULT_USER = 'Ahmed Hantop';
function userName() { try { return localStorage.getItem('hub_user') || DEFAULT_USER; } catch (e) { return DEFAULT_USER; } }
document.addEventListener('DOMContentLoaded', () => {
  const box = document.getElementById('user-box'), name = document.getElementById('user-name'), inp = document.getElementById('user-input');
  if (!box) return;
  name.textContent = userName();
  const save = () => {
    const v = inp.value.trim();
    if (v) { try { localStorage.setItem('hub_user', v); } catch (e) {} name.textContent = v; }
    box.classList.remove('editing');
  };
  box.onclick = () => {
    if (box.classList.contains('editing')) return;
    inp.value = name.textContent; box.classList.add('editing'); inp.focus(); inp.select();
  };
  inp.onkeydown = e => { if (e.key === 'Enter') save(); if (e.key === 'Escape') box.classList.remove('editing'); };
  inp.onblur = save;
});
function closeNotifs() { document.getElementById('notif-panel').classList.remove('show'); }
document.addEventListener('DOMContentLoaded', () => {
  const btn = document.getElementById('notif-btn'), panel = document.getElementById('notif-panel');
  btn.onclick = e => { e.stopPropagation(); const open = !panel.classList.contains('show'); panel.classList.toggle('show', open); if (open) drawNotifs(); };
  panel.onclick = e => e.stopPropagation();
  document.addEventListener('click', closeNotifs);
});

// ---------- Home dashboard (new design) ----------
const HOME_DAY = 864e5;
let homeFrom = 'today', homeCmp = 'prev', homeView = 'cards', homeBy = 'branches', homeUnit = 'money';
const homePlats = new Set();
try { homeFrom = localStorage.getItem('hubHomeFrom') || 'today'; homeCmp = localStorage.getItem('hubHomeCmp') || 'prev'; } catch (e) {}
const HOME_PLATS = [['keeta', 'Keeta', '#ff6a00'], ['hungerstation', 'HungerStation', '#f5c400'], ['jahez', 'Jahez', '#00b8a3'], ['ninja', 'Ninja', '#7c5cff']];
const HOME_FROM = [['today', 'Today'], ['yesterday', 'Yesterday'], ['week', 'Last 7 days'], ['month', 'This month'], ['all', 'All time']];
const HOME_CMP = [['prev', 'Previous period'], ['week', 'Same period last week'], ['none', 'No comparison']];
const HOME_TITLE = { today: "Today's", yesterday: "Yesterday's", week: "Last 7 days'", month: "This month's", all: 'All time' };
const HOME_THAN = { today: 'Than yesterday', yesterday: 'Than the day before', week: 'Than previous 7 days', month: 'Than last month', all: '' };
const HOME_PREV_LABEL = { today: 'Yesterday', yesterday: 'Day before', week: 'Previous 7 days', month: 'Last month', all: '' };

const homeFmt = (n, d = 0) => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const homeDayStart = t => { const d = new Date(t); return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); };
function homeRange() {
  const today = homeDayStart(Date.now());
  if (homeFrom === 'today') return { s: today, e: today + HOME_DAY };
  if (homeFrom === 'yesterday') return { s: today - HOME_DAY, e: today };
  if (homeFrom === 'week') return { s: today - 6 * HOME_DAY, e: today + HOME_DAY };
  if (homeFrom === 'month') { const n = new Date(); return { s: new Date(n.getFullYear(), n.getMonth(), 1).getTime(), e: today + HOME_DAY }; }
  return { s: 0, e: Infinity };
}
function homeCmpRange(r) {
  if (homeCmp === 'none' || r.s === 0) return null;
  if (homeCmp === 'week') return { s: r.s - 7 * HOME_DAY, e: r.e - 7 * HOME_DAY };
  if (homeFrom === 'month') {
    const d = new Date(r.s), ps = new Date(d.getFullYear(), d.getMonth() - 1, 1).getTime();
    return { s: ps, e: Math.min(ps + (r.e - r.s), r.s) };
  }
  const len = r.e - r.s;
  return { s: r.s - len, e: r.s };
}
const homeTs = o => { if (o.__ts === undefined) o.__ts = parseOrderTime(o.when); return o.__ts; };
function homeInRange(o, r) {
  if (!r) return false;
  if (r.s === 0 && r.e === Infinity) return true;
  const t = homeTs(o);
  return t !== null && t >= r.s && t < r.e;
}
function homeAgg(list) {
  const a = { n: 0, gmv: 0, real: 0, promo: 0, earn: 0, cost: 0, net: 0, cancelled: 0 };
  list.forEach(o => {
    if (group(o.status) === 'cancelled') { a.cancelled++; return; }
    const m = orderMoney(o);
    a.n++; a.gmv += m.amount; a.real += m.real; a.promo += m.promoTotal; a.earn += m.earn; a.cost += m.cost;
    if (m.earn > 0 && (o.items || []).length) a.net += m.net;
  });
  return a;
}
const homeRefundSum = list => list.reduce((t, r) => t + (Number(r.refund_amount) || 0), 0);

function homeEvo(cur, prev, invert) {
  if (prev === null || prev === undefined) return el('span', 'muted', '-');
  const diff = cur - prev, pct = prev ? diff / Math.abs(prev) * 100 : (cur ? 100 : 0);
  const cls = Math.abs(diff) < 1e-9 ? 'flat' : ((diff > 0) !== !!invert ? 'good' : 'bad');
  return el('span', 'pill ' + cls, (diff > 0 ? '▲ ' : diff < 0 ? '▼ ' : '') + Math.abs(pct).toFixed(1) + '%');
}
function homeDeltaRow(cur, prev, unit, invert, than, dec) {
  const row = el('div', 'kpi-delta');
  if (prev === null || prev === undefined) { row.appendChild(el('span', 'muted', 'No comparison')); return row; }
  const diff = cur - prev;
  const cls = Math.abs(diff) < 1e-9 ? 'flat' : ((diff > 0) !== !!invert ? 'good' : 'bad');
  const sign = diff > 0 ? '+' : diff < 0 ? '-' : '';
  const amount = el('span', 'pill ' + cls, sign + homeFmt(Math.abs(diff), dec || 0) + (unit === 'money' ? ' SAR' : ''));
  amount.dir = 'ltr';
  row.append(homeEvo(cur, prev, invert), amount, el('span', 'kpi-than', than));
  return row;
}
function homeKpi(title, big, cur, prev, unit, than, opt = {}) {
  const c = el('div', 'kpi' + (opt.hi ? ' kpi-hi' : ''));
  c.appendChild(el('div', 'kpi-title', title));
  const v = el('div', 'kpi-value'); v.dir = 'ltr';
  if (unit === 'money' && !opt.noCur) v.appendChild(el('small', '', 'SAR'));
  v.appendChild(document.createTextNode(big));
  if (opt.sub) v.appendChild(el('span', 'kpi-chip', opt.sub));
  c.appendChild(v);
  c.appendChild(homeDeltaRow(cur, prev, unit, opt.invert, than, opt.dec));
  return c;
}
function homeSelect(label, opts, value, onPick) {
  const w = el('label', 'home-sel');
  w.appendChild(el('span', '', label));
  const s = document.createElement('select');
  opts.forEach(([k, t]) => s.appendChild(new Option(t, k)));
  s.value = value;
  s.onchange = () => onPick(s.value);
  w.appendChild(s);
  return w;
}
function homeSeg(opts, value, onPick) {
  const w = el('div', 'home-seg');
  opts.forEach(([k, t]) => {
    const b = el('button', k === value ? 'on' : '', t); b.type = 'button';
    b.onclick = () => onPick(k);
    w.appendChild(b);
  });
  return w;
}
function homePlatIcon(k, name) {
  const img = document.createElement('img');
  img.src = 'images/' + k + '.png'; img.alt = name;
  img.onerror = () => { img.style.display = 'none'; };
  return img;
}
function homeChips() {
  const w = el('div', 'home-chips');
  w.appendChild(el('span', 'muted', 'Show from'));
  HOME_PLATS.forEach(([k, name, color]) => {
    const on = homePlats.size === 0 || homePlats.has(k);
    const b = el('button', 'plat-chip' + (on ? ' on' : ''));
    b.type = 'button'; b.title = name; b.style.setProperty('--c', color);
    b.appendChild(homePlatIcon(k, name));
    b.onclick = () => {
      if (homePlats.has(k)) homePlats.delete(k); else homePlats.add(k);
      if (homePlats.size === HOME_PLATS.length) homePlats.clear();
      render();
    };
    w.appendChild(b);
  });
  return w;
}
function homeTable(heads, rows, rightFrom) {
  const t = el('table', 'orders home-table');
  const hr = el('tr');
  heads.forEach((h, i) => hr.appendChild(el('th', i >= rightFrom ? 'r' : '', h)));
  const th = el('thead'); th.appendChild(hr); t.appendChild(th);
  const tb = el('tbody');
  if (!rows.length) {
    const tr = el('tr'), td = el('td', 'muted', 'No orders for this selection yet.');
    td.colSpan = heads.length; tr.appendChild(td); tb.appendChild(tr);
  }
  rows.forEach(r => {
    const tr = el('tr');
    r.forEach((c, i) => {
      const td = el('td', i >= rightFrom ? 'r' : '');
      if (c instanceof Node) td.appendChild(c); else td.textContent = String(c);
      tr.appendChild(td);
    });
    tb.appendChild(tr);
  });
  t.appendChild(tb);
  const wrap = el('div', 'table-scroll'); wrap.appendChild(t);
  return wrap;
}
function homeChart(root, base) {
  const today = homeDayStart(Date.now()), days = [];
  for (let i = 13; i >= 0; i--) {
    const s = today - i * HOME_DAY;
    const v = base.filter(o => group(o.status) !== 'cancelled' && homeInRange(o, { s, e: s + HOME_DAY }))
                  .reduce((t, o) => t + (Number(o.amount) || 0), 0);
    days.push([s, v]);
  }
  const max = Math.max(1, ...days.map(d => d[1]));
  const box = el('div', 'home-chart');
  box.appendChild(el('h3', '', 'Revenue per day (last 14 days)'));
  const bars = el('div', 'bars');
  days.forEach(([s, v]) => {
    const col = el('div', 'bar-col');
    col.title = new Date(s).toLocaleDateString('en-GB') + ': ' + homeFmt(v) + ' SAR';
    const wrap = el('div', 'bar-wrap'), b = el('div', 'bar');
    b.style.height = Math.max(2, v / max * 100) + '%';
    wrap.appendChild(b);
    col.append(el('span', 'bar-val', v ? homeFmt(v) : ''), wrap, el('span', 'bar-day', String(new Date(s).getDate())));
    bars.appendChild(col);
  });
  box.appendChild(bars);
  root.appendChild(box);
}

function renderHome() {
  const host = document.getElementById('view-home');
  let root = document.getElementById('home-root');
  if (!root) { host.innerHTML = ''; root = el('div', 'home2'); root.id = 'home-root'; host.appendChild(root); }
  root.innerHTML = '';
  const platOk = o => homePlats.size === 0 || homePlats.has((o.store || '').toLowerCase());
  const base = byPlace(orders.filter(platOk));
  const refs = byPlace(refunds.filter(platOk));
  const R = homeRange(), C = homeCmpRange(R);
  const curO = base.filter(o => homeInRange(o, R));
  const prevO = C ? base.filter(o => homeInRange(o, C)) : null;
  const A = homeAgg(curO), B = prevO ? homeAgg(prevO) : null;
  const refA = homeRefundSum(refs.filter(o => homeInRange(o, R)));
  const refB = C ? homeRefundSum(refs.filter(o => homeInRange(o, C))) : null;
  const than = homeCmp === 'week' ? 'Than last week' : HOME_THAN[homeFrom];
  const prevLabel = homeCmp === 'none' ? '-' : (homeCmp === 'week' ? 'Last week' : HOME_PREV_LABEL[homeFrom]);
  const curLabel = (HOME_FROM.find(x => x[0] === homeFrom) || [0, ''])[1];
  const nBranches = new Set(base.map(o => branchOf(o) || restOf(o)).filter(Boolean)).size;
  const save = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };

  const bar = el('div', 'home-toolbar');
  bar.append(
    homeSelect('Show from', HOME_FROM, homeFrom, v => { homeFrom = v; save('hubHomeFrom', v); render(); }),
    homeSelect('Compare to', HOME_CMP, homeCmp, v => { homeCmp = v; save('hubHomeCmp', v); render(); }));
  root.appendChild(bar);
  root.appendChild(el('h1', 'home-title', `${HOME_TITLE[homeFrom]} results for ${nBranches} selected branch${nBranches === 1 ? '' : 'es'}`));
  root.appendChild(el('div', 'home-sub', '360° view of your restaurant revenue and profits'));

  const row = el('div', 'home-row');
  row.append(homeChips(), homeSeg([['cards', 'Cards view'], ['chart', 'Chart view']], homeView, v => { homeView = v; render(); }));
  root.appendChild(row);

  if (homeView === 'chart') {
    homeChart(root, base);
  } else {
    const avgA = A.n ? A.gmv / A.n : 0, avgB = B ? (B.n ? B.gmv / B.n : 0) : null;
    const pctA = A.gmv ? Math.round(A.promo / A.gmv * 100) : 0;
    const g = el('div', 'kpi-grid');
    g.append(
      homeKpi('Revenue (GMV)', homeFmt(A.gmv), A.gmv, B && B.gmv, 'money', than, { hi: true }),
      homeKpi('Real sales', homeFmt(A.real), A.real, B && B.real, 'money', than),
      homeKpi('Orders', homeFmt(A.n), A.n, B && B.n, 'count', than),
      homeKpi('Avg. basket', homeFmt(avgA, 2), avgA, avgB, 'money', than, { dec: 2 }),
      homeKpi('Accrued discount', pctA + '%', A.promo, B && B.promo, 'money', than, { noCur: true, sub: homeFmt(A.promo) + ' SAR of revenue', invert: true }),
      homeKpi('Platform revenue', homeFmt(A.earn), A.earn, B && B.earn, 'money', than),
      homeKpi('Food cost', homeFmt(A.cost), A.cost, B && B.cost, 'money', than, { invert: true }),
      homeKpi('Contribution margin', homeFmt(A.net), A.net, B && B.net, 'money', than),
      homeKpi('Cancelled orders', homeFmt(A.cancelled), A.cancelled, B && B.cancelled, 'count', than, { invert: true }),
      homeKpi('Refunds', homeFmt(refA), refA, refB, 'money', than, { invert: true }));
    root.appendChild(g);
  }

  const sec = el('div', 'home-sec');
  const head = el('div', 'home-sec-head');
  head.append(el('span', 'home-sec-title', 'Overview per'),
              homeSeg([['brands', 'Brands'], ['branches', 'Branches']], homeBy, v => { homeBy = v; render(); }));
  sec.appendChild(head);
  const tables = el('div', 'home-tables');

  const totalGmv = A.gmv;
  const prow = HOME_PLATS.filter(p => homePlats.size === 0 || homePlats.has(p[0])).map(([k, name, color]) => {
    const isK = o => (o.store || '').toLowerCase() === k;
    const a = homeAgg(curO.filter(isK)).gmv, b = prevO ? homeAgg(prevO.filter(isK)).gmv : null;
    const nb = new Set(base.filter(isK).map(o => branchOf(o) || restOf(o)).filter(Boolean)).size;
    const nm = el('span', 'plat-name'); nm.append(homePlatIcon(k, name), document.createTextNode(name));
    return { a, color, row: [el('span', 'pill share', (totalGmv ? Math.round(a / totalGmv * 100) : 0) + '%'), nm,
      el('span', 'badge-n', String(nb)), homeFmt(a) + ' SAR', b === null ? '-' : homeFmt(b) + ' SAR', homeEvo(a, b)] };
  });
  const pPanel = el('div', 'home-panel');
  pPanel.appendChild(el('h3', '', 'Total Revenue per platform'));
  pPanel.appendChild(homeTable(['Share', 'Platform', 'Branches', curLabel, prevLabel, 'Change'], prow.map(p => p.row), 3));
  const stack = el('div', 'stack');
  prow.filter(p => p.a > 0).forEach(p => {
    const s = el('div', 'seg', Math.round(p.a / totalGmv * 100) + '%');
    s.style.flex = String(p.a); s.style.background = p.color; stack.appendChild(s);
  });
  pPanel.appendChild(stack);

  const keyOf = o => homeBy === 'brands' ? (restOf(o) || '-') : (branchOf(o) || restOf(o) || '-');
  const grp = list => {
    const m = new Map();
    list.forEach(o => {
      if (group(o.status) === 'cancelled') return;
      const k = keyOf(o), x = m.get(k) || { gmv: 0, store: o.store };
      x.gmv += Number(o.amount) || 0; m.set(k, x);
    });
    return m;
  };
  const gc = grp(curO), gp = prevO ? grp(prevO) : null;
  const gv = (m, k) => (m && m.has(k)) ? m.get(k).gmv : 0;
  const keys = [...new Set([...gc.keys(), ...(gp ? gp.keys() : [])])].sort((x, y) => gv(gc, y) - gv(gc, x) || gv(gp, y) - gv(gp, x));
  const asMoney = homeUnit === 'money';
  const cell = (v, tot) => asMoney ? homeFmt(v) + ' SAR' : (tot ? (v / tot * 100).toFixed(1) + '%' : '0%');
  const brow = keys.slice(0, 25).map(k => {
    const a = gv(gc, k), b = gp ? gv(gp, k) : null;
    const st = ((gc.get(k) || (gp && gp.get(k)) || {}).store) || '';
    const nm = el('span', 'plat-name'), nmText = el('span', '', k); nmText.dir = 'auto';
    nm.append(el('span', 'avatar', k.slice(0, 2)), nmText, el('small', 'muted', STORE_NAMES[st] || st));
    return [nm, cell(a, A.gmv), b === null ? '-' : cell(b, B.gmv), homeEvo(a, b)];
  });
  const bPanel = el('div', 'home-panel');
  const bHead = el('div', 'home-panel-head');
  bHead.append(el('h3', '', 'Total Revenue per ' + (homeBy === 'brands' ? 'brand' : 'branch')),
               homeSeg([['money', 'SAR'], ['pct', '%']], homeUnit, v => { homeUnit = v; render(); }));
  bPanel.appendChild(bHead);
  bPanel.appendChild(homeTable([homeBy === 'brands' ? 'Brand' : 'Branch', curLabel, prevLabel, 'Change'], brow, 1));

  tables.append(pPanel, bPanel);
  sec.appendChild(tables);
  root.appendChild(sec);
}


const PAGE_SUB = {
  orders: 'Every order from your portals, with real sales, platform revenue and net revenue',
  refunds: 'Refund requests and their status',
  menu: 'Sales, food cost and cost of sales per dish',
  reports: 'Your own numbers and the portals\' figures',
  keeta: 'Pages read from the Keeta portal',
  register: 'Create hub users and link them to a portal account'
};
function setPageSub() {
  let sub = document.getElementById('page-sub');
  if (!sub) {
    sub = el('div', 'page-sub'); sub.id = 'page-sub';
    const top = document.querySelector('.topbar');
    if (top) top.insertAdjacentElement('afterend', sub);
  }
  sub.textContent = PAGE_SUB[view] || '';
  sub.style.display = PAGE_SUB[view] ? '' : 'none';
}

function render() {
  addLogoutButton();
  const adminLink = document.querySelector('#nav a[data-view="register"]');
  if (adminLink) adminLink.style.display = isAdminUser() ? '' : 'none';
  if (view === 'register' && auth.currentUser && !isAdminUser()) { view = 'home'; location.hash = '#home'; }
  const sf = document.getElementById('store-filter');
  if (sf) sf.style.display = (view === 'register' || view === 'home' || EXEC_VIEWS.includes(view)) ? 'none' : '';
  buildRestAlias();
  if (view === 'products') buildProductStores();
  buildPlaceFilter();
  updateBadges();
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('show', v.id === 'view-' + view));
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.view === view));
  document.querySelectorAll('#store-filter button').forEach(b => b.classList.toggle('active', b.dataset.store === store));
  document.getElementById('page-title').textContent = TITLES[view] || 'Home';
  setPageSub();
  if (view === 'home') renderHome();
  if (view === 'orders') renderOrders();
  if (view === 'refunds') renderRefunds();
  if (view === 'menu') renderMenu();
  if (view === 'products') renderProducts();
  if (view === 'reports') renderReports();
  window.hubData = { orders, refunds, userDocs, branchDocs: (typeof branchDocs !== 'undefined' ? branchDocs : []),
    isAdmin: isAdminUser(), orderMoney, group, branchOf, restOf, parseOrderTime, costForLine, qtyOf };
  if (typeof window.renderExecView === 'function') window.renderExecView(view);
  if (view === 'register') renderRegister();
}

function renderProducts() {
  const box = document.getElementById('view-products');
  if (!box) return;
  box.innerHTML = '';
  if (store === 'ninja') {
    const tabWrap = el('div');
    tabWrap.innerHTML = renderNinjaProductsTabsHtml(ninjaProductsSubTab);
    box.appendChild(tabWrap);
    mountNinjaProductsSubTabs(tabWrap, render);
    if (ninjaProductsSubTab === 'addons') {
      const addonBox = el('div');
      addonBox.innerHTML = renderNinjaAddonsTableHtml(ninjaAddonsCache);
      box.appendChild(addonBox);
      if (!ninjaAddonsLoaded && !ninjaAddonsFailed) loadNinjaAddonsDoc().then(() => {
        if (view === 'products' && store === 'ninja' && ninjaProductsSubTab === 'addons') renderProducts();
      });
      return;
    }
  }
  const say = text => box.appendChild(el('p', 'muted', text));
  const inPortal = byPortal(branchProducts), rows = filteredProducts(inPortal);
  if (!inPortal.length) {
    if (loadFailed.has('products')) return say('Could not load the products. Check your connection and permissions.');
    if (!loaded.has('products')) return say('Loading products…');
    return say(store === 'all' ? 'No products have been collected yet.' : `No products have been collected for ${STORE_NAMES[store] || store} yet.`);
  }
  const head = el('div', 'pf-head');
  head.append(el('span', 'pf-count', rows.length === inPortal.length ? `${rows.length} products` : `${rows.length} of ${inPortal.length} products`), ...productChips());
  box.appendChild(head);
  if (!rows.length) return say('No products match these filters.');

  const table = el('table', 'orders'), thead = el('thead'), hr = el('tr'), tbody = el('tbody');
  ['Item', 'Delivery app', 'Branch', 'Category', 'Main price', 'Price'].forEach((h, i) => hr.appendChild(el('th', i >= 4 ? 'r' : '', h)));
  thead.appendChild(hr); table.append(thead, tbody); box.appendChild(table);
  box.appendChild(paged('products', JSON.stringify([store, productStore, [...productBranches], productCat, productQuery, productMin, productMax, productSale, productSort]), rows, tbody, item => {
    const tr = el('tr'), mp = mainPrice(item);
    tr.append(
      el('td', '', item.name || '-'),
      el('td', '', STORE_NAMES[item.store] || item.store),
      el('td', 'branch', branchOf(item) || item.branchId || '-'),
      el('td', '', productCategory(item)),
      el('td', 'r was', mp ? sar(mp) : ''),
      el('td', 'r', sar(Number(item.price) || 0)));
    return tr;
  }));
}
document.querySelectorAll('#store-filter button').forEach(b => b.onclick = () => {
  store = b.dataset.store;
  menuCat = 'All';
  restFilter = 'all'; branchFilter = 'all'; branchSet.clear();
  clearProductPlace();
  try { localStorage.setItem('hubRest', 'all'); localStorage.setItem('hubBranch', 'all'); } catch (e) {}
  try { localStorage.setItem('hubStore', store); } catch (e) {}
  render();
  
});
document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => { tab = b.dataset.tab; render(); });
function route() { const h = location.hash.slice(1); view = TITLES[h] ? h : 'home'; closePanel(); render(); }
window.addEventListener('hashchange', route);
// ---------- register a hub user (Auth + users collection) ----------
const ADMIN_EMAIL = 'ahmed@gmail.com';
const REG_PORTALS = [['keeta', 'Keeta'], ['jahez', 'Jahez'], ['ninja', 'Ninja'], ['hungerstation', 'HungerStation']];
let regPortal = null;

async function createHubUser(email, password, portal) {
  const second = initializeApp(auth.app.options, 'registrar-' + Date.now());
  const a2 = getAuth(second);
  try {
    const cred = await createUserWithEmailAndPassword(a2, email, password);
    try {
      await setDoc(doc(db, 'users', cred.user.uid), {
        uid: cred.user.uid, email, portal, role: 'portal_user',
        createdAt: serverTimestamp(), createdBy: auth.currentUser ? auth.currentUser.email : ''
      });
    } catch (e) {
      await deleteUser(cred.user).catch(() => {});
      throw e;
    }
    return cred.user.uid;
  } finally {
    await signOut(a2).catch(() => {});
    await deleteApp(second).catch(() => {});
  }
}

function isAdminUser() {
  const u = auth.currentUser;
  return !!(u && u.email && u.email.toLowerCase() === String(ADMIN_EMAIL).toLowerCase());
}

let portalAccounts = [];
const pidOf = o => o.portalId || (o.store || '').toLowerCase();

function accountChoices(platform) {
  const m = {};
  portalAccounts.filter(a => a.platform === platform).forEach(a => { m[a.portalId] = a.name || a.portalId; });
  branchDocs.filter(b => b.platform === platform).forEach(b => { if (!m[b.portalId]) m[b.portalId] = b.portalId; });
  orders.filter(o => (o.store || '').toLowerCase() === platform).forEach(o => { const p = pidOf(o); if (!m[p]) m[p] = p; });
  return Object.entries(m).sort((x, y) => x[1].localeCompare(y[1]));
}
function branchChoices(portalId) {
  const real = branchDocs.filter(b => b.portalId === portalId && b.storeId !== 'unassigned')
    .map(b => [String(b.storeId), b.name || String(b.storeId)]);
  if (real.length) return real.sort((x, y) => x[1].localeCompare(y[1], 'ar'));
  const m = {};
  orders.filter(o => pidOf(o) === portalId && o.branchId).forEach(o => { m[o.branchId] = o.branch || o.restaurant || o.branchId; });
  return Object.entries(m).sort((x, y) => x[1].localeCompare(y[1], 'ar'));
}
async function addPortalAccount(platform, name) {
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
  if (!slug) throw new Error('Use English letters or numbers in the account name.');
  const portalId = platform + '_' + slug;
  await setDoc(doc(db, 'portal_accounts', portalId), { portalId, platform, name, createdAt: serverTimestamp() });
  portalAccounts.push({ portalId, platform, name });
  return portalId;
}

function renderRegister() {
  const box = document.getElementById('view-register');
  if (!box) return;
  const isAdmin = auth.currentUser && auth.currentUser.email === ADMIN_EMAIL;
  if (box.dataset.built === (isAdmin ? 'admin' : 'no')) return;
  box.dataset.built = isAdmin ? 'admin' : 'no';
  box.innerHTML = '';
  box.appendChild(el('h2', '', 'Regist user'));
  if (!isAdmin) { box.appendChild(el('p', 'muted', 'Only the admin can register users.')); return; }

  box.appendChild(el('p', 'muted', '1. Select the portal'));
  const pick = el('div', 'period-bar'); pick.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 16px';
  const form = el('div', 'card'); form.style.cssText = 'max-width:420px;padding:16px;display:none';
  REG_PORTALS.forEach(([k, name]) => {
    const b = el('button', 'dd-clear', name);
    b.onclick = () => {
      regPortal = k;
      [...pick.children].forEach(x => x.style.cssText = '');
      b.style.cssText = 'background:#111c3a;color:#fff';
      form.style.display = '';
      title.textContent = '2. Email and password for ' + name;
    };
    pick.appendChild(b);
  });
  box.appendChild(pick);

  const title = el('h3', '', '2. Email and password');
  const email = el('input', 'modal-input'); email.type = 'email'; email.placeholder = 'Email'; email.autocomplete = 'off'; email.dir = 'ltr';
  const pass = el('input', 'modal-input'); pass.type = 'password'; pass.placeholder = 'Password (6 characters or more)'; pass.autocomplete = 'new-password'; pass.dir = 'ltr';
  const msg = el('div', 'modal-error');
  const btn = el('button', 'btn-primary', 'Register');
  const ERR = { 'auth/email-already-in-use': 'This email is already registered.',
    'auth/invalid-email': 'The email is not valid.', 'auth/weak-password': 'The password is too weak (6 characters or more).',
    'permission-denied': 'Not allowed: check the Firestore rules and that you are signed in as the admin.' };
  btn.onclick = async () => {
    msg.style.color = ''; msg.textContent = '';
    if (!regPortal) { msg.textContent = 'Select a portal first.'; return; }
    if (!email.value.trim() || !pass.value) { msg.textContent = 'Enter the email and the password.'; return; }
    btn.disabled = true; btn.textContent = 'Registering…';
    try {
      await createHubUser(email.value.trim(), pass.value, regPortal);
      msg.style.color = '#1e9e4a'; msg.textContent = 'User created for ' + regPortal + '.';
      email.value = ''; pass.value = '';
    } catch (e) {
      msg.textContent = ERR[e.code] || ('Failed: ' + (e.message || e.code));
    }
    btn.disabled = false; btn.textContent = 'Register';
  };
  form.append(title, email, pass, msg, btn);
  box.appendChild(form);
}

// ---------- live data from Firestore ----------
let unsubs = [], refreshTimer = null;
function refreshSoon() {
  clearTimeout(refreshTimer);
  refreshTimer = setTimeout(() => {
    if (document.getElementById('cost-dialog')) { updateBadges(); return; }
    render();
  }, 300);
}
const GROUPED = ['orders', 'refunds', 'products', 'menu'];
const NESTED_PLATFORMS = ['keeta', 'jahez'];
let myUser = null, branchDocs = [], BRANCH_NAME = {};
let flatMenu = [], branchProducts = [];
// route() draws the page while this file is still loading, so everything a view reads must be declared above it.
let ninjaProductsSubTab = 'products';   // 'products' | 'addons'
let ninjaAddonsCache = [], ninjaAddonsLoaded = false, ninjaAddonsFailed = false;
const loaded = new Set(), loadFailed = new Set();   // names of the live collections

const inferPortalFromPath = p => {
  const m = String(p || '').match(/^portals\/([^/]+)\//);
  if (!m) return '';
  return m[1].split('_')[0].toLowerCase();
};

async function loadMe() {
  myUser = null;
  if (!auth.currentUser || isAdminUser()) return;
  try {
    const snap = await getDoc(doc(db, 'users', auth.currentUser.uid));
    myUser = snap.exists() ? snap.data() : null;
    if (myUser) setBranchDocs((myUser.branchIds || []).map((id, i) => ({ storeId: String(id),
      name: (myUser.branchNames || [])[i] || String(id), portalId: myUser.portalId, platform: myUser.platform || myUser.portal })));
  } catch (e) { console.error('users document', e.message); }
}
function setBranchDocs(list) {
  branchDocs = list; BRANCH_NAME = {};
  list.forEach(b => { if (b.storeId) BRANCH_NAME[String(b.storeId)] = b.name; });
}
function keepDoc(d) {
  const x = d.data();
  const plat = String(x.store || x.platform || inferPortalFromPath(d.ref.path) || '').toLowerCase();
  return d.ref.path.startsWith('portals/') || !NESTED_PLATFORMS.includes(plat);
}
function groupQueries(name) {
  const g = collectionGroup(db, name);
  if (isAdminUser()) return [g];
  const u = myUser;
  if (!u || !u.portalId) return [];
  if (u.allBranches !== false || !(u.branchIds || []).length) return [query(g, where('portalId', '==', u.portalId))];
  return u.branchIds.map(b => query(g, where('portalId', '==', u.portalId), where('branchId', '==', b)));
}
function sub(name, fn) {
  const toRow = d => ({ ...d.data(), __id: d.id, __path: d.ref.path });
  const failed = err => { console.error('Firestore', name, err.message); loadFailed.add(name); refreshSoon(); };
  if (!GROUPED.includes(name)) {
    unsubs.push(onSnapshot(collection(db, name),
      snap => { loaded.add(name); fn(snap.docs.map(toRow)); refreshSoon(); }, failed));
    return;
  }
  const qs = groupQueries(name), parts = new Map();
  qs.forEach((q, i) => unsubs.push(onSnapshot(q,
    snap => { parts.set(i, snap.docs.filter(keepDoc).map(toRow)); loaded.add(name); fn([...parts.values()].flat()); refreshSoon(); }, failed)));
  if (!qs.length) { loaded.add(name); fn([]); }
}
function rebuildMenu() {
  const moved = new Set(branchProducts.map(i => String(i.store || '').toLowerCase()).filter(Boolean));
  menuItems = [...flatMenu.filter(i => !moved.has(String(i.store || '').toLowerCase())), ...branchProducts];
}
function startLive() {
  stopLive();
  if (isAdminUser()) sub('users', docs => { userDocs = docs; });
  if (isAdminUser()) unsubs.push(onSnapshot(collectionGroup(db, 'branches'),
    snap => { setBranchDocs(snap.docs.map(d => d.data())); refreshSoon(); },
    err => console.error('Firestore branches', err.message)));
  sub('orders', docs => { orders = docs; });
  sub('refunds', docs => {
    refunds = docs.sort((a, b) => String(b.when || '').localeCompare(String(a.when || '')));
    const t = docs.map(d => d.saved_at && d.saved_at.toDate ? d.saved_at.toDate() : null).filter(Boolean);
    refundsUpdated = t.length ? new Date(Math.max(...t)).toLocaleTimeString('en-GB') : null;
  });
  sub('overview', docs => { overview = {}; docs.forEach(d => { overview[d.store || d.__id] = d; }); });
  let nestedMenuItems = [], nestedProdItems = [];
  const syncBranchProducts = () => {
    branchProducts = [...nestedProdItems, ...nestedMenuItems];
    window.branchProducts = branchProducts;
    rebuildMenu();
  };
  const mapCatalogItem = (d, i, defaultStore) => {
    const pathPortal = inferPortalFromPath(d.__path);
    const st = String(
      i.store || d.store || d.platform || d.portalId || pathPortal || defaultStore || 'keeta'
    ).toLowerCase();
    const itemBranchId = String(i.branchId || d.branchId || d.storeId || '').trim();
    const firstArrBranch = Array.isArray(i.branches) && i.branches.length ? String(i.branches[0]).trim() : '';
    const resolvedBranch = String(i.branch || d.branch || (itemBranchId && BRANCH_NAME[itemBranchId]) || firstArrBranch || '').trim();
    return {
      ...i,
      name: i.name || i.title || i.itemName || i.dish || '',
      store: st,
      branch: resolvedBranch,
      branchId: itemBranchId,
      ownStore: String(i.restaurant || '').trim(),       // as the portal wrote it (Products page)
      restaurant: String(i.restaurant || resolvedBranch || '').replace(/\s*[(（][^()（）]*[)）]\s*$/, '').trim()
    };
  };
  const mapCatalogDoc = (d, defaultStore) => {
    if (Array.isArray(d.items) && d.items.length) {
      return d.items.map(i => mapCatalogItem(d, i, defaultStore));
    }
    if (d.name || d.title || d.itemName || d.dish) {
      return [mapCatalogItem(d, d, defaultStore)];
    }
    return [];
  };
  sub('menu', docs => {
    const flatDocs = docs.filter(d => !String(d.__path || '').startsWith('portals/') && d.portalId !== 'ninja' && d.platform !== 'ninja');
    const nestedDocs = docs.filter(d => !flatDocs.includes(d));
    flatMenu = flatDocs.flatMap(d => Array.isArray(d.items) ? d.items.map(i => ({ ...i, store: String(i.store || d.store || d.__id || '').toLowerCase() })) : (d.name || d.title ? [{ ...d, store: String(d.store || d.platform || d.portalId || d.__id || '').toLowerCase() }] : []));
    nestedMenuItems = nestedDocs.flatMap(d =>
      mapCatalogDoc(d, inferPortalFromPath(d.__path) || d.store || d.platform || d.portalId || 'ninja')
    );
    syncBranchProducts();
  });
  sub('products', docs => {
    nestedProdItems = docs.flatMap(d =>
      mapCatalogDoc(d, inferPortalFromPath(d.__path) || d.store || d.platform || d.portalId || 'keeta')
    );
    syncBranchProducts();
  });
  sub('keeta_performance', docs => { perf = docs[0] || {}; });
  sub('food_costs', docs => { foodCost = {}; docs.forEach(d => { foodCost[`${d.store}|${d.name}`] = d.cost; }); });
  for (const s of ['keeta', 'hungerstation', 'ninja', 'jahez'])
    sub(`${s}_sections`, docs => {
      const m = {}; docs.forEach(d => { m[d.name || d.__id] = d; });
      allSections[s] = m;
      if (s === 'keeta') sections = m;
    });
}
function stopLive() { unsubs.forEach(u => u()); unsubs = []; loaded.clear(); loadFailed.clear(); }

// ---------- login screen ----------
// ---------- logout button ----------
function addLogoutButton() {
  if (!auth.currentUser) return;
  if (document.getElementById('logout-btn')) return;
  const b = el('button', 'logout-btn', 'Log out');
  b.id = 'logout-btn'; b.type = 'button'; b.title = 'Sign out of ' + (auth.currentUser.email || 'this account');
  b.onclick = async () => {
    b.disabled = true;
    try {
      await signOut(auth);
      location.hash = '#home';
    } catch (e) {
      b.disabled = false;
      alert('Could not sign out. Check your connection and try again.');
    }
  };
  const anchor = document.getElementById('user-box');
  if (anchor && anchor.parentNode) anchor.insertAdjacentElement('afterend', b);
  else (document.querySelector('.topbar') || document.body).appendChild(b);
}

function showLogin() {
  if (document.getElementById('login-back')) return;
  const back = el('div', 'login-screen'); back.id = 'login-back';

  const brand = el('div', 'login-brand');
  brand.append(el('div', 'login-logo', 'RH'), el('h1', '', 'Restaurant Hub'),
    el('p', '', 'All your delivery portals in one dashboard.'));
  const pts = el('ul', 'login-points');
  ['Orders and refunds from every portal', 'Real sales and net revenue per branch', 'Live data, updated automatically']
    .forEach(t => pts.appendChild(el('li', '', t)));
  brand.appendChild(pts);

  const panel = el('div', 'login-panel');
  const card = el('div', 'login-card');
  card.append(el('h2', '', 'Welcome back'), el('p', 'login-sub', 'Sign in to your account'));

  const field = (label, input) => { const w = el('label', 'login-field'); w.append(el('span', '', label), input); return w; };
  const email = document.createElement('input');
  email.type = 'email'; email.autocomplete = 'username'; email.placeholder = 'you@example.com'; email.dir = 'ltr';
  const pass = document.createElement('input');
  pass.type = 'password'; pass.autocomplete = 'current-password'; pass.placeholder = 'Password'; pass.dir = 'ltr';
  const eye = el('button', 'login-eye', 'Show'); eye.type = 'button';
  eye.onclick = () => { const show = pass.type === 'password'; pass.type = show ? 'text' : 'password'; eye.textContent = show ? 'Hide' : 'Show'; };
  const passWrap = el('div', 'login-pass'); passWrap.append(pass, eye);
  const passField = el('label', 'login-field'); passField.append(el('span', '', 'Password'), passWrap);

  const msg = el('div', 'login-msg');
  const go = el('button', 'login-btn', 'Sign in'); go.type = 'button';
  const forgot = el('button', 'login-link', 'Forgot password?'); forgot.type = 'button';

  const ERR = { 'auth/invalid-credential': 'Wrong email or password.', 'auth/wrong-password': 'Wrong email or password.',
    'auth/user-not-found': 'Wrong email or password.', 'auth/invalid-email': 'The email is not valid.',
    'auth/too-many-requests': 'Too many attempts. Try again in a few minutes.', 'auth/network-request-failed': 'No connection. Check your internet.' };
  const say = (t, ok) => { msg.textContent = t; msg.className = 'login-msg' + (ok ? ' ok' : ''); };

  const submit = async () => {
    say('');
    if (!email.value.trim() || !pass.value) { say('Enter your email and password.'); return; }
    go.disabled = true; go.textContent = 'Signing in…';
    try { await signInWithEmailAndPassword(auth, email.value.trim(), pass.value); }
    catch (e) { say(ERR[e.code] || 'Could not sign in.'); }
    go.disabled = false; go.textContent = 'Sign in';
  };
  go.onclick = submit;
  card.onkeydown = e => { if (e.key === 'Enter') submit(); };
  forgot.onclick = async () => {
    if (typeof sendPasswordResetEmail !== 'function') { say('Ask the admin to reset your password.'); return; }
    if (!email.value.trim()) { say('Type your email first, then press Forgot password.'); return; }
    try { await sendPasswordResetEmail(auth, email.value.trim()); say('If this email is registered, a reset link was sent.', true); }
    catch (e) { say(ERR[e.code] || 'Could not send the reset email.'); }
  };

  card.append(field('Email', email), passField, msg, go, forgot);
  panel.appendChild(card);
  back.append(brand, panel);
  document.body.appendChild(back);
  email.focus();
}
function hideLogin() { const b = document.getElementById('login-back'); if (b) b.remove(); }

route();
onAuthStateChanged(auth, user => {
  if (user) { hideLogin(); loadMe().then(() => { startLive(); render(); }); }
  else { stopLive(); const lb = document.getElementById('logout-btn'); if (lb) lb.remove(); showLogin(); }
});

function renderBranchesSection(rows = []) {
  const countEl = document.getElementById('branches-count');
  const brandEl = document.getElementById('branches-brand-id');
  const updatedEl = document.getElementById('branches-updated');
  const gridEl = document.getElementById('branches-cards');
  if (!countEl || !brandEl || !gridEl) return;

  const byBranch = new Map();
  let brandId = '';
  let latestUpdated = '';

  for (const r of rows) {
    if (!brandId && (r.brandId || r.brand_id)) {
      brandId = String(r.brandId || r.brand_id);
    }
    if (r.updated && String(r.updated) > latestUpdated) {
      latestUpdated = String(r.updated);
    }

    const name = String(r.branch || r.name || '').trim();
    if (!name) continue;

    const itemCount = Array.isArray(r.items)
      ? r.items.length
      : Number(r.itemCount ?? r.itemsCount ?? 0);

    const existing = byBranch.get(name) || { name, items: 0, updated: '' };
    existing.items += Number.isFinite(itemCount) ? itemCount : 0;
    if (r.updated && String(r.updated) > existing.updated) {
      existing.updated = String(r.updated);
    }
    byBranch.set(name, existing);
  }

  const branches = [...byBranch.values()];
  countEl.textContent = String(branches.length);
  brandEl.textContent = brandId || '—';
  if (updatedEl) {
    updatedEl.textContent = latestUpdated ? `Updated ${latestUpdated}` : '';
  }

  gridEl.innerHTML = '';
  for (const b of branches) {
    const card = document.createElement('div');
    card.className = 'branch-card';

    const title = document.createElement('div');
    title.className = 'branch-name';
    title.dir = 'auto';
    title.textContent = b.name;

    const meta = document.createElement('div');
    meta.className = 'branch-meta';
    meta.textContent = `${b.items} items${b.updated ? ` · ${b.updated}` : ''}`;

    card.append(title, meta);
    gridEl.appendChild(card);
  }
}
const NS = 'http://www.w3.org/2000/svg';
const $ = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined) e.textContent = x; return e; };
const S = (t, a = {}, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
const fmt = (n, d = 0) => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const execSar = n => fmt(n) + ' ر.س';
const APPS = { keeta: ['كيتا', '#f5c451'], hunger: ['هنقرستيشن', '#ff7a14'], jahez: ['جاهز', '#ef4358'], ninja: ['نينجا', '#8564e8'] };
const nrm = t => String(t || '').toLowerCase().replace(/\s+/g, ' ').trim();

const APP_ROWS = [
  ['keeta', 341160, 5074, 68232, 39840], ['hunger', 256390, 3861, 53842, 32110],
  ['jahez', 198740, 2942, 39748, 21480], ['ninja', 132430, 1963, 26486, 13960]];
const DAYS = ['1 أكتوبر', '2 أكتوبر', '3 أكتوبر', '4 أكتوبر', '5 أكتوبر', '6 أكتوبر', '7 أكتوبر'];
const SALES = [28500, 31500, 29500, 35000, 33000, 38500, 41000];
const PROFIT = [10500, 12000, 10800, 13800, 12500, 14800, 15800];
const FOOD_COST_TOTAL = 263756;
const ITEMS0 = [
  { name: 'دبل بيفو ميل', app: 'keeta', branch: 'الصفا', qty: 840, sales: 52920, cost: 16346 },
  { name: 'كرنشي ميل كومبو', app: 'hunger', branch: 'النسيم', qty: 721, sales: 47586, cost: 14031 },
  { name: 'ناشفيل كرنشي', app: 'jahez', branch: 'الروضة', qty: 615, sales: 38130, cost: 12177 },
  { name: 'فاير بوكس', app: 'ninja', branch: 'المرجان', qty: 492, sales: 34440, cost: 11070 },
  { name: 'ماتيلدا كيك', app: 'keeta', branch: 'العوالي', qty: 376, sales: 18424, cost: 6768 },
  { name: 'بيفو كلاسيك', app: 'hunger', branch: 'الطايف', qty: 331, sales: 17543, cost: 5969 }];

const smooth = pts => {
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 1; i < pts.length; i++) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], mx = (x0 + x1) / 2; d += ` C${mx},${y0} ${mx},${y1} ${x1},${y1}`; }
  return d;
};
function axes(svg, W, H, L, R, T, B, max, ticks) {
  for (let i = 0; i <= ticks; i++) {
    const v = max / ticks * i, y = H - B - (H - T - B) * (v / max);
    S('line', { x1: L, x2: W - R, y1: y, y2: y, stroke: '#1d2b47', 'stroke-dasharray': '4 4' }, svg);
    const tx = S('text', { x: L - 8, y: y + 4, 'text-anchor': 'end' }, svg); tx.textContent = fmt(v);
  }
}
function lineChart(host, labels, series, max) {
  const W = 640, H = 340, L = 56, R = 16, T = 16, B = 40;
  const svg = S('svg', { viewBox: `0 0 ${W} ${H}`, class: 'ex-svg' }, host);
  axes(svg, W, H, L, R, T, B, max, 4);
  const X = i => L + (W - L - R) * i / (labels.length - 1), Y = v => H - B - (H - T - B) * v / max;
  labels.forEach((t, i) => { const tx = S('text', { x: X(i), y: H - 14, 'text-anchor': 'middle' }, svg); tx.textContent = t; });
  series.forEach(s => {
    const pts = s.data.map((v, i) => [X(i), Y(v)]);
    if (s.area) S('path', { d: smooth(pts) + ` L${X(labels.length - 1)},${H - B} L${X(0)},${H - B} Z`, fill: '#12294a', opacity: .75 }, svg);
    S('path', { d: smooth(pts), fill: 'none', stroke: s.color, 'stroke-width': 2 }, svg);
  });
}
function donut(host, parts) {
  const svg = S('svg', { viewBox: '0 0 200 200', width: 230, height: 230 }, host);
  const r = 78, C = 2 * Math.PI * r, tot = parts.reduce((t, p) => t + p.v, 0) || 1;
  let off = 0;
  parts.forEach(p => {
    const len = p.v / tot * C;
    S('circle', { cx: 100, cy: 100, r, fill: 'none', stroke: p.c, 'stroke-width': 26, 'stroke-dasharray': `${Math.max(0, len - 3)} ${C}`,
                  'stroke-dashoffset': -off, transform: 'rotate(-90 100 100)' }, svg);
    off += len;
  });
}
function barChart(host, rows) {
  const W = 700, H = 330, L = 56, R = 12, T = 14, B = 44;
  const top = Math.max(1, ...rows.map(r => r.sales));
  const max = Math.ceil(top / 15000) * 15000 || 15000, svg = S('svg', { viewBox: `0 0 ${W} ${H}`, class: 'ex-svg' }, host);
  axes(svg, W, H, L, R, T, B, max, Math.max(1, max / 15000));
  const slot = (W - L - R) / Math.max(1, rows.length), bw = Math.min(34, slot / 3);
  const Y = v => H - B - (H - T - B) * v / max;
  rows.forEach((r, i) => {
    const cx = L + slot * (i + .5);
    S('rect', { x: cx - bw - 1, y: Y(r.sales), width: bw, height: H - B - Y(r.sales), fill: '#38a8ff' }, svg);
    S('rect', { x: cx + 1, y: Y(r.cost), width: bw, height: H - B - Y(r.cost), fill: '#f4a342' }, svg);
    const tx = S('text', { x: cx, y: H - 18, 'text-anchor': 'middle' }, svg); tx.textContent = r.name;
  });
}

function head(box, title, sub) {
  const h = $('div', 'ex-head'), l = $('div');
  l.append($('h2', '', title), $('p', '', sub));
  const t = $('div', 'ex-tools');
  t.append($('span', 'ex-badge', 'وضع تجريبي'));
  h.append(l, t);
  box.appendChild(h);
  return t;
}
function kpi(t, v, s, c, sc) {
  const k = $('div', 'ex-kpi'); k.style.setProperty('--c', c); if (sc) k.style.setProperty('--s', sc);
  k.append($('div', 't', t), $('div', 'v', v), $('div', 's', s));
  return k;
}
function execCard(title, sub) {
  const c = $('div', 'ex-card'), h = $('div', 'ex-card-h'), b = $('div', 'ex-card-b');
  h.append($('h3', '', title)); if (sub) h.append($('p', '', sub));
  c.append(h, b);
  return [c, b];
}
const ICON = {
  bell: '<svg viewBox="0 0 24 24"><path d="M6 9a6 6 0 1 1 12 0c0 5 2 6 2 7H4c0-1 2-2 2-7z"/><path d="M10 19a2 2 0 0 0 4 0"/></svg>',
  phone: '<svg viewBox="0 0 24 24"><rect x="7" y="2" width="10" height="20" rx="2"/><circle cx="12" cy="18" r=".8"/></svg>',
  up: '<svg viewBox="0 0 24 24"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg>'
};

function renderDash(box) {
  box.innerHTML = '';
  const tools = head(box, 'لوحة التحكم', 'نظرة عامة على المبيعات والربح من كل التطبيقات');
  const rf = $('button', 'ex-btn', 'تحديث'); rf.onclick = () => renderDash(box); tools.appendChild(rf);

  const sales = APP_ROWS.reduce((t, r) => t + r[1], 0), orders = APP_ROWS.reduce((t, r) => t + r[2], 0);
  const conv = APP_ROWS.reduce((t, r) => t + (r[1] - r[3] - r[4]), 0), net = conv - FOOD_COST_TOTAL;
  const k = $('div', 'ex-kpis');
  k.append(
    kpi('إجمالي المبيعات', execSar(sales), '↑ 12.4% عن الفترة السابقة', '#38a8ff'),
    kpi('عدد الطلبات', fmt(orders), `متوسط الطلب ${fmt(sales / orders)} ر.س`, '#8564e8'),
    kpi('المحوّل من التطبيقات', execSar(conv), 'بعد الاستقطاعات', '#3ddc97'),
    kpi('تكلفة الأصناف المباعة', execSar(FOOD_COST_TOTAL), `Food Cost ${fmt(FOOD_COST_TOTAL / sales * 100, 1)}%`, '#f4a342', '#ff7a93'),
    kpi('صافي الربح', execSar(net), `هامش ${fmt(net / sales * 100, 1)}%`, '#3ddc97'));
  box.appendChild(k);

  const g1 = $('div', 'ex-grid');
  const [c1, b1] = execCard('اتجاه المبيعات والربح', 'حركة آخر 7 أيام');
  lineChart(b1, DAYS, [{ data: SALES, color: '#38a8ff', area: true }, { data: PROFIT, color: '#3ddc97' }], 60000);
  const [c2, b2] = execCard('نسبة مبيعات كل تطبيق', 'من المبيعات الإجمالية');
  const dn = $('div', 'ex-donut'), lg = $('div', 'ex-legend');
  const parts = APP_ROWS.map(r => ({ v: r[1], c: APPS[r[0]][1], n: APPS[r[0]][0] }));
  donut(dn, parts);
  parts.forEach(p => { const d = $('div'), s = $('span', 'dot'); s.style.setProperty('--c', p.c); d.append($('b', '', fmt(p.v / sales * 100, 1) + '%'), s, $('span', '', p.n)); lg.appendChild(d); });
  dn.appendChild(lg); b2.appendChild(dn);
  g1.append(c1, c2); box.appendChild(g1);

  const g2 = $('div', 'ex-grid');
  const [c3, b3] = execCard('التنبيهات الموجهة لتطبيق الجوال', 'حسب المستخدم والعميل والفرع ونوع الحدث');
  const al = $('div', 'ex-alerts');
  [['طلب جاهز لم يُقبل خلال 3 دقائق', 'حرج', 'جاهز · بيفو الصفا · إلى: مدير المطعم + مدير التشغيل'],
   ['طلب ملغي بعد بدء التحضير', 'عاجل', 'كيتا · تشكن إت النسيم · إلى: المالك + مدير الحسابات'],
   ['تم قبول تعويض الطلب', '', 'هنقرستيشن 1241895415 · السفرة العربية · إلى: المحاسب + المالكي']].forEach(([t, tag, d]) => {
    const a = $('div', 'ex-alert'); a.innerHTML = ICON.bell;
    const b = $('b', '', t); if (tag) b.append($('span', 'ex-tag', tag));
    a.append(b, $('small', '', d)); al.appendChild(a);
  });
  b3.appendChild(al);
  const [c4, b4] = execCard('تطبيق الجوال', 'مراقبة وتنبيهات وتصوير');
  const ph = $('div', 'ex-phone'); ph.innerHTML = ICON.phone;
  const tx = $('div'); tx.append($('b', '', 'مركز العمليات في جيبك'),
    $('p', '', 'طلبات حية، تنبيه قوي للمتأخر والملغي، تصوير الطلب، واعتماد الاعتراض.'), $('p', '', 'Push · صوت · اهتزاز · شريط الإشعارات'));
  ph.appendChild(tx); b4.appendChild(ph);
  g2.append(c3, c4); box.appendChild(g2);

  const [c5, b5] = execCard('أداء التطبيقات', 'المبيعات والطلبات ومتوسط الطلب والرسوم');
  b5.style.padding = 0;
  const sc = $('div', 'ex-scroll'), t = $('table', 'ex-table'), tr = $('tr');
  ['التطبيق', 'المبيعات', 'الطلبات', 'متوسط الطلب', 'العمولة', 'التوصيل', 'المحوّل'].forEach(h => tr.appendChild($('th', '', h)));
  const th = $('thead'); th.appendChild(tr); t.appendChild(th);
  const tb = $('tbody');
  APP_ROWS.forEach(([a, s, o, cm, dl]) => {
    const r = $('tr'), nm = $('span', 'app'), d = $('span', 'dot'); d.style.setProperty('--c', APPS[a][1]); nm.append(d, $('span', '', APPS[a][0]));
    const c0 = $('td'); c0.appendChild(nm); r.appendChild(c0);
    [execSar(s), fmt(o), fmt(s / o) + ' ر.س', execSar(cm), execSar(dl)].forEach(x => r.appendChild($('td', '', x)));
    r.appendChild($('td', 'good', execSar(s - cm - dl))); tb.appendChild(r);
  });
  t.appendChild(tb); sc.appendChild(t); b5.appendChild(sc); box.appendChild(c5);
}

const IS = { app: 'all', rows: ITEMS0.map(x => ({ ...x })), noCost: 12, msg: '', err: false };

function applyCosts(text) {
  const lines = text.replace(/\r/g, '').split('\n').map(l => l.trim()).filter(Boolean);
  let n = 0;
  lines.forEach(l => {
    const p = l.split(/[,;\t]/).map(x => x.trim().replace(/^"|"$/g, ''));
    const unit = parseFloat((p[1] || '').replace(/[^\d.]/g, ''));
    if (!p[0] || !(unit >= 0) || isNaN(unit)) return;
    IS.rows.forEach(r => { if (nrm(r.name) === nrm(p[0])) { r.unit = unit; r.cost = +(unit * r.qty).toFixed(2); n++; } });
  });
  IS.noCost = Math.max(0, IS.noCost - n);
  IS.err = n === 0;
  IS.msg = n ? `تم تحديث تكلفة ${n} صنف` : 'لم تتطابق أي أسماء. الملف: عمود الصنف ثم عمود تكلفة الحصة.';
}

function renderItems(box) {
  box.innerHTML = '';
  const tools = head(box, 'تحليل الأصناف', 'ديمو تفاعلي · البيانات تجريبية وليست مرتبطة بالمنصات');
  const rf = $('button', 'ex-btn', 'تحديث'); rf.onclick = () => { IS.rows = ITEMS0.map(x => ({ ...x })); IS.noCost = 12; IS.msg = ''; renderItems(box); };
  tools.appendChild(rf);

  const f = $('div', 'ex-filters');
  const sel = (label, opts, val, on) => {
    const w = $('label'); w.append($('span', '', label));
    const s = document.createElement('select');
    opts.forEach(([k, t]) => s.appendChild(new Option(t, k))); s.value = val; if (on) s.onchange = () => on(s.value); else s.disabled = true;
    w.appendChild(s); return w;
  };
  f.append(sel('العميل', [['all', 'جميع العملاء']], 'all'),
           sel('الفترة', [['7', '7 أيام']], '7'),
           sel('التطبيق', [['all', 'الكل'], ...Object.entries(APPS).map(([k, v]) => [k, v[0]])], IS.app, v => { IS.app = v; renderItems(box); }));
  f.appendChild($('div', 'note', 'الفلاتر تطبق على جميع المؤشرات'));
  box.appendChild(f);

  const rows = IS.rows.filter(r => IS.app === 'all' || r.app === IS.app);
  const sales = rows.reduce((t, r) => t + r.sales, 0), cost = rows.reduce((t, r) => t + r.cost, 0), qty = rows.reduce((t, r) => t + r.qty, 0);
  const k = $('div', 'ex-kpis');
  k.append(kpi('الأصناف المباعة', fmt(qty), 'كل الفروع', '#38a8ff'),
           kpi('مبيعات الأصناف', execSar(sales), 'بعد العروض', '#3ddc97'),
           kpi('تكلفة الأصناف', execSar(cost), 'من ملفات Food Cost', '#f4a342', '#ff7a93'),
           kpi('الأصناف دون تكلفة', fmt(IS.noCost), 'تحتاج استكمال', '#ef4358', '#ff7a93'));
  box.appendChild(k);

  const g = $('div', 'ex-grid');
  const [cu, bu] = execCard('رفع قائمة Food Cost', 'CSV: عمود الصنف ثم تكلفة الحصة الواحدة');
  const dz = $('div', 'ex-drop'); dz.innerHTML = ICON.up;
  dz.append($('b', '', 'اسحب ملف تكلفة الأصناف هنا'), $('p', '', 'يطابق النظام اسم الصنف ويعرض العناصر غير المتطابقة للمراجعة.'));
  const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.csv,.txt'; inp.style.display = 'none';
  const pick = $('button', 'ex-btn primary', 'اختيار ملف'); pick.onclick = () => inp.click();
  const read = file => { if (!file) return; const r = new FileReader(); r.onload = () => { applyCosts(String(r.result)); renderItems(box); }; r.readAsText(file, 'utf-8'); };
  inp.onchange = () => read(inp.files[0]);
  dz.ondragover = e => { e.preventDefault(); dz.classList.add('over'); };
  dz.ondragleave = () => dz.classList.remove('over');
  dz.ondrop = e => { e.preventDefault(); dz.classList.remove('over'); read(e.dataTransfer.files[0]); };
  dz.append(pick, inp);
  const msg = $('div', 'ex-msg' + (IS.err ? ' err' : ''), IS.msg);
  bu.append(dz, msg);
  const [cc, bc] = execCard('مبيعات الأصناف وتكلفتها');
  barChart(bc, rows);
  const lg = $('div', 'ex-leg');
  [['المبيعات', '#38a8ff'], ['التكلفة', '#f4a342']].forEach(([n, c]) => { const s = $('span'), d = $('span', 'dot'); d.style.setProperty('--c', c); s.append(d, document.createTextNode(n)); lg.appendChild(s); });
  bc.appendChild(lg);
  g.append(cc, cu); box.appendChild(g);

  const [ct, bt] = execCard('ربحية الأصناف', 'مقارنة المبيعات والتكلفة ومساهمة الصنف');
  bt.style.padding = 0;
  const sc = $('div', 'ex-scroll'), t = $('table', 'ex-table'), tr = $('tr');
  ['الصنف', 'التطبيق', 'الفرع', 'الكمية', 'المبيعات', 'التكلفة', 'الربح قبل رسوم التطبيق', 'Food Cost'].forEach(h => tr.appendChild($('th', '', h)));
  const th = $('thead'); th.appendChild(tr); t.appendChild(th);
  const tb = $('tbody');
  rows.slice().sort((a, b) => (b.sales - b.cost) - (a.sales - a.cost)).forEach(r => {
    const x = $('tr'), nm = $('span', 'app'), d = $('span', 'dot'); d.style.setProperty('--c', APPS[r.app][1]); nm.append(d, $('span', '', APPS[r.app][0]));
    const ca = $('td'); ca.appendChild(nm);
    x.append($('td', '', r.name), ca, $('td', '', r.branch), $('td', '', fmt(r.qty)), $('td', '', execSar(r.sales)), $('td', '', execSar(r.cost)),
             $('td', 'good', execSar(r.sales - r.cost)), $('td', '', fmt(r.cost / r.sales * 100, 1) + '%'));
    tb.appendChild(x);
  });
  t.appendChild(tb); sc.appendChild(t); bt.appendChild(sc); box.appendChild(ct);
}

window.renderExecView = view => {
  if (view === 'dash') { const b = document.getElementById('view-dash'); if (b) renderDash(b); }
  if (view === 'analysis') { const b = document.getElementById('view-analysis'); if (b && !b.querySelector('input[type=file]:focus')) renderItems(b); }
};


function escapeHubHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function loadNinjaAddonsDoc() {
  if (ninjaAddonsLoaded) return ninjaAddonsCache;
  try {
    const snap = await getDoc(doc(db, "portals", "ninja", "addons", "current"));
    const data = snap.exists() ? snap.data() : null;
    const rawItems = Array.isArray(data?.items)
      ? data.items
      : Array.isArray(data?.addons)
        ? data.addons
        : [];
    ninjaAddonsCache = rawItems;
    ninjaAddonsLoaded = true; ninjaAddonsFailed = false;
  } catch (err) {
    console.warn("ninja addons read failed:", err);
    ninjaAddonsCache = []; ninjaAddonsFailed = true;
  }
  return ninjaAddonsCache;
}

function renderNinjaProductsTabsHtml(activeTab = ninjaProductsSubTab) {
  const isProducts = activeTab !== "addons";
  return `
    <div class="hub-subtabs" role="tablist" aria-label="Ninja catalog sections" style="display:flex;gap:8px;margin:8px 0 14px;">
      <button
        type="button"
        role="tab"
        aria-selected="${isProducts}"
        data-ninja-tab="products"
        class="hub-subtab-btn ${isProducts ? "is-active active" : ""}"
      >Products</button>
      <button
        type="button"
        role="tab"
        aria-selected="${!isProducts}"
        data-ninja-tab="addons"
        class="hub-subtab-btn ${!isProducts ? "is-active active" : ""}"
      >Add-ons</button>
    </div>
  `;
}

function renderNinjaAddonsTableHtml(addons) {
  if (!Array.isArray(addons) || addons.length === 0) {
    return `
      <div class="hub-empty-state" style="padding:16px;opacity:0.8;">
        ${ninjaAddonsFailed ? 'Could not load the add-ons. Check your connection and permissions.'
          : ninjaAddonsLoaded ? 'No add-ons have been collected for Ninja yet.' : 'Loading add-ons…'}
      </div>
    `;
  }
  const rows = addons.map((item) => {
    const name = escapeHubHtml(item?.name ?? item?.title ?? "—");
    const group = escapeHubHtml(item?.group ?? item?.groupName ?? "Add-ons");
    const priceNum = Number(item?.price);
    const price = Number.isFinite(priceNum) ? `${priceNum.toFixed(2)} SAR` : "—";
    return `
      <tr>
        <td>${name}</td>
        <td>${group}</td>
        <td>${price}</td>
      </tr>
    `;
  }).join("");

  return `
    <table class="hub-table ninja-addons-table">
      <thead>
        <tr>
          <th>Add-on</th>
          <th>Group</th>
          <th>Price</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function mountNinjaProductsSubTabs(containerEl, rerenderProductsView) {
  if (!containerEl) return;
  containerEl.querySelectorAll("[data-ninja-tab]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const nextTab = btn.getAttribute("data-ninja-tab");
      if (!nextTab || nextTab === ninjaProductsSubTab) return;
      ninjaProductsSubTab = nextTab;
      if (nextTab === "addons" && !ninjaAddonsLoaded) {
        await loadNinjaAddonsDoc();
      }
      rerenderProductsView();
    });
  });
}