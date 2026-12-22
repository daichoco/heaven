import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from okinilove import scrape_okinilove as so

HTML = """
<div>
<h3><a name="abc"></a>one</h3>
<h4>レポート内容補足などあれば</h4>本文A<br>[公開日2026/11/03]<br>
<h3><a name="def"></a>two</h3>
<h4>レポート内容補足などあれば</h4>本文B<br>
<h3><a name="ghi"></a>three</h3>
</div>
"""


class PublishedDateTest(unittest.TestCase):
    def setUp(self):
        self.soup = BeautifulSoup(HTML, "html.parser")

    def test_date_is_extracted_per_fragment(self):
        self.assertEqual(
            so.extract_published_date(self.soup, "https://okinilove.com/blog-entry-1.html#abc"),
            "2026-11-03",
        )

    def test_missing_date_or_fragment_is_empty(self):
        base = "https://okinilove.com/blog-entry-1.html"
        self.assertEqual(so.extract_published_date(self.soup, base + "#def"), "")
        self.assertEqual(so.extract_published_date(self.soup, base + "#zzz"), "")
        self.assertEqual(so.extract_published_date(self.soup, base), "")

    def test_report_text_excludes_date(self):
        target = self.soup.find(attrs={"name": "abc"}).parent
        self.assertEqual(so._report_text_after(target), "本文A")

    def test_details_preserve_nested_line_breaks_and_paragraphs(self):
        body = BeautifulSoup("""
<div>
<h3><a name="abc"></a>レビュー</h3>
<h4>レポート内容補足などあれば</h4>
<div>1行<strong>目</strong><br>2行目<br> <br>4行目</div> <p>次の段落<span>[公開日2026/11/03]</span>公開日より後</p>
<h4>その他</h4><p>別項目</p>
</div>
""", "html.parser")
        details = so.parse_report_details(body, "abc")
        self.assertEqual(details["report_text"], "1行目\n2行目\n\n4行目\n次の段落")
        self.assertEqual(details["published_date"], "2026-11-03")

    def test_restore_only_flattened_bodies_with_matching_cached_content(self):
        url = "https://okinilove.com/blog-entry-1.html"
        rows = [
            {"report_url": url + "#a", "report_text": "第1行 第2行", "extra": 1},
            {"report_url": url + "#b", "report_text": "異なる本文"},
            {"report_url": url + "#c", "report_text": "既存の\n改行"},
        ]
        detail = {
            url.replace("https:", "http:") + "#a": {"report_text": "第1行\n\n第2行"},
            url + "#b": {"report_text": "別の\n本文"},
            url + "#c": {"report_text": "既存の\n\n改行"},
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "reviews.jsonl"
            so.write_jsonl_records_atomic(rows, path)
            with (patch.object(so, "REVIEWS_JSONL_PATH", path),
                  patch.object(so, "load_report_details", return_value=detail)):
                self.assertEqual(so.backfill_report_line_breaks_from_cache(), 1)
                self.assertEqual(so.backfill_report_line_breaks_from_cache(), 0)
            restored = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(restored, [{**rows[0], "report_text": "第1行\n\n第2行"}, *rows[1:]])


if __name__ == "__main__":
    unittest.main()
