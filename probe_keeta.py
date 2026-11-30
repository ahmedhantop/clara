from playwright.sync_api import sync_playwright
import os, requests

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
URL = "https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list"
FLASK = "http://127.0.0.1:5001/api/orders"

JS = r"""() => {
  const out = [], seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const id = n.textContent.trim();
    if (!/^\d{16}$/.test(id) || seen.has(id)) continue;
    let el = n.parentElement;
    for (let i = 0; i < 10 && el; i++) {
      if (/SAR\s*[\d.,]+/.test(el.innerText)) break;
      el = el.parentElement;
    }
    if (!el) continue;
    const lines = el.innerText.split("\n").map(s => s.trim()).filter(Boolean);
    const sar = [...el.innerText.matchAll(/SAR\s*([\d.,]+)/g)].map(m => parseFloat(m[1].replace(/,/g, "")));
    seen.add(id);
    out.push({
      id, store: "keeta",
      status: lines[0],
      customer_name: lines.find(l => /\(.*\)/.test(l) && !/GMT/.test(l)) || "",
      when: lines.find(l => /GMT/.test(l)) || "",
      amount: sar[0] || 0,
      earnings: sar[1] || 0
    });
  }
  return out;
}"""

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL)
    page.wait_for_timeout(6000)

    rows = page.evaluate(JS)
    print(f"Found {len(rows)} Keeta orders:")
    for r in rows:
        print(r)

    if input("\nSend these to Flask? (y/n): ").strip().lower() == "y":
        for r in rows:
            requests.post(FLASK, json=r)
        print("Sent. Check the dashboard.")

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
