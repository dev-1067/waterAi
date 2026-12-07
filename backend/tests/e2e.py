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
    page.wait_for_timeout(1100)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def no_overflow(page, where):
    extra = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert extra <= 1, f"{where} scrolls sideways by {extra}px"


def run(page):
    page.goto(BASE)
    expect(page.get_by_role("heading", level=1)).to_contain_text("Find the leak")
    page.wait_for_timeout(1500)
    shot(page, "01-landing")
    for link in ("How it works", "Features", "Results", "Architecture"):
        page.get_by_role("link", name=link, exact=True).first.click()
    no_overflow(page, "landing")
    step("landing page and its links")

    page.get_by_role("link", name="Sign in").first.click()
    page.get_by_role("link", name="Create one").click()
    page.get_by_label("Full name").fill("Test Engineer")
    page.get_by_label("Email address").fill("test.engineer@example.com")
    page.locator("input[autocomplete=new-password]").fill("short")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("alert")).to_contain_text("8+")
    page.locator("input[autocomplete=new-password]").fill("Water1234")
    page.get_by_role("button", name="Show password").click()
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()
    step("sign up with validation, then sign out")

    expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
    shot(page, "02-signin")
    page.get_by_label("Email address").fill("admin@jalrakshak.app")
    page.locator("input[autocomplete=current-password]").fill("wrong-password1")
    page.get_by_role("button", name="Sign in", exact=False).first.click()
    expect(page.get_by_role("alert")).to_contain_text("Wrong email")
    page.get_by_role("button", name="Admin", exact=True).click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    step("wrong password refused, demo admin signs in")

    page.get_by_role("button", name="Zone 3").first.click()
    page.get_by_role("button", name="Refresh").click()
    page.get_by_role("button", name="Zoom in").click()
    page.get_by_role("button", name="Zoom out").click()
    page.get_by_role("button", name="Reset view").click()
    shot(page, "03-dashboard")
    no_overflow(page, "dashboard")
    step("dashboard zone chips, refresh and map zoom")

    page.get_by_role("link", name="Run a leak drill").click()
    page.get_by_role("button", name="Pick the spot").click()
    page.locator("select").first.select_option("35")
    sliders = page.locator(".controls input[type=range]")
    sliders.nth(0).fill("0.008")
    sliders.nth(1).fill("4")
    page.get_by_role("button", name="Run the day").click()
    expect(page.locator(".verdict.bad")).to_be_visible(timeout=60000)
    page.get_by_role("button", name="Pause").click()
    page.get_by_role("button", name="Play").click()
    expect(page.get_by_text("What really happened")).to_be_visible(timeout=30000)
    expect(page.get_by_text("picked the right zone")).to_be_visible()
    shot(page, "04-leaklab")
    page.get_by_text("Isolation options").scroll_into_view_if_needed()
    shot(page, "05-plans")
    no_overflow(page, "leak lab")
    page.get_by_label("Time of day").fill("1")
    page.get_by_role("button", name="No leak").click()
    page.get_by_role("button", name="Run the day").click()
    expect(page.get_by_text("There was no leak")).to_be_visible(timeout=40000)
    step("leak drill: play, pause, scrub, quiet day")

    page.get_by_role("button", name="Random leak").click()
    sliders.nth(0).fill("0.009")
    page.get_by_role("button", name="Run the day").click()
    page.get_by_role("link", name="Open incident").click(timeout=60000)
    expect(page.get_by_role("heading", level=1)).to_contain_text("Incident #")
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
    page.get_by_label("Crew").select_option("Crew B")
    page.get_by_role("button", name="Assign").click()
    page.get_by_placeholder("Add a note from the field").fill("Valve chamber located")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_text("added note: Valve chamber located")).to_be_visible()
    page.evaluate("window.print = () => { window.__printed = true }")
    page.get_by_role("button", name="Print report").click()
    assert page.evaluate("window.__printed")
    page.get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("button", name="Cancel").click()
    page.get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("button", name="Delete incident").click()
    expect(page.get_by_role("heading", name="Incidents")).to_be_visible()
    step("crew message, assign, note, print, delete")

    page.locator("button.stat").filter(has_text="repaired").click()
    page.locator("button.stat").filter(has_text="repaired").click()
    page.get_by_label("Filter by zone").select_option("2")
    page.get_by_role("button", name="Clear").click()
    page.get_by_placeholder("Search number").fill("crew a")
    page.get_by_placeholder("Search number").fill("")
    page.get_by_role("button", name="Confidence").click()
    with page.expect_download() as dl:
        page.get_by_role("button", name="Export CSV").click()
    assert "incidents" in dl.value.suggested_filename
    shot(page, "07-incidents")
    no_overflow(page, "incidents")
    step("incident filters, search, sort, CSV export")

    page.get_by_role("link", name="Live Node").click()
    page.get_by_role("button", name="Stream a leak day").click()
    expect(page.get_by_text("11 / 11")).to_be_visible(timeout=60000)
    shot(page, "08-live")
    page.get_by_role("button", name="Stream a normal day").click()
    page.get_by_role("button", name="Stop").click()
    step("virtual sensor node streaming and stop")

    page.get_by_role("link", name="Network Map").click()
    page.get_by_placeholder("Find junction").fill("35")
    page.get_by_placeholder("Find junction").press("Enter")
    expect(page.get_by_role("heading", name="Junction 35")).to_be_visible()
    page.get_by_text("Zone colours").click()
    page.get_by_text("Zone colours").click()
    page.get_by_text("Flow meters (").click()
    page.get_by_label("Highlight zone").select_option("4")
    shot(page, "09-network")
    page.get_by_role("link", name="Simulate a leak here").click()
    expect(page.locator("select").first).to_have_value("35")
    step("map search, layers, jump to leak drill")

    page.get_by_role("link", name="Zones").click()
    page.get_by_label("Sort zones").select_option("demand_share")
    page.get_by_role("button", name="table").click()
    page.get_by_role("button", name="cards").click()
    shot(page, "10-zones")
    page.get_by_role("button", name="See incidents").first.click()
    expect(page.get_by_role("heading", name="Incidents")).to_be_visible()
    step("zones sort, table view, drill to incidents")

    page.get_by_role("link", name="Models").click()
    for name in ("P10", "P20", "P10+DMA", "P30+DMA", "P20+DMA"):
        page.get_by_role("button", name=name, exact=True).click()
    page.locator(".chart svg").first.hover()
    shot(page, "11-models")
    no_overflow(page, "models")
    step("model page for all five layouts")

    page.get_by_role("link", name="Sensor Planner").click()
    page.locator(".controls input[type=range]").fill("10")
    page.locator(".controls input[type=number]").first.fill("20000")
    page.locator(".controls input[type=range]").fill("90")
    page.get_by_role("button", name="Use this").first.click()
    expect(page.get_by_text("Now running layout")).to_be_visible()
    page.locator("tr", has_text="P20+DMA").get_by_role("button", name="Use this").click()
    expect(page.locator("tr", has_text="P20+DMA").get_by_text("running")).to_be_visible()
    shot(page, "12-planner")
    step("sensor planner budget, prices, switch layout")

    page.get_by_role("link", name="Team").click()
    row = page.locator("tr", has_text="test.engineer@example.com")
    row.locator("select").select_option("viewer")
    row.get_by_role("button", name="Remove").click()
    page.get_by_role("button", name="Cancel").click()
    shot(page, "13-team")
    page.get_by_role("link", name="Activity Log").click()
    page.get_by_placeholder("Filter activity").fill("approved")
    page.get_by_role("button", name="Refresh").click()
    step("team roles and activity log")

    page.get_by_role("link", name="Settings").click()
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
    step("settings: name, tariff, device key, password guard")

    page.keyboard.press("Control+k")
    page.get_by_placeholder("Jump to").fill("incid")
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="Incidents")).to_be_visible()
    page.get_by_role("button", name="Alerts").click()
    page.get_by_title("Next tip").click()
    page.locator(".top .lang button").nth(1).click()
    expect(page.get_by_role("heading", level=1)).to_have_text("घटनाएँ")
    page.locator(".top .lang button").nth(2).click()
    page.locator(".top .lang button").nth(0).click()
    step("command palette, alerts, tips, languages")

    page.get_by_role("button", name="dark theme").first.click()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    for path, name in (("/app", "14-dark-dashboard"), ("/app/lab", "15-dark-lab"), ("/app/models", "16-dark-models")):
        page.goto(BASE + path)
        page.wait_for_selector(".card")
        shot(page, name)
    page.get_by_role("button", name="system theme").click()
    page.get_by_role("button", name="light theme").click()
    step("dark, system and light themes")

    page.set_viewport_size({"width": 390, "height": 844})
    for path in ("/app", "/app/lab", "/app/live", "/app/incidents", "/app/network", "/app/zones", "/app/models", "/app/planner", "/app/settings", "/app/team"):
        page.goto(BASE + path)
        page.wait_for_selector(".page-head")
        page.wait_for_timeout(500)
        no_overflow(page, f"phone {path}")
    page.get_by_role("button", name="Open menu").click()
    page.get_by_role("link", name="Dashboard").click()
    shot(page, "17-phone")
    step("every page fits a phone screen")

    page.set_viewport_size({"width": 1600, "height": 900})
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Viewer", exact=True).click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    page.goto(BASE + "/app/live")
    expect(page.get_by_role("button", name="Stream a leak day")).to_be_disabled()
    page.goto(BASE + "/app/team")
    expect(page.get_by_text("Only admins")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()
    page.goto(BASE + "/app")
    expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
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
