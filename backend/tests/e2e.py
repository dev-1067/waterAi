"""Clicks through the whole dashboard in a real browser and fails on any error.

    python tests/e2e.py            (starts its own server on :8401 with a temporary database)
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8401"
SHOTS = Path(os.environ.get("SHOTS", ROOT.parent / "submission" / "screens"))
SHOTS.mkdir(parents=True, exist_ok=True)
errors, done = [], []


def step(name):
    done.append(name)
    print(f"  ok {len(done):02d} {name}", flush=True)


def shot(page, name):
    page.wait_for_timeout(1500)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def no_overflow(page, where):
    extra = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert extra <= 1, f"{where} scrolls sideways by {extra}px"


def clipped(page, where):
    """Headline numbers must fit their boxes."""
    bad = page.evaluate("[...document.querySelectorAll('.kpi-value')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
    assert not bad, f"{where}: cut-off numbers {bad}"


def nav(page, label):
    page.get_by_role("navigation", name="Main").get_by_role("link", name=label).click()


def tab(page, label):
    page.locator(".tabs").get_by_role("link", name=label, exact=True).click()


def title(page, text):
    expect(page.get_by_role("heading", level=1)).to_contain_text(text)


def run(page):
    page.goto(BASE)
    title(page, "Find the leak")
    page.wait_for_timeout(1500)
    shot(page, "01-landing")
    for link in ("How it works", "Features", "Results", "Architecture"):
        page.get_by_role("link", name=link, exact=True).first.click()
        page.wait_for_timeout(500)
    no_overflow(page, "landing")
    step("landing page and its links")

    page.get_by_role("link", name="Report a leak").click()
    title(page, "Report a water problem")
    expect(page.get_by_role("button", name="Send report")).to_be_disabled()
    page.locator('[data-node="35"]').click()
    page.get_by_role("button", name="No water").click()
    page.get_by_label("Anything else?").fill("No supply since 6 am")
    shot(page, "19-report")
    page.get_by_role("button", name="Send report").click()
    ref = page.locator(".thanks .ref").inner_text()
    page.get_by_label("Your reference").fill(ref.lower())
    page.get_by_role("button", name="Check").click()
    expect(page.locator(".message")).to_contain_text(ref)
    page.get_by_role("button", name="हिन्दी").click()
    title(page, "पानी की समस्या")
    page.get_by_role("button", name="मराठी").click()
    title(page, "पाण्याची समस्या")
    page.get_by_role("button", name="English").click()
    page.get_by_role("button", name="Report another").click()
    step("resident reports a problem and tracks it, three languages")

    page.goto(BASE + "/login")
    page.get_by_role("link", name="Create one").click()
    page.get_by_label("Full name").fill("Test Engineer")
    page.get_by_label("Email address").fill("test.engineer@example.com")
    page.locator("input[autocomplete=new-password]").fill("short")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("alert")).to_contain_text("8+")
    page.locator("input[autocomplete=new-password]").fill("Water1234")
    page.get_by_role("button", name="Show password").click()
    page.get_by_role("button", name="Create account").click()
    title(page, "Overview")
    page.get_by_role("button", name="Sign out").click()
    step("sign up with validation, then sign out")

    title(page, "Welcome back")
    shot(page, "02-signin")
    page.get_by_label("Email address").fill("admin@jalrakshak.app")
    page.locator("input[autocomplete=current-password]").fill("wrong-password1")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Wrong email")
    page.get_by_role("button", name="Admin", exact=True).click()
    title(page, "Overview")
    step("wrong password refused, demo admin signs in")

    page.get_by_role("button", name="Zone 3", exact=True).click()
    page.get_by_role("button", name="Refresh").click()
    for b in ("Zoom in", "Zoom out", "Reset view"):
        page.get_by_role("button", name=b).click()
    page.get_by_role("button", name="Zone 3", exact=True).click()
    page.wait_for_timeout(3800)
    shot(page, "03-dashboard")
    no_overflow(page, "overview")
    clipped(page, "overview")
    before = page.locator(".ticket.detected").count()
    page.locator(".queue").get_by_role("button", name="Approve").first.click()
    expect(page.locator(".ticket.detected")).to_have_count(before - 1)
    page.locator("button.kpi").filter(has_text="Open incidents").click()
    title(page, "Incidents")
    step("overview: zones, map, approve from the queue, headline links")

    nav(page, "Leak Lab")
    page.get_by_role("button", name="Pick the spot").click()
    page.locator(".controls select").first.select_option("35")
    page.get_by_label("Leak size").fill("0.008")
    page.get_by_label("Leak start hour").fill("4")
    page.get_by_role("button", name="Run the day").click()
    expect(page.locator(".verdict.bad")).to_be_visible(timeout=60000)
    page.get_by_role("button", name="Pause").click()
    page.get_by_role("button", name="Play").click()
    expect(page.get_by_role("heading", name="What really happened")).to_be_visible(timeout=30000)
    expect(page.get_by_text("picked the right zone")).to_be_visible()
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(2600)
    shot(page, "04-leaklab")
    page.get_by_role("heading", name="Isolation options").scroll_into_view_if_needed()
    shot(page, "05-plans")
    no_overflow(page, "leak lab")
    page.get_by_label("Time of day").fill("1")
    page.get_by_role("button", name="No leak").click()
    page.get_by_role("button", name="Run the day").click()
    expect(page.get_by_text("There was no leak")).to_be_visible(timeout=40000)
    step("leak drill: play, pause, scrub, quiet day")

    page.get_by_role("button", name="Random leak").click()
    page.get_by_label("Leak size").fill("0.009")
    page.get_by_role("button", name="Run the day").click()
    page.get_by_role("link", name="Open incident").click(timeout=60000)
    title(page, "Incident #")
    page.wait_for_timeout(3800)
    shot(page, "06-incident")
    page.get_by_role("button", name="Approve this plan").first.click()
    page.get_by_role("button", name="Valves are closed").click()
    page.get_by_role("button", name="Leak repaired").click()
    page.get_by_role("button", name="Reopen").click()
    page.get_by_role("button", name="Dismiss as false alarm").click()
    page.get_by_role("button", name="Reopen").click()
    step("incident approve, isolate, repair, reopen, dismiss")

    for lang in ("हिन्दी", "मराठी", "English"):
        page.get_by_role("button", name=lang).click()
    page.get_by_role("button", name="Copy message").click()
    suggest = page.locator("button.suggest")
    if suggest.count():
        suggest.click()
    page.get_by_label("Crew", exact=True).select_option("Crew B")
    expect(page.get_by_text("Assigned: Crew B")).to_be_visible()
    page.get_by_label("Note").fill("Valve chamber located")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_text("added note: Valve chamber located")).to_be_visible()
    page.evaluate("window.print = () => { window.__printed = true }")
    page.get_by_role("button", name="Print report").click()
    assert page.evaluate("window.__printed")
    page.get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("button", name="Cancel").click()
    page.get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("button", name="Delete incident").click()
    title(page, "Incidents")
    step("crew suggestion, assign, note, message, print, delete")

    page.locator("button.kpi").filter(has_text="repaired").click()
    page.locator("button.kpi").filter(has_text="repaired").click()
    page.get_by_label("Filter by zone").select_option("2")
    page.get_by_role("button", name="Clear").click()
    page.get_by_label("Search incidents").fill("crew a")
    page.get_by_label("Search incidents").fill("")
    page.get_by_role("button", name="Confidence").click()
    with page.expect_download() as dl:
        page.get_by_role("button", name="Export CSV").click()
    assert "incidents" in dl.value.suggested_filename
    page.wait_for_timeout(3800)
    shot(page, "07-incidents")
    no_overflow(page, "incidents")
    step("incident filters, search, sort, CSV export")

    tab(page, "Dispatch board")
    expect(page.locator(".column-board")).to_have_count(4)
    fresh = page.locator('[data-column="detected"] .ticket')
    if fresh.count() == 0:
        raise AssertionError("expected an alarm waiting on the board")
    fresh.first.get_by_role("combobox").select_option("Crew A")
    expect(page.get_by_text("Crew A assigned to")).to_be_visible()
    shot(page, "18-board")
    approved = page.locator('[data-column="approved"] .ticket').count()
    page.locator('[data-column="detected"] .ticket').first.drag_to(page.locator('[data-column="approved"]'))
    expect(page.locator('[data-column="approved"] .ticket')).to_have_count(approved + 1)
    isolated = page.locator('[data-column="isolated"] .ticket').count()
    page.locator('[data-column="approved"]').get_by_role("button", name="Valves are closed").first.click()
    expect(page.locator('[data-column="isolated"] .ticket')).to_have_count(isolated + 1)
    page.locator('[data-column="isolated"]').get_by_role("button", name="Leak repaired").first.click()
    page.locator(".crew .toggle").nth(2).click()
    expect(page.locator(".crew.off")).to_have_count(1)
    page.locator(".crew .toggle").nth(2).click()
    expect(page.locator(".crew.off")).to_have_count(0)
    no_overflow(page, "board")
    step("dispatch board: assign, drag, advance, crew duty")

    nav(page, "Residents")
    title(page, "Residents")
    for f in ("Unexplained", "Closed", "All", "Open"):
        page.get_by_role("button", name=f, exact=True).click()
    rows = page.locator("tbody tr").count()
    page.locator("tbody tr").first.click()
    page.locator("tbody tr").first.get_by_role("button", name="Close").click()
    expect(page.locator("tbody tr")).to_have_count(rows - 1)
    shot(page, "22-residents")
    no_overflow(page, "residents")
    step("resident reports: filters, locate, close")

    nav(page, "Leak Lab")
    tab(page, "Live sensor node")
    page.get_by_role("button", name="Stream a leak day").click()
    expect(page.get_by_text("11 / 11")).to_be_visible(timeout=60000)
    page.wait_for_timeout(3800)
    shot(page, "08-live")
    page.get_by_role("button", name="Stream a normal day").click()
    page.get_by_role("button", name="Stop").click()
    step("virtual sensor node streaming and stop")

    nav(page, "Network")
    page.get_by_label("Find junction").fill("35")
    page.get_by_label("Find junction").press("Enter")
    expect(page.get_by_role("heading", name="Junction 35")).to_be_visible()
    page.get_by_text("Zone colours").click()
    page.get_by_text("Zone colours").click()
    page.get_by_text("Flow meters (").click()
    page.get_by_label("Highlight zone").select_option("4")
    shot(page, "09-network")
    page.get_by_role("link", name="Simulate a leak here").click()
    expect(page.locator(".controls select").first).to_have_value("35")
    step("map search, layers, jump to leak drill")

    nav(page, "Network")
    tab(page, "Zones")
    page.get_by_label("Sort zones").select_option("demand_share")
    page.get_by_role("button", name="Table").click()
    page.get_by_role("button", name="Cards").click()
    shot(page, "10-zones")
    page.get_by_role("button", name="See incidents").first.click()
    title(page, "Incidents")
    nav(page, "Network")
    tab(page, "Pipe risk")
    page.locator("tbody tr").first.click()
    expect(page.locator(".message")).to_contain_text("cuts off")
    shot(page, "21-risk")
    no_overflow(page, "risk")
    step("zones and pipe risk")

    nav(page, "Insights")
    page.evaluate("window.print = () => { window.__impact = true }")
    page.get_by_role("button", name="Print impact report").click()
    assert page.evaluate("window.__impact")
    shot(page, "20-impact")
    clipped(page, "impact")
    tab(page, "Model results")
    for name in ("P10", "P20", "P10+DMA", "P30+DMA", "P20+DMA"):
        page.get_by_role("button", name=name, exact=True).click()
    page.locator(".chart svg").first.hover()
    shot(page, "11-models")
    no_overflow(page, "models")
    step("impact report and model results for all five layouts")

    tab(page, "Sensor planner")
    page.get_by_label("Budget").fill("10")
    page.locator(".planner-controls input[type=number]").first.fill("20000")
    page.get_by_label("Budget").fill("90")
    page.get_by_role("button", name="Use this").first.click()
    expect(page.get_by_text("Now running layout")).to_be_visible()
    page.locator("tr", has_text="P20+DMA").get_by_role("button", name="Use this").click()
    expect(page.locator("tr", has_text="P20+DMA").get_by_text("running")).to_be_visible()
    shot(page, "12-planner")
    step("sensor planner budget, prices, switch layout")

    nav(page, "Admin")
    page.get_by_label("Display name").fill("Asha Admin")
    page.get_by_role("button", name="Save name").click()
    page.get_by_label("Water value").fill("35")
    page.get_by_role("button", name="Save settings").click()
    page.get_by_role("button", name="Show key").click()
    page.get_by_role("button", name="Hide key").click()
    page.get_by_label("Current password").fill("Jal@2026Demo")
    page.get_by_label("New password").fill("Water5678x")
    page.get_by_role("button", name="Change password").click()
    expect(page.get_by_text("Demo account passwords are fixed")).to_be_visible()
    step("settings: name, assumptions, device key, password guard")

    tab(page, "Team and crews")
    row = page.locator("tr", has_text="test.engineer@example.com")
    row.locator("select").select_option("viewer")
    row.get_by_role("button", name="Remove").click()
    page.get_by_role("button", name="Cancel").click()
    page.get_by_label("New crew name").fill("Crew Night")
    page.get_by_role("button", name="Add crew").click()
    expect(page.get_by_text("Crew Night added")).to_be_visible()
    page.wait_for_timeout(3800)
    shot(page, "13-team")
    tab(page, "Activity log")
    page.get_by_label("Filter activity").fill("approved")
    page.get_by_role("button", name="Refresh").click()
    tab(page, "System")
    expect(page.get_by_text("Passed")).to_be_visible()
    with page.expect_download() as dl:
        page.get_by_role("button", name="Download backup").click()
    assert dl.value.suggested_filename.endswith(".db")
    shot(page, "23-system")
    step("team, crews, activity log, system health and backup")

    page.keyboard.press("Control+k")
    page.get_by_placeholder("Jump to").fill("dispatch")
    page.keyboard.press("Enter")
    expect(page.locator(".column-board").first).to_be_visible()
    page.get_by_role("button", name="Alerts").click()
    page.keyboard.press("Escape")
    page.locator(".status-pill").click()
    title(page, "Incidents")
    nav(page, "Admin")
    page.get_by_role("button", name="हिन्दी").click()
    title(page, "प्रशासन")
    page.get_by_role("button", name="English").click()
    step("command palette, alerts, status pill, language")

    page.get_by_role("button", name="dark theme").first.click()
    page.wait_for_timeout(700)
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    for path, name in (("/app", "14-dark-dashboard"), ("/app/lab", "15-dark-lab"), ("/app/insights/models", "16-dark-models"),
                       ("/app/incidents/board", "24-dark-board")):
        page.goto(BASE + path)
        page.wait_for_selector(".card, .column-board")
        shot(page, name)
    page.get_by_role("button", name="system theme").click()
    page.wait_for_timeout(700)
    page.get_by_role("button", name="light theme").click()
    step("dark, system and light themes")

    pages = ("/app", "/app/lab", "/app/lab/live", "/app/incidents", "/app/incidents/board", "/app/reports", "/app/network",
             "/app/network/zones", "/app/network/risk", "/app/insights", "/app/insights/models", "/app/insights/planner",
             "/app/admin", "/app/admin/team", "/app/admin/activity", "/app/admin/system", "/report", "/")
    # Press every button on every page. Skipped: ones that end the session, delete or open a file dialog.
    skip = ("Sign out", "Delete", "Download", "Export", "Print", "theme", "Remove", "हिन्दी", "मराठी", "Use this")
    pressed = 0
    for path in pages:
        page.goto(BASE + path)
        page.wait_for_selector(".page-head, .public-nav")
        page.wait_for_timeout(700)
        total = page.locator("button:visible").count()
        for i in range(min(total, 45)):
            buttons = page.locator("button:visible")
            if i >= buttons.count():
                break
            b = buttons.nth(i)
            label = (b.get_attribute("aria-label") or b.inner_text() or "").strip()
            assert label, f"{path}: a button with no name"
            if b.is_disabled() or any(w in label for w in skip):
                continue
            try:
                b.click(timeout=3000)
                pressed += 1
            except Exception as e:
                if "detached" not in str(e):
                    raise AssertionError(f"{path}: could not press '{label[:40]}': {str(e)[:200]}")
            page.keyboard.press("Escape")
            if page.url.rstrip("/") != (BASE + path).rstrip("/"):
                page.goto(BASE + path)
                page.wait_for_selector(".page-head, .public-nav")
    step(f"pressed {pressed} buttons across {len(pages)} pages")

    for width, height, device in ((390, 844, "phone"), (820, 1180, "tablet"), (1366, 768, "laptop"), (1920, 1080, "desktop")):
        page.set_viewport_size({"width": width, "height": height})
        for path in pages:
            page.goto(BASE + path)
            page.wait_for_selector(".page-head, .public-nav")
            page.wait_for_timeout(450)
            no_overflow(page, f"{device} {path}")
            if device != "phone":
                clipped(page, f"{device} {path}")
        if device == "phone":
            page.goto(BASE + "/app")
            page.wait_for_selector(".kpi")
            shot(page, "17-phone")
        step(f"every page fits a {device} screen")

    page.set_viewport_size({"width": 1600, "height": 900})
    page.goto(BASE + "/app")
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Viewer", exact=True).click()
    title(page, "Overview")
    expect(page.locator(".queue").get_by_role("button", name="Approve")).to_have_count(0)
    page.goto(BASE + "/app/lab/live")
    expect(page.get_by_role("button", name="Stream a leak day")).to_be_disabled()
    page.goto(BASE + "/app/admin/team")
    expect(page.get_by_text("Only admins")).to_be_visible()
    page.goto(BASE + "/app/admin/system")
    expect(page.get_by_text("Only admins")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()
    page.goto(BASE + "/app")
    title(page, "Welcome back")
    step("viewer limits and protected routes")


def main():
    env = {**os.environ, "JAL_DB": str(Path(tempfile.mkdtemp()) / "e2e.db")}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8401", "--log-level", "warning"], cwd=ROOT, env=env)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=1)
                break
            except OSError:
                time.sleep(1)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1.5, accept_downloads=True)
            # the three deliberate bad requests (weak password, wrong login, demo password change) log a 4xx
            page.on("console", lambda m: m.type == "error" and "status of 40" not in m.text and errors.append(m.text))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: r.status >= 500 and errors.append(f"{r.status} {r.url}"))
            try:
                run(page)
            except Exception:
                page.screenshot(path=str(SHOTS / "failure.png"))
                raise
            finally:
                browser.close()
    finally:
        server.terminate()
    print(f"\n{len(done)} steps passed, {len(errors)} browser errors")
    for e in errors:
        print("  ", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
