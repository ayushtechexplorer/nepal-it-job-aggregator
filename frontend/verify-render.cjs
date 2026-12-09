/* Render check for the redesigned frontend, using jsdom instead of a
   real browser (no usable Chromium is available in this VM cell).
   jsdom does not execute <script type="module">, so this script fetches
   the built bundle and evaluates it in the jsdom window, then waits for
   React to render real API data and asserts on the visible text. */
const { JSDOM, VirtualConsole } = require("jsdom");

const BASE = "http://127.0.0.1:4173";

const ROUTES = [
  { path: "/", expect: ["Dashboard", "Total jobs", "Recently collected", "Analytics", "Jobs collected over time", "Jobs by category", "Jobs by location", "Experience-level distribution", "Nepali companies only"], forbidSelector: ['input[aria-label="Search jobs"]', 'input[aria-label="Global search"]'] },
  { path: "/search", expect: ["Job Listings", "jobs found", "Nepali companies only", "Graphic Designer", "Digital Marketing Intern"], forbid: ["Python Developer, Django, React"], forbidSelector: ['input[aria-label="Search jobs"]'] },
  { path: "/search?nepali=0", expect: ["Job Listings", "jobs found", "Software Support Officer"] },
  { path: "/search?location=Kathmandu&nepali=0", expect: ["Job Listings", "16 jobs found"] },
  { path: "/search?location=Kathmandu", expect: ["Job Listings", "16 jobs found"] },
  { path: "/search?experience_level=Senior", expect: ["jobs found"] },
  { path: "/jobs/20", expect: ["Senior Platform Engineer", "Apply on Original Website", "About this posting", "Copy link"] },
  { path: "/saved", expect: ["Saved Jobs", "All categories", "saved"] },
  { path: "/applications", expect: ["Application Tracker", "Board", "List"] },
  // The Sources and Scraper Logs pages were removed 2026-12-07
  // (source/scraper-log info is Django-admin-only now), so there
  // is no /sources or /logs route to check anymore.
];

async function fetchText(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`GET ${url} -> ${res.status}`);
  return res.text();
}

async function checkRoute({ path, expect, forbid = [], forbidSelector = [] }) {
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
  const { window } = dom;

  // Load the built bundle (single IIFE file, no imports) and run it.
  const scriptMatch = html.match(/<script[^>]+src="([^"]+)"/);
  if (!scriptMatch) throw new Error("no script tag in " + path);
  const bundle = await fetchText(BASE + scriptMatch[1]);
  window.eval(bundle);

  const deadline = Date.now() + 20000;
  let text = "";
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, 300));
    const body = window.document.body;
    text = body ? body.textContent || "" : "";
    if (expect.every((s) => text.includes(s))) break;
  }
  const missing = expect.filter((s) => !text.includes(s));
  const present = forbid.filter((s) => text.includes(s));
  const badSelectors = forbidSelector.filter((sel) =>
    window.document.querySelector(sel),
  );
  const ok = missing.length === 0 && present.length === 0 && badSelectors.length === 0;
  console.log(
    `[${ok ? "PASS" : "FAIL"}] ${path}` +
      (ok
        ? ""
        : ` — missing: ${missing.join(", ")}; forbidden text present: ${present.join(", ")}; forbidden elements: ${badSelectors.join(", ")}`),
  );
  if (!ok) {
    console.log("  page text (first 400 chars):", JSON.stringify(text.slice(0, 400)));
  }
  const realErrors = errors.filter((e) => !/favicon/i.test(e));
  if (realErrors.length) {
    console.log(`  [JS ERRORS] ${path}:`, realErrors.slice(0, 3).join(" | "));
  }
  window.close();
  return ok && realErrors.length === 0;
}

(async () => {
  let allOk = true;
  for (const route of ROUTES) {
    try {
      const ok = await checkRoute(route);
      allOk = allOk && ok;
    } catch (e) {
      console.log(`[FAIL] ${route.path} — exception: ${String(e).slice(0, 200)}`);
      allOk = false;
    }
  }
  console.log(allOk ? "ALL RENDER CHECKS PASSED" : "SOME CHECKS FAILED");
  process.exit(allOk ? 0 : 1);
})();
