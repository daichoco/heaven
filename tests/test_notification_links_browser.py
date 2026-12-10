"""Verify notification links against the published report pages."""

import sys
import unittest
from pathlib import Path
from urllib.parse import quote, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import report_change_summary as summary


class NotificationLinksBrowserTests(unittest.TestCase):
    def test_links_open_the_correct_record_in_view(self):
        cases = (
            ("tokai_final_report.html", ".article-entry a.link-button", summary.tokai_label, "url"),
            ("ns_senmon_report.html", ".review-item .review-meta a", summary.ns_label, "url"),
            ("okinilove_remove_unknown.html", ".review-item .review-meta a", summary.okinilove_label, "report_url"),
        )
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)

            def serve(route):
                url = urlsplit(route.request.url)
                path = ROOT / "docs" / url.path.lstrip("/")
                if url.netloc != "report.invalid" or not path.is_file():
                    route.abort()
                    return
                content_type = {
                    ".css": "text/css",
                    ".js": "application/javascript",
                    ".json": "application/json",
                }.get(path.suffix, "text/html")
                route.fulfill(status=200, content_type=content_type, body=path.read_bytes())

            context.route("**/*", serve)
            for filename, selector, make_label, url_field in cases:
                html = (ROOT / "docs" / filename).read_text(encoding="utf-8")
                links = BeautifulSoup(html, "html.parser").select(selector)
                self.assertTrue(links, filename)
                for index in {len(links) // 4, len(links) * 3 // 4}:
                    record = links[index]["href"]
                    with self.subTest(page=filename, record=record):
                        label = make_label({url_field: record})
                        link = label.split("\n  レポート: ", 1)[1]
                        page = context.new_page()
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(link.replace(summary.PAGES_BASE, "https://report.invalid/"), wait_until="networkidle")
                        result = page.evaluate("""([selector, record]) => {
                            const target = [...document.querySelectorAll(selector)]
                                .find(link => link.href === new URL(record).href);
                            if (!target) return null;
                            const rect = target.getBoundingClientRect();
                            const details = [];
                            for (let node = target; node; node = node.parentElement) {
                                if (node.tagName === 'DETAILS') details.push(node.open);
                                if (node.hidden) return {hidden: true};
                            }
                            return {top: rect.top, bottom: rect.bottom, height: innerHeight, details};
                        }""", [selector, record])
                        self.assertIsNotNone(result)
                        self.assertNotIn("hidden", result)
                        self.assertTrue(all(result["details"]))
                        self.assertGreaterEqual(result["top"], 0)
                        self.assertLessEqual(result["bottom"], result["height"])
                        self.assertEqual(errors, [])
                        page.close()

                first = links[0]
                if filename == "tokai_final_report.html":
                    query = first.find_parent(class_="article-entry")["data-search"]
                    search_id = "reportSearch"
                else:
                    query = first.find_parent(class_="detail-row").find_previous_sibling("tr")["data-search"]
                    search_id = "search"
                with self.subTest(page=filename, link="legacy"):
                    page = context.new_page()
                    page.goto(f"https://report.invalid/{filename}#search={quote(query)}", wait_until="networkidle")
                    self.assertEqual(page.locator("#" + search_id).input_value(), query)
                    result = page.evaluate("""([selector, record]) => {
                        const link = [...document.querySelectorAll(selector)]
                            .find(node => node.href === new URL(record).href);
                        const row = link.closest('.article-entry, .detail-row');
                        return row.classList.contains('article-entry')
                            ? !row.hidden && !row.closest('.report-entry').hidden
                            : !row.previousElementSibling.hidden;
                    }""", [selector, first["href"]])
                    self.assertTrue(result)
                    page.close()
            context.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
