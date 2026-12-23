"""Browser checks for an isolated stack. Creates a temporary account and watchlist."""

import os
import secrets

from playwright.sync_api import sync_playwright

if os.getenv("TV_TEST_DB") != "1":
    raise SystemExit(
        "Use TV_TEST_DB=1 with a disposable stack containing only the bundled issuer archive"
    )
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    t = b.new_page(viewport={"width": 1440, "height": 1020}, device_scale_factor=0.6)
    t.set_default_timeout(6000)
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.goto("http://127.0.0.1:3000/screener")
    t.get_by_text("Matching companies").wait_for()
    t.get_by_label("Filing cutoff").fill("2026-11-01")
    t.get_by_text("3 of 3 listings").wait_for()
    assert t.get_by_label("Predefined screen").locator("option").count() == 10
    t.get_by_label("Predefined screen").select_option("Improving quarterly performance")
    t.get_by_text("1 of 3 listings").wait_for()
    t.get_by_text("Reset filters").click()
    t.get_by_label("Filter metric").select_option("roe")
    t.get_by_label("Filter threshold").fill("40")
    t.get_by_text("Add filter").click()
    t.get_by_text("1 of 3 listings").wait_for()
    t.get_by_text("TCS", exact=True).wait_for()
    assert "TCS" in t.locator("tbody").inner_text()
    t.get_by_text("Reset filters").click()
    t.get_by_text("INFY", exact=True).click()
    t.get_by_text("Assessment rules").wait_for()

    t.get_by_text("Quarter", exact=True).click()
    t.get_by_text("EPS", exact=True).click()
    t.get_by_text("Ownership", exact=True).click()
    t.get_by_text("Annual", exact=True).click()
    for w in (320, 390, 768, 1080, 1440):
        t.set_viewport_size({"width": w, "height": 950})
        assert t.evaluate("document.documentElement.scrollWidth <= innerWidth"), w

    t.get_by_label("Filing cutoff").fill("2026-04-22")
    t.get_by_text("FY 2025-03-31", exact=False).first.wait_for()
    t.get_by_text("Latest", exact=True).click()
    t.get_by_text("FY 2026-03-31", exact=False).first.wait_for()
    cred = {
        "email": secrets.token_hex(6) + "@example.org",
        "password": secrets.token_urlsafe(),
    }
    assert t.request.post("http://127.0.0.1:3000/api/v1/auth/register", data=cred).ok
    t.get_by_text("Save to private watchlist").click()
    t.get_by_label("Watchlist email").fill(cred["email"])
    t.get_by_label("Watchlist password").fill(cred["password"])
    t.get_by_text("Sign in and save").click()
    t.get_by_text("Saved INFY in Research").wait_for()
    t.locator('.equityDesk a[href^="/data"]').click()
    t.get_by_label("Search stored symbols").wait_for()
    assert t.get_by_label("Search stored symbols").input_value() == "INFY"
    assert not errors, errors
    print("Company controls and watch passed")
    b.close()
