import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]

HTML = """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<link rel="stylesheet" href="common.css"><script src="shop_prices.js"></script>
<script src="common.js" defer></script></head><body>
<div id="shopPriceFilters"><select id="shopPriceBand">
  <option value="">すべて</option><option value="max10000">1万円以下</option>
  <option value="0-10000">1万円未満</option>
</select></div>
<table id="reviews"><tbody>
<tr class="person-row" data-shop="Alpha" data-shop-price="9999" data-shop-price-status="ok">
  <td><a class="profile-link" href="https://www.cityheaven.net/aichi/A1/A2/a/girlid-1/">A</a></td></tr>
<tr class="person-row" data-shop="Beta" data-shop-price="10000" data-shop-price-status="ok">
  <td><a class="profile-link" href="https://www.cityheaven.net/aichi/A1/A2/b/girlid-2/">B</a></td></tr>
<tr class="person-row" data-shop="Gamma" data-shop-price="20000" data-shop-price-status="ok">
  <td><a class="profile-link" href="https://www.cityheaven.net/gifu/A1/A2/c/girlid-3/">C</a></td></tr>
<tr class="person-row" data-shop="Delta" data-shop-price="" data-shop-price-status="unknown">
  <td><a class="profile-link" href="https://example.invalid/person">D</a></td></tr>
</tbody></table>
<script>
function applyFilters() {
  document.querySelectorAll('.person-row').forEach(row => row.hidden = !shopPriceMatches(row));
}
applyFilters();
</script></body></html>"""


class ReportDrawerBrowserTests(unittest.TestCase):
    def test_cascading_filters_and_existing_price_filter(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                resources = {
                    "index.html": ("text/html; charset=utf-8", HTML),
                    "common.js": ("text/javascript; charset=utf-8", (ROOT / "docs/common.js").read_text(encoding="utf-8")),
                    "shop_prices.js": ("text/javascript; charset=utf-8", (ROOT / "docs/shop_prices.js").read_text(encoding="utf-8")),
                    "common.css": ("text/css; charset=utf-8", (ROOT / "docs/common.css").read_text(encoding="utf-8")),
                }
                page.route("**/*", lambda route: route.fulfill(
                    content_type=resources[route.request.url.rsplit("/", 1)[-1]][0],
                    body=resources[route.request.url.rsplit("/", 1)[-1]][1],
                ))
                page.goto("https://report.invalid/index.html")
                page.get_by_role("button", name="レポートメニュー").click()
                page.select_option("#report-region", "aichi")
                self.assertTrue(page.locator('#report-price option[value="2"]').is_disabled())
                page.select_option("#report-price", "1")
                self.assertEqual(page.locator("#report-shop option").all_text_contents(), ["すべての店舗", "Beta"])
                page.select_option("#report-shop", "Beta")
                expect(page.locator(".person-row:visible")).to_have_count(1)
                expect(page.locator(".person-row:visible")).to_contain_text(["B"])
                page.get_by_role("button", name="メニューを閉じる").click()
                page.locator(".mobile-filters > summary").click()
                page.select_option("#shopPriceBand", "0-10000")
                expect(page.locator(".person-row:visible")).to_have_count(0)
                page.select_option("#shopPriceBand", "")
                page.get_by_role("button", name="レポートメニュー").click()
                page.select_option("#report-region", "gifu")
                self.assertEqual(page.locator("#report-price").input_value(), "")
                self.assertEqual(page.locator("#report-shop").input_value(), "")
                expect(page.locator(".person-row:visible")).to_contain_text(["C"])
                page.select_option("#report-region", "unknown")
                page.select_option("#report-price", "unknown")
                expect(page.locator(".person-row:visible")).to_contain_text(["D"])
                page.get_by_role("button", name="地域・価格帯・店舗を解除").click()
                page.get_by_role("button", name="メニューを閉じる").click()
                page.select_option("#shopPriceBand", "max10000")
                expect(page.locator(".person-row:visible")).to_contain_text(["A", "B"])
            finally:
                browser.close()

    def test_index_calendar_members_are_visibly_filtered(self):
        html = """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<link rel="stylesheet" href="common.css"><script src="common.js" defer></script>
<style>.member { display: flex; }</style></head><body><div class="calendar-grid">
<div class="member"><div class="member-name"><a href="https://www.cityheaven.net/gifu/A1/A2/a/girlid-1/">A</a>（Alpha）</div></div>
<div class="member"><div class="member-name"><a href="https://www.cityheaven.net/aichi/A1/A2/b/girlid-2/">B</a>（Beta）</div></div>
</div></body></html>"""
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page()
                resources = {
                    "index.html": ("text/html; charset=utf-8", html),
                    "common.js": ("text/javascript; charset=utf-8", (ROOT / "docs/common.js").read_text(encoding="utf-8")),
                    "common.css": ("text/css; charset=utf-8", (ROOT / "docs/common.css").read_text(encoding="utf-8")),
                }
                page.route("**/*", lambda route: route.fulfill(
                    content_type=resources[route.request.url.rsplit("/", 1)[-1]][0],
                    body=resources[route.request.url.rsplit("/", 1)[-1]][1],
                ))
                page.goto("https://report.invalid/index.html")
                page.get_by_role("button", name="レポートメニュー").click()
                page.select_option("#report-region", "gifu")
                page.select_option("#report-price", "unknown")
                page.select_option("#report-shop", "Alpha")
                page.get_by_role("button", name="メニューを閉じる").click()
                expect(page.locator(".member:visible")).to_have_count(1)
                expect(page.locator(".member:visible")).to_contain_text(["Alpha"])
            finally:
                browser.close()

    def test_grouped_reports_show_only_articles_for_selected_shop(self):
        import sys

        import pandas as pd

        sys.path.insert(0, str(ROOT / "src"))
        from tokai_fuzoku.html_render import generate_html

        url = "https://www.cityheaven.net/aichi/A1/A2/a/girlid-1/"
        records = [
            {"girl_url": url, "url": f"https://example.invalid/{shop}", "shop_name": shop,
             "type": "type", "name": "Person", "date": date, "total_point": 80}
            for shop, date in (("Alpha", "2026-01-01"), ("Beta", "2026-02-01"))
        ]
        with patch("tokai_fuzoku.html_render.load_cache", return_value={}):
            html = generate_html(pd.DataFrame(records))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page()
                resources = {"tokai.html": ("text/html; charset=utf-8", html)}
                for name in ("common.js", "shop_prices.js", "common.css", "shop_prices.css"):
                    mime = "text/javascript" if name.endswith(".js") else "text/css"
                    resources[name] = (mime + "; charset=utf-8", (ROOT / "docs" / name).read_text(encoding="utf-8"))
                def respond(route):
                    resource = resources.get(route.request.url.rsplit("/", 1)[-1])
                    if resource:
                        route.fulfill(content_type=resource[0], body=resource[1])
                    else:
                        route.abort()

                page.route("**/*", respond)
                page.goto("https://report.invalid/tokai.html")
                page.get_by_role("button", name="レポートメニュー").click()
                page.select_option("#report-region", "aichi")
                page.select_option("#report-price", "unknown")
                page.select_option("#report-shop", "Alpha")
                expect(page.locator(".article-entry:not([hidden])")).to_have_count(1)
                self.assertEqual(page.locator(".article-entry:not([hidden])").get_attribute("data-shop"), "Alpha")
                expect(page.locator("#filterCount")).to_contain_text("1 人 / 1 件")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
