"""Run against a production Next.js server with Playwright and Chromium."""

import os
import secrets

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"


def paper_flow(t):
    t.goto("http://127.0.0.1:3000/paper")

    def click(name):
        t.get_by_role("button", name=name, exact=True).click()

    t.get_by_label("Account email").fill(secrets.token_hex(8) + "@example.org")
    t.get_by_label("Password", exact=True).fill(secrets.token_urlsafe())
    t.get_by_label("Create a new account", exact=False).check()
    click("Access workspace")
    t.get_by_label("Price source").select_option("testpaper")
    click("Open paper account")
    t.locator(".paper15 select[name=asset]").select_option(label="TESTPAPER")
    t.get_by_label("Stop-loss").fill("90")
    t.get_by_label("Target · optional").fill("112")
    click("Place paper order")
    t.get_by_role("button", name="Cancel", exact=True).wait_for()

    for name in ["Orders", "Risk & AI", "Portfolio", "Alerts", "Journal"]:
        click(name)
        for width in [320, 390, 768, 1080, 1440]:
            t.set_viewport_size({"width": width, "height": 940})
            t.wait_for_timeout(110)
            assert t.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                name,
                width,
            )
        print(name, "passed", flush=True)
    t.get_by_label("Journal note").fill("testing journal")
    click("Save note")
    t.get_by_text("testing journal", exact=True).wait_for()
    click("Alerts")
    click("Add rule")
    click("Remove")
    click("Orders")
    click("Cancel")
    t.get_by_role("article").get_by_text("cancelled", exact=True).wait_for()
    click("Suspend trading")
    click("Resume trading")
    click("Sign out")


def research_flow(tab):
    """Check local files and keyboard navigation with synthetic inputs."""

    def csv(name, body):
        return {"name": name, "mimeType": "text/csv", "buffer": body.encode()}

    def widths():
        for width in [320, 390, 768, 1080, 1440]:
            tab.set_viewport_size({"width": width, "height": 850})
            assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                tab.url,
                width,
            )

    def click(name):
        tab.get_by_role("button", name=name, exact=True).click()

    tab.goto(BASE)
    tab.get_by_label("Search instruments and pages").click()
    finder = tab.get_by_label("Search markets", exact=True)
    finder.fill("FII DII")
    tab.get_by_role("option", name="Institutional flows", exact=False).wait_for()
    finder.press("Enter")
    tab.wait_for_url(BASE + "/flows")
    click("Try demo")
    tab.get_by_text("SYNTHETIC DEMO", exact=False).wait_for()
    tab.get_by_role("button", name="2025-01", exact=False).click()
    assert tab.locator(".flowScroll tbody tr").count() == 5
    click("Only opposite sessions")
    assert tab.locator(".flowScroll tbody tr").count() == 3
    widths()
    tab.get_by_label("Open daily flows").set_input_files(
        csv("gross.csv", "date,fii_buy,fii_sell,dii_buy,dii_sell\n2025-01-01,5,3,4,5")
    )
    tab.get_by_text("LOCAL CSV", exact=False).wait_for()
    assert "+1.00" in tab.locator(".flowScroll").inner_text()
    tab.get_by_role("link", name="Options", exact=True).click()
    tab.wait_for_url(BASE + "/options")
    click("Try demo")
    tab.get_by_label("Expiry", exact=True).select_option("2025-02-27")
    tab.get_by_text("0.750", exact=True).wait_for()
    click("Volume")
    tab.get_by_text("0.604", exact=True).wait_for()
    widths()
    header = "symbol,as_of,expiry,strike,call_oi,put_oi,call_volume,put_volume\n"
    tab.get_by_label("Open a local snapshot").set_input_files(
        csv("later.csv", header + "TEST,2025-01-02,2025-01-31,100,200,220,10,4")
    )
    tab.get_by_label("Earlier CSV for TEST").set_input_files(
        csv("earlier.csv", header + "TEST,2025-01-01,2025-01-31,100,150,200,5,5")
    )
    tab.get_by_text("+50", exact=True).first.wait_for()
    tab.get_by_role("link", name="Explorer", exact=True).click()
    tab.wait_for_url(BASE + "/explore")
    tab.get_by_label("Open daily CSVs locally").set_input_files(
        csv(
            "series.csv",
            "Date,Open,High,Low,Close\n2024-12-31,100,101,99,100\n2025-01-01,100,112,98,110",
        )
    )
    tab.get_by_role("heading", name="Return calendar").wait_for()
    click("Drawdown")
    tab.get_by_label("Inspect session").press("Home")
    assert "2024-12-31" in tab.locator(".trace .years strong").first.inner_text()
    widths()
    tab.get_by_label("From", exact=True).fill("2025-01-01")
    tab.get_by_text("2025-01-01 → 2025-01-01", exact=False).wait_for()
    click("Reset period")
    prices = [100, 120, 90, 110, 120, 115, 105]
    tab.get_by_label("Open daily CSVs locally").set_input_files(
        csv(
            "risk.csv",
            "Date,Open,High,Low,Close\n"
            + "\n".join(
                f"2025-01-{i:02},{v},{v},{v},{v}" for i, v in enumerate(prices, 1)
            ),
        )
    )
    tab.get_by_text("1 recovered", exact=False).wait_for()
    tab.get_by_label("Sort declines").select_option("Latest")
    assert "Still open" in tab.locator(".risk-episode").first.inner_text()
    click("5 bars")
    tab.get_by_label("Return sampling").select_option("separate")
    widths()
    with tab.expect_download() as returns:
        click("Export returns")
    lines = returns.value.path().read_text().splitlines()
    assert len(lines) == 2 and '"non-overlapping","2025-01-01","2025-01-06"' in lines[1]
    with tab.expect_download() as episodes:
        click("Export declines")
    assert len(episodes.value.path().read_text().splitlines()) == 3
    tab.locator(".risk-episode").last.click()
    assert tab.get_by_label("From", exact=True).input_value() == "2025-01-02"
    assert tab.get_by_label("Through", exact=True).input_value() == "2025-01-05"
    tab.get_by_text("Choose at least 6 closes", exact=False).wait_for()
    tab.goto(BASE)
    click("21 session breadth")
    tab.get_by_text("Top 3 · 21D").wait_for()
    click("Losers")
    widths()
    tab.get_by_role("link", name="Compare markets").first.click()
    tab.get_by_text("253 matched closes").wait_for()
    widths()
    click("63")
    tab.get_by_label("Rolling window").select_option("5")
    tab.get_by_label("Inspect shared date").press("Home")
    assert tab.get_by_label("Inspect shared date").input_value() == "0"
    click("Swap asset and benchmark")
    assert tab.get_by_label("Asset", exact=True).input_value() == "BANK NIFTY"
    click("Use light theme")
    widths()
    click("Use dark theme")
    picker = tab.get_by_label("Open two CSVs")
    header = "Date,Open,High,Low,Close\n"
    first = csv("first.csv", header + "2025-01-01,2,2,2,2\n2025-01-02,3,3,3,3")
    second = csv("second.csv", header + "2025-01-01,1,1,1,1\n2025-01-02,2,2,2,2")
    picker.set_input_files([first])
    tab.get_by_role("alert").filter(has_text="exactly two").wait_for()
    picker.set_input_files([first, second])
    tab.get_by_text("2 matched closes").wait_for()
    with tab.expect_download() as comparison:
        click("Export comparison")
    assert comparison.value.path().read_text().splitlines()[-1] == "2025-01-02,150,200,"
    picker.set_input_files([first, csv("third.csv", header + "2024-01-01,2,2,2,2")])
    tab.get_by_text("Need at least two shared dates", exact=False).wait_for()
    click("Demo")
    tab.get_by_text("253 matched closes").wait_for()
    print("Research files, period controls, quick search and responsive layouts passed")


def verify():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        tab = browser.new_page(viewport={"width": 1440, "height": 960})
        tab.set_default_timeout(7000)
        errors = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.goto(BASE)
        tab.locator(".plot canvas").first.wait_for()
        links = tab.locator("aside nav a").evaluate_all(
            "links => links.map(a=>[a.pathname,a.title])"
        )
        assert len(links) == 19
        for route, title in links:
            tab.goto(BASE + route)
            tab.locator(
                {
                    "/alerts": ".paper15",
                    "/paper": ".paper15",
                    "/portfolio": ".paper15",
                    "/screener": ".equityDesk .panel",
                    "/assistant": ".copilot .panel",
                    "/decisions": ".decisionDesk .panel",
                    "/predictions": ".forecastDesk .panel",
                    "/backtesting": ".replay .panel",
                    "/history": ".replay .panel",
                    "/fundamental": ".equityDesk .panel",
                    "/global": ".globalWorkspace .atlas",
                    "/news": ".newsRoom .panel:first-of-type",
                    "/calendar": ".storedCalendar .panel",
                    "/metals": ".metalsDesk .panel",
                    "/geopolitics": ".geoDesk .panel",
                }.get(route, ".ticker")
            ).first.wait_for()
            assert tab.locator("h1").inner_text() == title
            tab.locator("main .panel:not(.skeleton)").first.wait_for()
            for width in [320, 390, 768, 1080, 1440]:
                tab.set_viewport_size({"width": width, "height": 850})
                assert tab.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), (route, width)
        print("19 routes × 5 widths passed")

        def click(label):
            tab.get_by_text(label, exact=True).first.click()

        for mode in ["Loading", "Error", "Empty", "Stale"]:
            click(mode)
            tab.locator(".notice").wait_for()
            click("Retry" if mode == "Error" else "Exit preview")
        tab.get_by_title("Toggle theme").click()
        tab.reload()
        tab.locator(".light .ticker").wait_for()
        tab.get_by_title("Toggle theme").click()
        tab.get_by_title("Collapse sidebar").click()
        tab.get_by_title("Expand sidebar").click()
        tab.locator('aside a[href="/"]').click()
        tab.locator(".plot canvas").first.wait_for()
        tab.get_by_label("Chart GOLD", exact=True).click()
        assert tab.get_by_label("Chart instrument").input_value() == "GOLD"
        for period in ["5m", "15m", "1H", "1D", "1W"]:
            tab.get_by_role("button", name=period, exact=True).click()
            assert (
                tab.get_by_role("button", name=period, exact=True).get_attribute(
                    "aria-pressed"
                )
                == "true"
            )
        for title in ["Line chart", "Candlesticks", "Reset zoom", "Expand chart"]:
            tab.get_by_title(title, exact=True).click()
        tab.keyboard.press("Escape")
        tab.locator(".chart:not(.expanded)").wait_for()
        tab.keyboard.press("Control+k")
        tab.get_by_label("Search markets", exact=True).fill("SBIN")
        tab.keyboard.press("Enter")
        tab.get_by_label("Watch SBIN", exact=True).click()
        tab.reload()
        tab.get_by_label("Remove SBIN", exact=True).first.wait_for()
        tab.locator('.heat a[href*="Banking"]').click()
        tab.locator("tbody tr").first.wait_for()
        assert tab.locator("tbody tr").count() == 3
        tab.get_by_label("Maximum P/E").fill("12")
        assert tab.locator("tbody tr").count() == 1
        tab.get_by_label("Filter results").fill("nonexistent")
        tab.locator(".empty").wait_for()
        click("Reset")
        assert tab.locator("tbody tr").count() == 12
        tab.set_viewport_size({"width": 390, "height": 844})
        tab.get_by_title("Open menu").click()
        tab.locator('.drawer a[href="/alerts"]').click()
        tab.get_by_text("Demo", exact=True).click()
        tab.get_by_label("Target price").fill("900")
        click("Create alert")
        click("Remove")
        tab.goto(BASE + "/paper")
        tab.get_by_text("Demo", exact=True).click()
        tab.get_by_label("Quantity").fill("2")
        click("Simulate buy")
        tab.get_by_text("2 × ₹1,462.35").wait_for()
        tab.goto(BASE + "/decisions")
        tab.get_by_label("Decision asset").select_option("GOLD")
        tab.get_by_role("button", name="21D", exact=True).click()
        tab.get_by_text("GOLD · 21 sessions", exact=True).wait_for()
        assert tab.locator(".agentList details").count() == 12
        tab.get_by_text("Master Decision", exact=True).click()
        tab.goto(BASE + "/backtesting")
        tab.get_by_text("Demo", exact=True).click()
        click("Run simulation")
        tab.locator("p[role=status]").wait_for()
        tab.goto(BASE + "/assistant")
        tab.get_by_label("Research question").fill(
            "What is the prediction for NIFTY tomorrow?"
        )
        tab.get_by_role("button", name="Send question").click()
        tab.locator(".copilotAnswer").wait_for()
        tab.get_by_role("button", name="Run scenario").click()
        tab.get_by_text("Hypothetical", exact=True).first.wait_for()
        tab.get_by_text("Demo", exact=True).click()
        click("Top risk")
        tab.locator("p[role=status]").get_by_text(
            "Red Sea shipping", exact=False
        ).wait_for()
        tab.goto(BASE + "/news")
        tab.get_by_label("Refresh news").wait_for()
        if tab.locator(".newsArticle").count():
            tab.locator(".newsArticle summary").first.click()
            tab.locator(".newsArticle details[open]").wait_for()
            assert (
                tab.locator(".newsArticle a")
                .first.get_attribute("href")
                .startswith(("http://", "https://"))
            )
            tab.get_by_label("Search news").fill("no_such_issuer_391")
            tab.get_by_text("No matching reports.").wait_for()
            click("Reset")
            tab.get_by_label("Category").select_option(index=1)
            tab.locator(".newsArticle").first.wait_for()
        else:
            tab.get_by_text("No recent news").wait_for()
        tab.goto(BASE + "/geopolitics")
        tab.get_by_label("Refresh geopolitical risk").wait_for()
        tab.get_by_text("Index methodology").click()
        if tab.locator(".countryList button").count():
            tab.locator(".countryList button").first.click()
            tab.get_by_role("button", name="All countries", exact=True).click()
            tab.get_by_label("NIFTY 7 sessions", exact=True).click()
            tab.get_by_text("NIFTY · 7 sessions", exact=True).wait_for()
            click("Excess")
            click("Realised")
        tab.goto(BASE + "/calendar")
        tab.get_by_role("button", name="Stored releases", exact=True).wait_for()
        tab.get_by_label("Report day in India").fill("2025-02-04")
        tab.get_by_role("button", name="Demo", exact=True).click()
        tab.get_by_label("Category").select_option("US")
        assert tab.locator(".entry").count() == 1
        tab.goto(BASE + "/predictions")
        tab.get_by_label("Forecast asset").select_option("GOLD")
        tab.get_by_role("button", name="21D", exact=True).click()
        tab.get_by_text("GOLD · 21 sessions", exact=True).wait_for()
        tab.get_by_text("Demo", exact=True).click()
        tab.get_by_label("Group").select_option("Bearish")
        assert tab.locator("tbody tr").count() == 5
        tab.goto(BASE + "/global")
        tab.get_by_text("Stored observations", exact=True).wait_for()
        tab.get_by_text("Demo", exact=True).click()
        tab.get_by_text("Simulated data", exact=True).wait_for()
        tab.get_by_role("button", name="Inspect Nikkei 225").click()
        tab.get_by_text("NIKKEI · lead and lag").wait_for()
        tab.get_by_role("button", name="DAX 30D", exact=True).click()
        tab.get_by_text("DAX · lead and lag").wait_for()
        tab.get_by_label("Report date").fill("2025-01-03")
        tab.get_by_text("India pre-market | 03 Jan 2025", exact=False).wait_for()
        with tab.expect_download() as saved:
            tab.get_by_text("Save report").click()
        assert "Illustrative scenario" in saved.value.path().read_text(encoding="utf-8")
        tab.get_by_text("Stored", exact=True).click()
        tab.get_by_text("Stored observations", exact=True).wait_for()
        assert "Illustrative scenario" not in tab.locator("main").inner_text()
        tab.goto(BASE + "/metals")
        tab.get_by_label("Dataset metal").select_option("Silver")
        tab.get_by_label("Trading sessions").select_option("63")
        with tab.expect_download() as exported:
            tab.get_by_text("Export JSON").click()
        assert "SILVER-63d" in exported.value.suggested_filename
        tab.get_by_label("Refresh metals").click()
        tab.goto(BASE + "/markets")
        tab.get_by_label("Group").select_option("Stocks")
        tab.get_by_label("Sort").select_option("Price ↓")
        assert "TCS" in tab.locator("tbody tr").first.inner_text()
        if os.getenv("TV_TEST_DB") == "1":
            # Disposable database populated by tests/test_market.py.
            tab.goto(BASE + "/data")
            tab.get_by_label("Search stored symbols").fill("TEST")
            tab.locator("button.quote").filter(
                has_text="fixture · simulated"
            ).first.click()
            tab.get_by_label("Indicator").select_option("RSI 14")
            tab.get_by_label("Stored candle chart").locator("canvas").first.wait_for()
            tab.get_by_text("Hide levels", exact=True).click()
            tab.get_by_label("Price basis").select_option("adjusted")
            tab.get_by_text("54.00", exact=True).first.wait_for()
            tab.get_by_label("As of", exact=True).fill("2025-01-04")
            tab.get_by_text("50.00", exact=True).first.wait_for()
            today = tab.get_by_label("As of", exact=True).get_attribute("max")
            assert today
            tab.get_by_label("As of", exact=True).fill(today)
            tab.get_by_text("54.00", exact=True).first.wait_for()
            for width in (320, 390, 768, 1080, 1440):
                tab.set_viewport_size({"width": width, "height": 850})
                tab.wait_for_timeout(150)
                assert tab.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), ("/data", width)
            print("Stored charts, adjusted closes and IST cutoffs passed")
            paper_flow(tab)
        research_flow(tab)
        assert not errors, errors
        print(
            "Chart, search, filters, previews, watchlist, navigation and local tools passed"
        )
        browser.close()


if __name__ == "__main__":
    verify()
