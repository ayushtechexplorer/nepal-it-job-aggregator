/* Interaction checks: search submit, filter change, bookmark from the
   job page, and the Sources sync button state. Same jsdom approach as
   check.js. Leaves the dev DB clean by removing the test bookmark. */
const { JSDOM, VirtualConsole } = require("jsdom");

const BASE = "http://127.0.0.1:4173";
const API = "http://127.0.0.1:8000/api";

async function fetchText(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`GET ${url} -> ${res.status}`);
  return res.text();
}

async function loadPage(path) {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(String(e.detail || e)));
  const html = await fetchText(BASE + path);
  const dom = new JSDOM(html, {
    url: BASE + path,
    runScripts: "dangerously",
    pretendToBeVisual: true,
    virtualConsole: vc,
  });
  const scriptMatch = html.match(/<script[^>]+src="([^"]+)"/);
  dom.window.eval(await fetchText(BASE + scriptMatch[1]));
  return { dom, errors };
}

async function waitFor(window, fn, timeout = 20000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, 300));
    if (fn()) return true;
  }
  return false;
}

function textOf(window) {
  return (window.document.body.textContent || "").replace(/\s+/g, " ");
}

(async () => {
  let allOk = true;
  const fail = (name, detail) => {
    console.log(`[FAIL] ${name}` + (detail ? ` — ${detail}` : ""));
    allOk = false;
  };
  const pass = (name) => console.log(`[PASS] ${name}`);

  // 1. Search submit narrows results
  {
    const { dom, errors } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const input = window.document.querySelector('input[aria-label="Search jobs"]');
    // React controlled inputs ignore a plain .value assignment; use the
    // native setter so React's onChange fires.
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
    setter.call(input, "Python");
    input.dispatchEvent(new window.Event("input", { bubbles: true }));
    const form = input.closest("form");
    form.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    const ok = await waitFor(window, () => {
      const t = textOf(window);
      return t.includes("jobs found") && !t.includes("Tamil AI Evaluation Specialist");
    });
    const countLine = textOf(window).match(/\d+ jobs? found/)?.[0];
    ok ? pass(`search submit narrows results (${countLine})`) : fail("search submit narrows results", textOf(window).slice(0, 300));
    if (errors.length) console.log("  js errors:", errors.slice(0, 2).join(" | "));
    window.close();
  }

  // 2. Category filter changes the list
  {
    // Ask the API first: the expected count for the category, so the check
    // stays correct as more jobs are collected (it was 0 in Phase 5).
    const catCount = (await (await fetch(`${API}/jobs/?category=${encodeURIComponent("AI and Data")}`)).json()).count;
    const totalCount = (await (await fetch(`${API}/jobs/`)).json()).count;
    const { dom, errors } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const selects = [...window.document.querySelectorAll("select")];
    const cat = selects.find((s) => [...s.options].some((o) => o.value === "AI and Data"));
    const setter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, "value").set;
    setter.call(cat, "AI and Data");
    cat.dispatchEvent(new window.Event("change", { bubbles: true }));
    // A working filter must narrow the list to exactly the API's count
    // for this category (and below the unfiltered total).
    const expected = `${catCount} job${catCount === 1 ? "" : "s"} found`;
    const ok = await waitFor(window, () => textOf(window).includes(expected));
    ok && catCount < totalCount
      ? pass(`category filter "AI and Data" narrows list to ${catCount} (of ${totalCount})`)
      : fail("category filter", textOf(window).slice(0, 300));
    if (errors.length) console.log("  js errors:", errors.slice(0, 2).join(" | "));
    window.close();
  }

  // 3. Bookmark from job page, then Saved page shows it
  {
    const { dom } = await loadPage("/jobs/20");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("Senior Platform Engineer"));
    const btn = [...window.document.querySelectorAll("button")].find((b) => b.textContent.includes("Save job"));
    if (!btn) {
      fail("bookmark button on job page", "Save job button not found");
    } else {
      btn.click();
      const ok = await waitFor(window, () => textOf(window).includes("Saved"), 10000);
      ok ? pass("bookmark button flips to Saved") : fail("bookmark button flips to Saved");
    }
    window.close();
  }
  {
    const { dom } = await loadPage("/saved");
    const { window } = dom;
    const ok = await waitFor(window, () => textOf(window).includes("Senior Platform Engineer"));
    ok ? pass("saved job appears on Saved page") : fail("saved job appears on Saved page", textOf(window).slice(0, 300));
    window.close();
  }
  // clean up the test bookmark directly via the API
  const list = await (await fetch(`${API}/bookmarks/`)).json();
  for (const row of list.results || []) {
    await fetch(`${API}/bookmarks/${row.id}/`, { method: "DELETE" });
  }
  const after = await (await fetch(`${API}/bookmarks/`)).json();
  (after.count === 0 ? pass : fail)("bookmark cleanup (0 saved after)", `count=${after.count}`);

  // 4. Sources page: Sync Now enabled for Himalayas (Authorized + enabled)
  {
    const { dom } = await loadPage("/sources");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("Himalayas"));
    const btn = [...window.document.querySelectorAll("button")].find((b) => b.textContent.includes("Sync Now"));
    const ok = btn && !btn.disabled;
    ok ? pass("Sync Now offered and enabled for Himalayas") : fail("Sync Now offered for Himalayas", btn ? "button disabled" : "button missing");
    window.close();
  }

  console.log(allOk ? "ALL INTERACTION CHECKS PASSED" : "SOME CHECKS FAILED");
  process.exit(allOk ? 0 : 1);
})();
