import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import report_change_summary as rcs


class ReportChangeSummaryTest(unittest.TestCase):
    def test_tokai_requires_high_total_and_repeat(self):
        self.assertTrue(rcs.tokai_high({"total_point": 80, "repeat": "返す（リピートする）"}))
        self.assertFalse(rcs.tokai_high({"total_point": 85, "repeat": "返さない（リピートしない）"}))
        self.assertFalse(rcs.tokai_high({"total_point": 79, "repeat": "返す（リピートする）"}))

    def test_tokai_highlight_requires_report_to_be_included(self):
        visible = {
            "url": "https://example.invalid/visible",
            "shop_name": "店",
            "name": "掲載対象",
            "total_point": 90,
            "repeat": "返す（リピートする）",
        }
        filtered = {
            "url": "https://example.invalid/filtered",
            "shop_name": "店",
            "name": "年齢条件で除外",
            "total_point": 90,
            "repeat": "返す（リピートする）",
        }
        included_urls = {visible["url"]}
        added, deleted, high = rcs.compare(
            [], [visible, filtered], rcs.tokai_key,
            lambda record: rcs.tokai_highlight(record, included_urls),
        )
        self.assertEqual(len(added), 2)
        self.assertEqual(deleted, [])
        self.assertEqual(high, [visible])

    def test_ns_total_threshold(self):
        self.assertTrue(rcs.ns_high({"details": {rcs.NS_TOTAL_KEY: "80点"}}))
        self.assertFalse(rcs.ns_high({"details": {rcs.NS_TOTAL_KEY: "75点"}}))
        self.assertFalse(rcs.ns_high({"details": {}}))

    def test_ns_high_individual_person_or_play_score_qualifies(self):
        for key, _ in rcs.NS_PERSON_PLAY_SCORE_KEYS:
            with self.subTest(key=key):
                self.assertTrue(rcs.ns_high({"details": {key: "90点"}}))
                self.assertFalse(rcs.ns_high({"details": {key: "89点"}}))

    def test_ns_repeat_visit_qualifies_from_second_visit(self):
        self.assertTrue(rcs.ns_high({"details": {rcs.NS_REPEAT_KEY: "2回目"}}))
        self.assertTrue(rcs.ns_high({"details": {rcs.NS_REPEAT_KEY: "4回以上"}}))
        self.assertFalse(rcs.ns_high({"details": {rcs.NS_REPEAT_KEY: "初めて"}}))

    def test_ns_high_handles_missing_or_malformed_details(self):
        self.assertFalse(rcs.ns_high({}))
        self.assertFalse(rcs.ns_high({"details": None}))
        self.assertFalse(rcs.ns_high({"details": "invalid"}))

    def test_ns_label_shows_matching_score_evidence(self):
        label = rcs.ns_label({
            "shop_name": "アイドルラボ",
            "name": "のあ",
            "url": "https://example.invalid/report",
            "details": {
                rcs.NS_TOTAL_KEY: "総合満足度80点",
                "プレイルーム（点数）": "95点",
                "膣の具合（点数）": "100点",
                rcs.NS_REPEAT_KEY: "2回目",
            },
        })
        self.assertIn("アイドルラボ のあ 総合80点 / 膣100点 / リピート2回目", label)
        self.assertNotIn("プレイルーム", label)

    def test_okinilove_stars(self):
        self.assertTrue(rcs.okinilove_high({"evaluations": "評価 ★★★★☆ →記事リンク", "age": "30"}))
        self.assertTrue(rcs.okinilove_high({"evaluations": "最高評価 ★★★★★ →記事リンク", "age": 25}))
        self.assertFalse(rcs.okinilove_high({"evaluations": "評価 ★★★★★ →記事リンク", "age": 31}))
        self.assertFalse(rcs.okinilove_high({"evaluations": "評価 ★★★★☆ →記事リンク", "age": None}))
        self.assertFalse(rcs.okinilove_high({"evaluations": "評価 ★★★☆☆ →記事リンク", "age": "25"}))

    def test_compare_counts_added_and_deleted(self):
        old = [{"post_id": 1, "name": "a"}, {"post_id": 2, "name": "b"}]
        new = [{"post_id": 2, "name": "b"}, {"post_id": 3, "name": "c", "details": {rcs.NS_TOTAL_KEY: "95点"}}]
        added, deleted, high = rcs.compare(old, new, rcs.ns_key, rcs.ns_high)
        self.assertEqual([r["post_id"] for r in added], [3])
        self.assertEqual([r["post_id"] for r in deleted], [1])
        self.assertEqual(len(high), 1)

    def test_summary_text(self):
        results = {"東海": ([], [{}], [], rcs.tokai_label)}
        self.assertEqual(rcs.summarize(results), "東海: 追加0件 / 削除1件")

    def test_person_link_preserves_record_url_and_fragment(self):
        record = "https://example.com/article?foo=1&bar=2#人物"
        link = rcs.person_link("tokai_final_report.html", record)
        self.assertTrue(link.startswith(rcs.PAGES_BASE + "tokai_final_report.html?record="))
        self.assertEqual(parse_qs(urlsplit(link).query)["record"], [record])
        self.assertEqual(urlsplit(link).fragment, "")
        for invalid in ("", None, "not-a-url", "javascript:alert(1)", "https://[invalid"):
            self.assertEqual(rcs.person_link("x.html", invalid), "")

    def test_label_includes_person_link(self):
        label = rcs.tokai_label({"shop_name": "店", "name": "あかね", "total_point": 85, "url": "https://example/a"})
        link = label.split("\n  レポート: ", 1)[1]
        self.assertEqual(parse_qs(urlsplit(link).query)["record"], ["https://example/a"])
        self.assertTrue(link.startswith(rcs.PAGES_BASE + "tokai_final_report.html?record="))

    def test_all_sources_link_their_original_record(self):
        for label_fn, page, field in (
            (rcs.tokai_label, "tokai_final_report.html", "url"),
            (rcs.ns_label, "ns_senmon_report.html", "url"),
            (rcs.okinilove_label, "okinilove_remove_unknown.html", "report_url"),
        ):
            with self.subTest(page=page):
                record_url = "https://example.invalid/article#person"
                label = label_fn({field: record_url})
                link = label.split("\n  レポート: ", 1)[1]
                self.assertEqual(urlsplit(link).path, "/heaven/" + page)
                self.assertEqual(parse_qs(urlsplit(link).query)["record"], [record_url])
                self.assertNotIn("レポート:", label_fn({}))


if __name__ == "__main__":
    unittest.main()
