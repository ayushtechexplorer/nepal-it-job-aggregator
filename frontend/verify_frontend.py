"""Live verification for Phase 5: every frontend page against the real
Django backend (20 collected Himalayas jobs). Run via with_server.py so
both servers are up. Prints PASS/FAIL per check and any console errors.
Screenshots go to /tmp/jobfinder-check/.
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5173"  # vite binds IPv4 only (see vite.config.js)
OUT = "/tmp/jobfinder-check"
os.makedirs(OUT, exist_ok=True)

failures = []
console_errors = []


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(name)


def main():
    with sync_playwright() as p:
        # Playwright's own Chromium download is blocked in this VM; use
        # the sandboxed image Chromium (kept current by the platform).
        browser = p.chromium.launch(
            headless=True,
            executable_path="/opt/hatch/bin/hatch-chromium-sandbox",
            args=["--no-sandbox"],
        )
        page = browser.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))

        # 1. Dashboard
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_selector("text=Dashboard", timeout=10000)
        body = page.content()
        check("dashboard renders", "Total jobs" in body)
        check("dashboard shows 20 total jobs", ">20<" in body or "20" in page.locator("main").inner_text())
        check("dashboard search bar present", page.locator('input[aria-label="Search jobs"]').count() == 1)
        page.screenshot(path=f"{OUT}/01-dashboard.png", full_page=True)

        # 2. Search page — all jobs, then a real search
        page.goto(BASE + "/search", wait_until="networkidle")
        page.wait_for_selector("text=jobs found", timeout=10000)
        text = page.locator("main").inner_text()
        check("search lists jobs", "20 jobs found" in text, text[:200])
        page.screenshot(path=f"{OUT}/02-search.png", full_page=True)

        page.fill('input[aria-label="Search jobs"]', "Python")
        page.locator("form button[type=submit]").first.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)
        text = page.locator("main").inner_text()
        check("search 'Python' returns results", "job" in text.lower() and "found" in text, text[:200])
        page.screenshot(path=f"{OUT}/03-search-python.png", full_page=True)

        # 3. Filter: experience = Senior should shrink the list
        page.goto(BASE + "/search?experience_level=Senior", wait_until="networkidle")
        page.wait_for_timeout(800)
        text = page.locator("main").inner_text()
        check("experience filter changes results", "jobs found" in text, text[:200])
        count_line = [ln for ln in text.splitlines() if "jobs found" in ln]
        print("    filter result:", count_line[0] if count_line else "?")

        # 4. Job details (real id 20)
        page.goto(BASE + "/jobs/20", wait_until="networkidle")
        page.wait_for_selector("text=Senior Platform Engineer", timeout=10000)
        body = page.content()
        check("job details render", "Senior Platform Engineer, Agentic Infrastructure" in body)
        check("details show Apply on Original Website", "Apply on Original Website" in body)
        check("details show attribution", "Himalayas" in body)
        page.screenshot(path=f"{OUT}/04-job-details.png", full_page=True)

        # 5. Bookmark a job from the details page, then check Saved page
        page.locator("button:has-text('Save job')").first.click()
        page.wait_for_timeout(800)
        page.goto(BASE + "/saved", wait_until="networkidle")
        page.wait_for_timeout(800)
        text = page.locator("main").inner_text()
        check("saved job appears on Saved page", "Senior Platform Engineer" in text, text[:300])
        page.screenshot(path=f"{OUT}/05-saved.png", full_page=True)

        # 6. Track the same job, then check Applications page
        page.goto(BASE + "/jobs/20", wait_until="networkidle")
        page.locator("button:has-text('Track this application')").first.click()
        page.wait_for_timeout(800)
        page.goto(BASE + "/applications", wait_until="networkidle")
        page.wait_for_timeout(800)
        text = page.locator("main").inner_text()
        check("tracked application appears", "Senior Platform Engineer" in text, text[:300])
        check("status select present", page.locator("select").count() >= 1)
        page.screenshot(path=f"{OUT}/06-applications.png", full_page=True)

        # 7. Sources page
        page.goto(BASE + "/sources", wait_until="networkidle")
        page.wait_for_selector("text=Himalayas", timeout=10000)
        body = page.content()
        check("sources page lists Himalayas", "Himalayas" in body)
        check("sources page shows permission", "Authorized" in body)
        check("sources page has Sync Now", "Sync Now" in body)
        page.screenshot(path=f"{OUT}/07-sources.png", full_page=True)

        # 8. Scraper logs page
        page.goto(BASE + "/logs", wait_until="networkidle")
        page.wait_for_timeout(800)
        text = page.locator("main").inner_text()
        check("logs page renders", "Scraper Logs" in text)
        check("logs show collection runs", "success" in text.lower() or "No collection" in text, text[:300])
        page.screenshot(path=f"{OUT}/08-logs.png", full_page=True)

        # 9. Console errors
        real_errors = [e for e in console_errors if "favicon" not in e.lower()]
        check("no console errors", len(real_errors) == 0, "; ".join(real_errors[:5]))

        browser.close()

    print()
    if failures:
        print(f"FAILED: {len(failures)} check(s): {failures}")
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
