"""Run against a production Next.js server with Playwright and Chromium."""

import os

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"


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
        assert len(links) == 18
        for route, title in links:
            tab.goto(BASE + route)
            tab.locator(".ticker").wait_for()
            assert tab.locator("h1").inner_text() == title
            tab.locator("main .panel:not(.skeleton)").first.wait_for()
            for width in [320, 390, 768, 1080, 1440]:
                tab.set_viewport_size({"width": width, "height": 850})
                assert tab.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), (route, width)
        print("18 routes × 5 widths passed")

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
            click(period)
            assert (
                tab.get_by_text(period, exact=True).get_attribute("aria-pressed")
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
        tab.get_by_label("Target price").fill("900")
        click("Create alert")
        click("Remove")
        tab.goto(BASE + "/paper")
        tab.get_by_label("Quantity").fill("2")
        click("Simulate buy")
        tab.get_by_text("2 × ₹1,462.35").wait_for()
        tab.goto(BASE + "/backtesting")
        click("Run simulation")
        tab.locator("p[role=status]").wait_for()
        tab.goto(BASE + "/assistant")
        click("Top risk")
        tab.locator("p[role=status]").get_by_text(
            "Red Sea shipping", exact=False
        ).wait_for()
        tab.goto(BASE + "/news")
        tab.get_by_label("Category").select_option("Commodities")
        assert tab.locator("details").count() == 1
        tab.locator("summary").click()
        tab.locator("details p").wait_for()
        tab.goto(BASE + "/calendar")
        tab.get_by_label("Category").select_option("US")
        assert tab.locator(".entry").count() == 1
        tab.goto(BASE + "/predictions")
        tab.get_by_label("Group").select_option("Bearish")
        assert tab.locator("tbody tr").count() == 5
        tab.goto(BASE + "/global")
        tab.get_by_label("Chart instrument").select_option("DAX")
        assert tab.get_by_label("Chart instrument").input_value() == "DAX"
        tab.goto(BASE + "/metals")
        tab.get_by_label("Chart instrument").select_option("SILVER")
        assert tab.get_by_label("Chart instrument").input_value() == "SILVER"
        tab.goto(BASE + "/markets")
        tab.get_by_label("Group").select_option("Stocks")
        tab.get_by_label("Sort").select_option("Price ↓")
        assert "TCS" in tab.locator("tbody tr").first.inner_text()
        assert not errors, errors
        print(
            "Chart, search, filters, previews, watchlist, navigation and local tools passed"
        )
        browser.close()


if __name__ == "__main__":
    verify()
