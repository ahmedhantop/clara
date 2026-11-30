from playwright.sync_api import sync_playwright
import os, datetime

PROFILE = os.path.expanduser("~/chrome-scraper-profile")
today = datetime.date.today()
start = today - datetime.timedelta(days=6)
URL = f"https://partner-app.hungerstation.com/orders?from={start}&to={today}"

JS = r"""() => {
  const results = [], seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const id = n.textContent.trim();
    if (!/^\d{10}$/.test(id) || seen.has(id)) continue;
    let el = n.parentElement;
    for (let i = 0; i < 8 && el; i++) {
      if (/SAR\s*[\d.,]+/.test(el.innerText)) break;
      el = el.parentElement;
    }
    if (!el) continue;
    seen.add(id);
    const text = el.innerText, up = text.toUpperCase();
    let status = "Active";
    if (up.includes("COMPLETED")) status = "Completed";
    else if (up.includes("RIDER NEAR PICKUP")) status = "Rider Near Pickup";
    else if (up.includes("PICKED UP")) status = "Picked Up";
    else if (up.includes("CANCEL")) status = "Cancelled";
    const amt = text.match(/SAR\s*([\d.,]+)/);
    const when = text.match(/(Today|Yesterday)[^\n]*/);
    results.push({id, store: "hungerstation", status,
      amount: amt ? parseFloat(amt[1].replace(/,/g, "")) : 0,
      when: when ? when[0] : ""});
  }
  return results;
}"""

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="chrome", headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--no-first-run", "--no-default-browser-check",
              "--disable-blink-features=AutomationControlled"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL)
    page.wait_for_timeout(8000)

    print("URL:", page.url)
    body = page.inner_text("body")
    if "Something's broken" in body or "Something’s broken" in body:
        print("RESULT: error page is still showing")
    else:
        rows = page.evaluate(JS)
        print(f"RESULT: found {len(rows)} orders")
        for r in rows:
            print(r)

    input("\n>>> Press Enter to close Chrome... ")
    ctx.close()
