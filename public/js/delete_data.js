// Admin-only tool to delete documents in a selected Firestore section (top-level + nested portal paths).
import { db } from "./firebase-config.js";
import {
  collection,
  collectionGroup,
  getDocs,
  writeBatch,
  doc
} from "https://www.gstatic.com/firebasejs/10.14.0/firebase-firestore.js";

const SECTIONS = [
  { id: "menus_all",        label: "Menus & Products (products + menu + portals)", targets: ["products", "menu"], includeSections: true,  note: "Deletes top-level and portals/* docs in products & menu (+ *_sections)." },
  { id: "products",         label: "Products (منتجات الفروع)",                    targets: ["products"],         includeSections: false, note: "Top-level and portals/* docs in products." },
  { id: "menu",             label: "Menu / Items (الأصناف)",                        targets: ["menu"],             includeSections: false, note: "Top-level and portals/* docs in menu." },
  { id: "orders",           label: "Orders (الطلبات)",                             targets: ["orders"],           includeSections: false, note: "Top-level and portals/* docs in orders." },
  { id: "refunds",          label: "Refunds (الاستردادات)",                        targets: ["refunds"],          includeSections: false, note: "Top-level and portals/* docs in refunds." },
  { id: "order_proofs",     label: "Order Photos (صور الطلبات)",                   targets: ["order_proofs"],     includeSections: false, note: "Saved proof photos attached to orders." },
  { id: "branches",         label: "Branches (الفروع)",                            targets: ["branches"],         includeSections: false, note: "Portal branch lists." },
  { id: "report_schedules", label: "Report Schedules (الجدولة)",                   targets: ["report_schedules"], includeSections: false, note: "Saved report schedule toggles." }
];

const SECTION_COLS = ["keeta_sections", "hungerstation_sections", "ninja_sections", "jahez_sections"];

async function deleteRefsInBatches(refs, onStep) {
  let deleted = 0;
  for (let i = 0; i < refs.length; i += 400) {
    const chunk = refs.slice(i, i + 400);
    const batch = writeBatch(db);
    chunk.forEach(r => batch.delete(r));
    await batch.commit();
    deleted += chunk.length;
    if (onStep) onStep(deleted);
  }
  return deleted;
}

async function collectTargetRefs(colName) {
  const byPath = new Map();

  // 1. Top-level collection
  const topSnap = await getDocs(collection(db, colName));
  topSnap.docs.forEach(d => byPath.set(d.ref.path, d.ref));

  // 2. Nested portal subcollections (e.g. portals/{id}/{colName})
  if (["orders", "refunds", "products", "menu"].includes(colName)) {
    try {
      const grpSnap = await getDocs(collectionGroup(db, colName));
      grpSnap.docs.forEach(d => byPath.set(d.ref.path, d.ref));
    } catch (e) {
      console.warn("collectionGroup fallback for", colName, e.code || e.message);
    }
  }
  return [...byPath.values()];
}

async function deleteSection(sec, onProgress) {
  let total = 0;
  for (const colName of sec.targets) {
    while (true) {
      const refs = await collectTargetRefs(colName);
      if (!refs.length) break;
      const n = await deleteRefsInBatches(refs, d => onProgress && onProgress(total + d, colName));
      total += n;
    }
  }
  if (sec.includeSections) {
    for (const sc of SECTION_COLS) {
      while (true) {
        const snap = await getDocs(collection(db, sc));
        if (snap.empty) break;
        const refs = snap.docs.map(d => d.ref);
        const n = await deleteRefsInBatches(refs, d => onProgress && onProgress(total + d, sc));
        total += n;
      }
    }
  }
  return total;
}

function renderDeleteData(box) {
  box.innerHTML = "";
  const isAdmin = window.hubData && window.hubData.isAdmin;

  const head = document.createElement("div");
  head.className = "ex-head";
  head.innerHTML = `<div><h2>Delete Data</h2><p>Permanently remove documents (including portals/* paths) from the selected section</p></div>`;
  box.appendChild(head);

  if (!isAdmin) {
    const msg = document.createElement("p");
    msg.className = "ex-msg err";
    msg.textContent = "Admin only.";
    box.appendChild(msg);
    return;
  }

  const card = document.createElement("div");
  card.className = "ex-card";
  const body = document.createElement("div");
  body.className = "ex-card-b";

  const label = document.createElement("label");
  label.style.display = "block";
  label.style.marginBottom = "8px";
  label.textContent = "Select section to delete:";

  const select = document.createElement("select");
  select.className = "ex-search";
  select.style.maxWidth = "520px";
  SECTIONS.forEach(s => select.appendChild(new Option(s.label, s.id)));

  const note = document.createElement("p");
  note.style.color = "#7e8ba5";
  note.style.margin = "4px 0 16px";
  note.textContent = SECTIONS[0].note;

  const status = document.createElement("p");
  status.className = "ex-msg";
  status.style.marginTop = "12px";

  select.onchange = () => {
    const found = SECTIONS.find(s => s.id === select.value);
    note.textContent = found ? found.note : "";
    status.textContent = "";
    status.className = "ex-msg";
    status.style.color = "";
  };

  const btn = document.createElement("button");
  btn.className = "ex-btn";
  btn.style.cssText = "background:#3a1623;border-color:#6b1d33;color:#ff7a93;font-weight:600;padding:10px 20px;";
  btn.textContent = "Delete Selected Section";

  btn.onclick = async () => {
    const sec = SECTIONS.find(s => s.id === select.value);
    if (!sec) return;
    const typed = prompt(`Type "${sec.id}" to permanently delete ALL documents in ${sec.label}:`);
    if (typed !== sec.id) {
      status.className = "ex-msg";
      status.style.color = "";
      status.textContent = "Cancelled — nothing was deleted.";
      return;
    }

    btn.disabled = true;
    select.disabled = true;
    status.className = "ex-msg";
    status.style.color = "";
    status.textContent = `Deleting ${sec.id}...`;

    try {
      const count = await deleteSection(sec, (n, col) => {
        status.textContent = `Deleted ${n} doc(s) (latest: ${col})...`;
      });
      status.textContent = `Done. Deleted ${count} document(s) for "${sec.id}". Reloading view...`;
      status.style.color = "#3ddc97";
      setTimeout(() => location.reload(), 1000);
    } catch (e) {
      status.className = "ex-msg err";
      status.style.color = "";
      status.textContent = `Delete failed: ${e.code || e.message}`;
    } finally {
      btn.disabled = false;
      select.disabled = false;
    }
  };

  body.append(label, select, note, btn, status);
  card.appendChild(body);
  box.appendChild(card);
}

const prev = window.renderExecView;
window.renderExecView = view => {
  if (prev) prev(view);
  if (view === "deletedata") {
    const box = document.getElementById("view-deletedata");
    if (box) renderDeleteData(box);
  }
};
