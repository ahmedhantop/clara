// function statusColumn(raw) {
//     const s = (raw || '').toLowerCase();
//     if (s.includes('cancel') || s.includes('reject')) return 'col-cancelled';
//     if (s.includes('refund') || s.includes('return')) return 'col-refunded';
//     if (s.includes('complete') || s.includes('delivered')) return 'col-completed';
//     if (s.includes('pickup') || s.includes('picked') || s.includes('delivery') || s.includes('rider')) return 'col-out-for-delivery';
//     return 'col-pending';
// }

// function el(tag, cls, text) {
//     const e = document.createElement(tag);
//     if (cls) e.className = cls;
//     if (text !== undefined) e.textContent = text;
//     return e;
// }

// // ---- Store filter state ----
// let currentStore = 'all';
// try { currentStore = localStorage.getItem('storeFilter') || 'all'; } catch (e) {}
// let lastOrders = [];

// function setStore(store) {
//     currentStore = store;
//     try { localStorage.setItem('storeFilter', store); } catch (e) {}
//     render(lastOrders);
// }

// document.querySelectorAll('#store-filter button').forEach(btn => {
//     btn.addEventListener('click', () => setStore(btn.dataset.store));
// });

// function renderMeals(orders) {
//     const box = document.getElementById('meals-container');
//     box.innerHTML = '';
//     const withItems = orders.filter(o => (o.items || []).length);
//     if (!withItems.length) {
//         box.appendChild(el('p', '', 'No item details yet.'));
//         return;
//     }
//     withItems.forEach(order => {
//         const card = el('div', 'meal-order');
//         const head = el('div', 'meal-order-head');
//         head.appendChild(el('strong', '', `${order.store} · #${String(order.id).slice(-4)}`));
//         head.appendChild(el('span', 'meal-status', order.status || ''));
//         head.appendChild(el('span', 'meal-total', `${order.amount} SAR`));
//         card.appendChild(head);
//         if (order.note) card.appendChild(el('div', 'meal-note', `Note: ${order.note}`));

//         order.items.forEach(it => {
//             const row = el('div', 'meal-item');
//             row.appendChild(el('span', 'meal-qty', `${it.qty}x`));
//             row.appendChild(el('span', 'meal-name', it.name));
//             row.appendChild(el('span', 'meal-price', `SAR ${Number(it.price).toFixed(2)}`));
//             card.appendChild(row);
//             if (it.promo) card.appendChild(el('div', 'meal-promo', it.promo));
//             (it.options || []).forEach(op => {
//                 const orow = el('div', 'meal-option');
//                 orow.appendChild(el('span', 'meal-qty', `${op.qty}x`));
//                 orow.appendChild(el('span', 'meal-name', op.name));
//                 card.appendChild(orow);
//             });
//         });
//         box.appendChild(card);
//     });
// }

// function render(orders) {
//     const storeOf = o => (o.store || '').toLowerCase();

//     // Counts always use ALL orders
//     const counts = { keeta: 0, hungerstation: 0, jahez: 0, ninja: 0 };
//     orders.forEach(o => { if (storeOf(o) in counts) counts[storeOf(o)]++; });
//     for (const s of Object.keys(counts)) {
//         const c = document.getElementById('count-' + s);
//         if (c) c.innerText = counts[s];
//     }

//     // Filter buttons: active state + per-store counts
//     document.querySelectorAll('#store-filter button').forEach(btn => {
//         const s = btn.dataset.store;
//         btn.classList.toggle('active', s === currentStore);
//         btn.querySelector('.fcount').textContent = s === 'all' ? orders.length : (counts[s] || 0);
//     });

//     // Everything below shows only the selected store
//     const visible = currentStore === 'all' ? orders : orders.filter(o => storeOf(o) === currentStore);

//     const columns = {
//         'col-pending': 'Pending', 'col-out-for-delivery': 'Out for Delivery',
//         'col-completed': 'Completed', 'col-refunded': 'Refunds', 'col-cancelled': 'Cancelled'
//     };
//     for (const [id, title] of Object.entries(columns)) {
//         const c = document.getElementById(id);
//         if (c) c.innerHTML = `<h3>${title}</h3>`;
//     }

//     const storeLogos = {
//         keeta: '/static/images/keeta.png', hungerstation: '/static/images/hungerstation.png',
//         jahez: '/static/images/jahez.png', ninja: '/static/images/ninja.png'
//     };

//     visible.forEach(order => {
//         const card = el('div', 'order-card');
//         const logo = el('img', 'order-logo');
//         logo.src = storeLogos[storeOf(order)] || '/static/images/default.png';
//         logo.onerror = () => { logo.style.display = 'none'; };
//         const details = el('div', 'order-details');
//         details.appendChild(el('span', 'store-tag', order.store));
//         const p1 = el('p'); p1.appendChild(el('strong', '', `Order #${order.id}`));
//         details.appendChild(p1);
//         details.appendChild(el('p', '', `Customer: ${order.customer_name || 'N/A'}`));
//         details.appendChild(el('p', '', `Amount: ${order.amount} SAR`));
//         card.append(logo, details);
//         const col = document.getElementById(statusColumn(order.status)) || document.getElementById('col-pending');
//         col.appendChild(card);
//     });

//     renderMeals(visible);
// }

// async function fetchOrdersData() {
//     try {
//         lastOrders = await (await fetch('/api/orders')).json();
//         render(lastOrders);
//     } catch (err) {
//         console.error('Failed to load orders dashboard:', err);
//     }
// }

// fetchOrdersData();
// setInterval(fetchOrdersData, 30000);