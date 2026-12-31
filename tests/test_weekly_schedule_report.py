import asyncio
import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import generate_weekly_schedule_report as weekly
from ns_senmon import profile_images
from generate_booking_difficulty_report import TOTAL_KEY


def profile(number):
    return f"https://www.cityheaven.net/gifu/A2101/shop/girlid-{number}/"


def tokai(number, point=90, **extra):
    return {
        "url": f"https://example.invalid/article-{number}",
        "girl_url": profile(number),
        "name": f"人物{number}",
        "shop_name": "店舗",
        "total_point": point,
        **extra,
    }


def datasets(ns=(), oki=(), tokai_rows=()):
    return [
        ("NS専門", "ns_senmon", list(ns)),
        ("オキニラブ", "okinilove", list(oki)),
        ("東海風俗", "tokai_fuzoku", list(tokai_rows)),
    ]


def calendar_html(rows):
    return '<div id="syukin_month">' + "".join(
        f'<div class="girlitem_waku"><span class="girlitem_waku_left">{date}</span>'
        f'<span class="girlitem_waku_right">{status}</span></div>'
        for date, status in rows
    ) + "</div>"


def expanded_saved_output(*args, **kwargs):
    """Inspect persisted listing/body payloads without relying on initial DOM pagination."""
    assets = {}
    page = BeautifulSoup(weekly.render_html(*args, **kwargs, assets=assets), "html.parser")
    page.tbody.clear()
    for name, content in assets.items():
        if name.startswith("list-"):
            for html in json.loads(content)["rows"].values():
                page.tbody.append(BeautifulSoup(html, "html.parser").tr)
    for person in page.select(".person-row"):
        url = person["data-body-url"]
        if not url:
            continue
        bodies = json.loads(assets[url.rsplit("/", 1)[-1]])["sources"]
        for button in person.select(".review-toggle"):
            row = BeautifulSoup(
                f'<tr id="{button["aria-controls"]}" class="review-row" hidden><td colspan="8"></td></tr>',
                "html.parser",
            ).tr
            row.td.append(BeautifulSoup(bodies[button["data-source"]], "html.parser"))
            page.tbody.append(row)
    return str(page)


class RankingTests(unittest.TestCase):
    def test_all_reviews_not_just_booking_candidates_and_equal_source_weight(self):
        one = tokai(1, 100)
        duplicate = {**one, "url": one["url"].replace("https:", "http:"),
                     "girl_url": profile(1) + "diary/?lo=1#top"}
        ns = {"url": "https://ns.invalid/1", "cityheaven_url": profile(1),
              "details": {TOTAL_KEY: "80点"}, "name": "別名"}
        oki = {"report_url": "https://oki.invalid/1#review", "girl_url": profile(1),
               "evaluations": "★★★★★", "girl_name": "人物1"}
        people = weekly.rank_people(datasets(
            ns=[ns], oki=[oki],
            tokai_rows=[one, duplicate, tokai(2, 0), tokai(3, None)],
        ))
        self.assertEqual(len(people), 2)
        first = people[0]
        self.assertEqual(first["profile_url"], profile(1))
        self.assertEqual(first["source_count"], 3)
        self.assertEqual(first["review_count"], 3)
        self.assertFalse(first["provisional"])
        self.assertAlmostEqual(first["score"], (75 + 50 + 50) / 3)
        self.assertEqual(set(first["names"]), {"人物1", "別名"})
        self.assertEqual(people[1]["score"], 25)
        self.assertTrue(people[1]["provisional"])

    def test_unambiguous_saved_external_person_link_recovers_missing_cityheaven_link(self):
        url = "https://www.yoasobi.co.jp/tokai/deli/shop/9946/girl/1159164/"
        rows = [
            {"girl_name": "まき", "girl_url": url + "?aid=ad_001", "cityheaven_url": profile(38228220),
             "report_url": "https://okinilove.com/blog-entry-1470.html#pow", "evaluations": "★★★★★"},
            {"girl_name": "まき", "girl_url": url, "cityheaven_url": None,
             "report_url": "https://okinilove.com/blog-entry-2278.html#makoto", "evaluations": "★★★★☆"},
        ]
        people = weekly.rank_people(datasets(oki=rows))
        self.assertEqual(len(people), 1)
        self.assertEqual(people[0]["review_count"], 2)
        self.assertEqual(people[0]["ratings"]["オキニラブ"]["mean"], 4.5)
        self.assertEqual(people, weekly.rank_people(datasets(oki=[
            rows[0], {**rows[1], "cityheaven_url": profile(38228220)},
        ])))
        self.assertEqual(len(people[0]["reports"]), 2)
        self.assertIsNone(rows[1]["cityheaven_url"])
        page = BeautifulSoup(expanded_saved_output(people, weekly.schedule_dates(), {}, {}), "html.parser")
        self.assertEqual(len(page.select(".saved-report")), 2)
        self.assertIn("オキニラブ 2件", page.select_one(".review-toggle").get_text())
        for other_url in [
            url.replace("1159164", "9999999"), "https://example.invalid/girl/1159164/",
            "https://www.yoasobi.co.jp/tokai/deli/shop/9946/",
        ]:
            separate = [rows[0], {**rows[1], "girl_url": other_url}]
            self.assertEqual(len(weekly.rank_people(datasets(oki=separate))), 2)
        conflicting = rows + [{
            **rows[0], "cityheaven_url": profile(2),
            "report_url": "https://okinilove.com/blog-entry-3.html",
        }]
        self.assertEqual(len(weekly.rank_people(datasets(oki=conflicting))), 3)

    def test_external_aliases_apply_across_sources_before_scores_and_deduplication(self):
        external = "https://www.yoasobi.co.jp/tokai/fuzoku/shop/10579/girl/850638/"
        oki = {"girl_name": "別名", "girl_url": external + "?aid=ad_001",
               "cityheaven_url": profile(7), "report_url": "https://okinilove.com/blog-entry-7.html",
               "evaluations": "★★★★★", "report_text": "保存本文"}
        review = tokai(7, 80, girl_url=external, total_comment="別評価元の本文")
        people = weekly.rank_people(datasets(oki=[oki], tokai_rows=[
            review, {**review, "url": review["url"].replace("https:", "http:")},
        ]))
        self.assertEqual(len(people), 1)
        person = people[0]
        self.assertEqual(person["source_count"], 2)
        self.assertEqual(person["review_count"], 2)
        self.assertEqual(len(person["reports"]), 2)
        self.assertEqual(person["ratings"]["東海風俗"]["mean"], 80)
        self.assertEqual(person["ratings"]["東海風俗"]["count"], 1)
        self.assertEqual(person["score"], 50)
        self.assertEqual((person["rank"], person["tier"]), (1, "S"))
        ambiguous = weekly.rank_people(datasets(oki=[oki], tokai_rows=[
            {**review, "cityheaven_url": profile(8)}, {**review, "url": "https://example.invalid/other"},
        ]))
        self.assertEqual(len(ambiguous), 3)
        self.assertFalse(weekly.external_person_key("https://www.yoasobi.co.jp/tokai/fuzoku/shop/10579/"))
        mobile = "http://www.yoasobi.co.jp/mb/st_item.cfm?ii=895736&aid=ad_001"
        mobile_people = weekly.rank_people(datasets(oki=[
            {**oki, "girl_url": mobile},
            {**oki, "girl_url": mobile.replace("&aid=ad_001", ""), "cityheaven_url": None,
             "report_url": "https://okinilove.com/blog-entry-8.html", "evaluations": "★★★☆☆"},
        ]))
        self.assertEqual(len(mobile_people), 1)
        self.assertEqual(mobile_people[0]["review_count"], 2)
        self.assertEqual(mobile_people[0]["ratings"]["オキニラブ"]["mean"], 4)
        self.assertFalse(weekly.external_person_key("http://www.yoasobi.co.jp/mb/st_item.cfm"))
        self.assertFalse(weekly.external_person_key("http://www.yoasobi.co.jp/mb/st_item.cfm?ii=1&ii=2"))

    def test_missing_sources_are_not_zero_and_review_fragments_remain_distinct(self):
        rows = [
            tokai(1, 100, url="http://example.invalid/a#one"),
            tokai(1, 100, url="https://example.invalid/a#two"),
            tokai(2, 50),
        ]
        first = weekly.rank_people(datasets(tokai_rows=rows))[0]
        self.assertEqual(first["review_count"], 2)
        self.assertAlmostEqual(first["score"], 250 / 3)
        self.assertEqual(first["tier"], "S")

    def test_only_cityheaven_profiles_merge_not_names_or_external_urls(self):
        rows = [
            tokai(1, girl_url="https://other.invalid/person"),
            tokai(2, girl_url="https://other.invalid/person", name="人物1"),
            tokai(3, girl_url=""),
            tokai(4, girl_url="", name="人物3"),
        ]
        people = weekly.rank_people(datasets(tokai_rows=rows))
        self.assertEqual(len(people), 4)
        self.assertTrue(all(not person["profile_url"] for person in people))
        self.assertEqual(weekly.selected_people(people), [])

    def test_unmatched_duplicate_articles_still_count_once(self):
        row = tokai(1, girl_url="")
        people = weekly.rank_people(datasets(tokai_rows=[
            row, {**row, "url": row["url"].replace("https:", "http:")},
        ]))
        self.assertEqual(len(people), 1)
        self.assertEqual(people[0]["review_count"], 1)

    def test_cityheaven_normalization_and_host_validation(self):
        for value in [
            profile(1) + "diary/?lo=1#top",
            profile(1).replace("https://www.", "http://WWW."),
            profile(1).replace("www.cityheaven", "cityheaven"),
        ]:
            self.assertEqual(weekly.cityheaven_profile_url(value), profile(1))
        for value in [
            "https://evilcityheaven.net/x/girlid-1/",
            "https://www.cityheaven.net.evil.invalid/x/girlid-1/",
            "https://www.cityheaven.net/shop/", "javascript:alert(1)",
            "https://user:pass@www.cityheaven.net/x/girlid-1/",
            "https://www.cityheaven.net:8080/x/girlid-1/",
            "https://[broken", None,
        ]:
            self.assertEqual(weekly.cityheaven_profile_url(value), "")

    def test_original_ratings_and_historical_ages(self):
        people = weekly.rank_people(datasets(
            ns=[{"url": "ns", "cityheaven_url": profile(1),
                 "details": {TOTAL_KEY: "80点", "推定年齢": "29歳"}}],
            oki=[{"report_url": "oki", "girl_url": profile(1), "age": "31",
                  "evaluations": "★★★★☆"}],
            tokai_rows=[tokai(1, 0, predict_age=None), tokai(2, predict_age=0)],
        ))
        first = next(p for p in people if p["profile_url"] == profile(1))
        self.assertEqual(first["reported_ages"], [29, 31])
        self.assertEqual(next(p for p in people if p["profile_url"] == profile(2))["reported_ages"], [])
        html = expanded_saved_output(people, weekly.schedule_dates(), {}, {})
        self.assertIn("元評価平均 80.00/100点（1件）", html)
        self.assertIn("元評価平均 ★4.00/5（1件）", html)
        self.assertIn("元評価平均 0.00/100点（1件）", html)
        self.assertIn("現在年齢とは限りません", html)

    def test_individual_saved_reports_scores_bodies_and_safe_links(self):
        row = tokai(1, 90, total_comment="<script>本文</script> \n次の行", date="2026-01-02")
        people = weekly.rank_people(datasets(tokai_rows=[
            row, {**row, "url": row["url"].replace("https:", "http:")},
            tokai(1, None, url="javascript:alert(1)", total_comment="未評価本文"),
        ]))
        self.assertEqual(len(people[0]["reports"]), 2)
        page = BeautifulSoup(weekly.render_reports(people[0]), "html.parser")
        self.assertEqual(len(page.select(".saved-report")), 2)
        self.assertIn("元評価 90/100点", page.get_text())
        self.assertIn("2026-01-02", page.get_text())
        self.assertIn("<script>本文</script>", page.get_text())
        self.assertEqual(page.select_one(".saved-field p").get_text(), row["total_comment"])
        self.assertIn("未評価本文", page.get_text())
        self.assertFalse(page.select("script"))
        self.assertTrue(all(link["href"].startswith("https:") for link in page.select("a")))

    def test_calendar_style_review_buttons_group_sources_in_full_width_rows(self):
        people = weekly.rank_people(datasets(
            ns=[{"url": "https://ns.invalid/1", "cityheaven_url": profile(1),
                 "details": {TOTAL_KEY: "80点", "総合コメント": "NS本文"}}],
            oki=[{"report_url": "https://oki.invalid/1", "girl_url": profile(1),
                  "evaluations": "★★★★☆", "report_text": "星の本文"}],
            tokai_rows=[tokai(1, 90, total_comment="東海本文"),
                        tokai(1, 80, url="https://tokai.invalid/2", total_comment="二件目")],
        ))
        page = BeautifulSoup(expanded_saved_output(people, weekly.schedule_dates(), {}, {}), "html.parser")
        buttons = page.select(".review-toggle")
        self.assertEqual(len(buttons), 3)
        self.assertEqual(len(page.select(".person-row")), 1)
        self.assertEqual(len(page.select(".review-row")), 3)
        for button, label, count in zip(buttons, ["NS専門", "オキニラブ", "東海風俗"], [1, 1, 2]):
            self.assertIn(label, button.get_text())
            self.assertIn(f"{count}件", button.get_text())
            self.assertEqual(button["aria-expanded"], "false")
            row = page.find(id=button["aria-controls"])
            self.assertTrue(row.has_attr("hidden"))
            self.assertEqual(row.td["colspan"], "8")
            self.assertEqual(len(row.select(".saved-report")), count)
            self.assertFalse(row.select("details:not(.saved-report)"))
            for heading in row.select("h3"):
                self.assertIn(label, heading.get_text())
        self.assertIn("二件目", page.get_text())

    def test_ui_links_have_labels_without_raw_urls_and_saved_body_is_unchanged(self):
        body = "本文のURLは残す https://example.invalid/body"
        people = weekly.rank_people(datasets(tokai_rows=[tokai(1, total_comment=body)]))
        page = BeautifulSoup(
            expanded_saved_output(people, weekly.schedule_dates(), {}, {}), "html.parser"
        )
        profile_link = page.select_one(".person-name > a")
        self.assertEqual(profile_link["href"], profile(1))
        self.assertEqual(profile_link.get_text(), "人物1")
        self.assertNotIn(profile(1), page.get_text())
        source_link = page.select_one(".saved-report a")
        self.assertEqual(source_link.get_text(), "元レポート")
        self.assertEqual(source_link["href"], "https://example.invalid/article-1")
        self.assertNotIn(source_link["href"], page.get_text())
        self.assertEqual(page.select_one(".saved-field p").get_text(), body)

    def test_tokai_details_match_calendar_labels_order_scores_and_comments(self):
        from tokai_fuzoku.html_render import REPORT_DETAIL_FIELDS, render_report_entry

        record = tokai(1, 88, date="2026-02-01", play_time="120分", total_cost="70000円",
                       face_score=85, face_feature="顔の説明\n改行を維持",
                       style_score=95, style_comment="スタイル",
                       cup="Eカップ", pie_comment="胸", panel_point=40, panel_gap="パネル",
                       play_score=80, play_comment="<script>unsafe</script>",
                       total_comment="総合本文", repeat="返す（リピートする）", repeat_comment="理由")
        person = weekly.rank_people(datasets(tokai_rows=[record]))[0]
        page = BeautifulSoup(weekly.render_reports(person), "html.parser")
        reference = BeautifulSoup(render_report_entry(record, 0), "html.parser")
        fields = page.select(".tokai-evaluations > li")
        labels = [item.select_one("strong").get_text().removesuffix(":") for item in fields]
        self.assertEqual(labels, [item.get_text() for item in reference.select(".score-label")])
        self.assertEqual([item.p.get_text() for item in fields],
                         [item.get_text() for item in reference.select(".report-comment p")])
        self.assertEqual(len(fields), len(REPORT_DETAIL_FIELDS))
        self.assertFalse(page.select("script"))
        self.assertIn("元評価 88/100点", page.h3.get_text())
        self.assertEqual(page.select_one("a")["href"], record["url"])
        self.assertNotIn("face_feature", page.get_text())
        record["face_score"] = None
        person = weekly.rank_people(datasets(tokai_rows=[record]))[0]
        missing_score = BeautifulSoup(weekly.render_reports(person), "html.parser")
        self.assertIn("顔の説明\n改行を維持", missing_score.get_text())
        self.assertNotIn("None", missing_score.get_text())

    def test_long_okinilove_body_uses_matching_saved_summary_only(self):
        long_body = "挨拶。\n" + "本文" * 150
        rows = [
            {"report_url": "http://okinilove.com/blog-entry-1.html#a", "girl_url": profile(1),
             "evaluations": "★★★★☆", "report_text": long_body},
            {"report_url": "https://okinilove.com/blog-entry-1.html#b", "girl_url": profile(1),
             "evaluations": "★★★★☆", "report_text": long_body + "追記"},
            {"report_url": "https://okinilove.com/blog-entry-1.html#c", "girl_url": profile(1),
             "evaluations": "★★★★☆", "report_text": "短い本文"},
        ]
        summaries = {
            f"https://okinilove.com/blog-entry-1.html#{fragment}": {
                "text_hash": weekly.okini_text_hash(text), "summary": f"・要約{fragment}",
            }
            for fragment, text in (("a", long_body.replace("\n", " ")), ("b", long_body), ("c", "短い本文"))
        }
        person = weekly.rank_people(datasets(oki=rows))[0]
        with patch.object(weekly, "okini_summaries", return_value=summaries):
            page = BeautifulSoup(weekly.render_reports(person), "html.parser")
        fields = {
            report.a["href"].rsplit("#", 1)[1]: [
                (field.strong.get_text(), field.p.get_text()) for field in report.select(".saved-field")
            ][0]
            for report in page.select(".saved-report")
        }
        self.assertEqual(fields["a"], ("要約", "・要約a"))
        self.assertEqual(fields["b"], ("report_text", long_body + "追記"))
        self.assertEqual(fields["c"], ("report_text", "短い本文"))

    def test_person_card_separates_identity_ranking_badges_and_original_ratings(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))
        page = BeautifulSoup(
            expanded_saved_output(people, weekly.schedule_dates(), {}, {}), "html.parser"
        )
        cell = page.select_one(".shop-cell")
        self.assertEqual(cell.select_one(".person-name").get_text(), "人物1")
        metrics = cell.select(".ranking-metrics > div")
        self.assertEqual([metric.dt.get_text() for metric in metrics], ["横断順位", "横断相対スコア"])
        self.assertEqual([metric.dd.get_text() for metric in metrics], ["1位", "50.00/100"])
        self.assertEqual(cell.select_one(".tier-badge").get_text(), "区分 S")
        self.assertEqual(cell.select_one(".status-badge").get_text(), "暫定")
        counts = cell.select(".rating-counts > div")
        self.assertEqual([(item.dt.get_text(), item.dd.get_text()) for item in counts],
                         [("評価元", "1サイト"), ("評価", "1件")])
        self.assertEqual(cell.select_one(".original-ratings > strong").get_text(), "元レポートの評価")
        self.assertNotIn(" / ", cell.select_one(".rank-info").get_text())

    def test_percentile_boundaries_and_small_populations(self):
        for size, expected_s, expected_a in [
            (0, 0, 0), (1, 1, 0), (2, 1, 0), (3, 1, 0),
            (4, 1, 0), (5, 1, 1), (10, 1, 2), (20, 2, 3), (21, 3, 3),
        ]:
            with self.subTest(size=size):
                people = weekly.rank_people(datasets(
                    tokai_rows=[tokai(i, i) for i in range(size)]
                ))
                self.assertEqual(sum(p["tier"] == "S" for p in people), expected_s)
                self.assertEqual(sum(p["tier"] == "A" for p in people), expected_a)
                self.assertEqual(len(weekly.selected_people(people)), expected_s)
                self.assertEqual(len(weekly.selected_people(people, True)), expected_s + expected_a)

    def test_boundary_ties_use_competition_rank_and_expand_upper_tier(self):
        rows = [tokai(i, value) for i, value in enumerate(
            [100, 100, 90, 80, 80, 80, 70, 60, 50, 40, 30, 20, 10, 9, 8, 7, 6, 5, 4, 3]
        )]
        people = weekly.rank_people(datasets(tokai_rows=rows))
        self.assertEqual([p["rank"] for p in people[:7]], [1, 1, 3, 4, 4, 4, 7])
        self.assertEqual([p["tier"] for p in people[:7]], ["S", "S", "A", "A", "A", "A", "対象外"])
        all_tied = weekly.rank_people(datasets(tokai_rows=[tokai(i) for i in range(10)]))
        self.assertTrue(all(p["tier"] == "S" for p in all_tied))

    def test_selected_people_high_rated_picks_all_matching_with_profile(self):
        rows = [
            tokai(1, 85, repeat="返す"),
            tokai(2, 85, repeat="微妙"),
            tokai(3, 70, repeat="返す"),
            tokai(4, 90, repeat="返す", girl_url=""),
            tokai(5, 82, repeat="返す"),
        ]
        people = weekly.rank_people(datasets(tokai_rows=rows))
        chosen = weekly.selected_people(people, high_rated=True)
        self.assertEqual({p["profile_url"] for p in chosen}, {profile(1), profile(5)})

    def test_high_rated_only_applies_to_tokai_and_ns(self):
        oki = [{
            "report_url": "https://example.invalid/oki#1", "girl_url": profile(9),
            "girl_name": "人物9", "shop_name": "店舗", "evaluations": "★★★★★",
        }]
        people = weekly.rank_people(datasets(oki=oki))
        self.assertEqual(weekly.selected_people(people, high_rated=True), [])

    def test_load_ranking_reuses_unavailability_rules(self):
        rows = [
            tokai(1, profile_status="unavailable", profile_checked_at="2026-10-17"),
            tokai(2, profile_status="unknown"),
        ]
        with patch.object(weekly, "read_jsonl_records", side_effect=[[], [], rows]):
            people, removed = weekly.load_ranking()
        self.assertEqual([p["profile_url"] for p in people], [profile(2)])
        self.assertEqual(removed["東海風俗"], 1)

    def test_display_sources_filter_before_ranking_and_preserve_default(self):
        ns = [
            {"url": "https://ns.invalid/1", "cityheaven_url": profile(1),
             "details": {TOTAL_KEY: "90点"}, "name": "NS1"},
            {"url": "https://ns.invalid/2", "cityheaven_url": profile(2),
             "details": {TOTAL_KEY: "70点"}, "name": "NS2"},
        ]
        oki = [
            {"report_url": "https://oki.invalid/1", "girl_url": profile(1),
             "evaluations": "★★★★★", "girl_name": "Oki1"},
            {"report_url": "https://oki.invalid/3", "girl_url": profile(3),
             "evaluations": "★★★★☆", "girl_name": "Oki3"},
        ]
        first = tokai(1, 80)
        tokai_rows = [first, {**first, "url": first["url"].replace("https:", "http:")},
                      tokai(4, 100)]
        markers = {"tokai_people": set(), "ns_articles": set(), "ns_profiles": set(),
                   "okinilove_profiles": set()}
        def load(sources=None):
            with (patch.object(weekly, "read_jsonl_records", side_effect=[ns, oki, tokai_rows]),
                  patch.object(weekly, "unavailable_article_markers", return_value=markers)):
                return weekly.load_ranking(sources)

        default, _ = load()
        both, removed = load(["東海風俗", "NS専門"])
        only_tokai, _ = load(["東海風俗"])
        only_ns, _ = load(["NS専門"])
        expected = weekly.rank_people(datasets(ns=ns, tokai_rows=tokai_rows))
        self.assertEqual(both, expected)
        self.assertEqual(set(removed), {"東海風俗", "NS専門"})
        self.assertEqual({p["profile_url"] for p in both}, {profile(1), profile(2), profile(4)})
        self.assertEqual({p["profile_url"] for p in only_tokai}, {profile(1), profile(4)})
        self.assertEqual({p["profile_url"] for p in only_ns}, {profile(1), profile(2)})
        shared = next(p for p in both if p["profile_url"] == profile(1))
        self.assertEqual(set(shared["ratings"]), {"東海風俗", "NS専門"})
        self.assertEqual(shared["review_count"], 2)
        self.assertEqual({r["database"] for r in shared["reports"]}, {"東海風俗", "NS専門"})
        self.assertEqual(shared["score"], (shared["ratings"]["東海風俗"]["score"]
                                           + shared["ratings"]["NS専門"]["score"]) / 2)
        self.assertIn(profile(3), {p["profile_url"] for p in default})
        default_shared = next(p for p in default if p["profile_url"] == profile(1))
        self.assertEqual(set(default_shared["ratings"]), {"東海風俗", "NS専門", "オキニラブ"})
        self.assertNotEqual(default_shared["score"], shared["score"])
        page = expanded_saved_output(both, weekly.schedule_dates(), {}, removed,
                                     display_sources=["東海風俗", "NS専門"])
        self.assertIn("東海風俗", page)
        self.assertIn("NS専門", page)
        self.assertNotIn("オキニラブ", page)
        self.assertIn("3レポート横断", expanded_saved_output(default, weekly.schedule_dates(), {}, {}))

    def test_tokai_ns_supplement_is_a_left_join_without_changing_ranking(self):
        external = "https://www.yoasobi.co.jp/tokai/deli/shop/1/girl/123/"
        ambiguous = "https://www.yoasobi.co.jp/tokai/deli/shop/1/girl/456/"
        ns = [
            {"url": "https://ns.invalid/1", "cityheaven_url": profile(1),
             "details": {TOTAL_KEY: "90点"}, "name": "同名"},
            {"url": "https://ns.invalid/2", "cityheaven_url": profile(2),
             "details": {TOTAL_KEY: "70点"}, "name": "同名"},
        ]
        oki = [
            {"report_url": "https://oki.invalid/direct", "cityheaven_url": profile(1) + "diary/?x=1",
             "girl_name": "別名", "evaluations": "★★★★★", "report_text": "一致した本文"},
            {"report_url": "https://oki.invalid/alias", "girl_url": external,
             "cityheaven_url": profile(1), "evaluations": "★★★★☆"},
            {"report_url": "https://oki.invalid/no-score", "girl_url": external + "?track=1",
             "report_text": "評価なしの本文"},
            {"report_url": "https://oki.invalid/ambiguous1", "girl_url": ambiguous,
             "cityheaven_url": profile(1), "evaluations": "★★★★☆"},
            {"report_url": "https://oki.invalid/ambiguous2", "girl_url": ambiguous,
             "cityheaven_url": profile(3), "evaluations": "★★★★☆"},
            {"report_url": "https://oki.invalid/ambiguous3", "girl_url": ambiguous,
             "girl_name": "同名", "evaluations": "★★★★☆"},
            {"report_url": "https://oki.invalid/name-only", "girl_name": "同名", "evaluations": "★★★★★"},
        ]
        rows = datasets(ns=ns, oki=oki, tokai_rows=[tokai(4)])
        expected = weekly.rank_people(datasets(ns=ns, tokai_rows=[tokai(4)]))
        actual = copy.deepcopy(expected)
        weekly.attach_okinilove_reports(actual, rows)
        weekly.attach_okinilove_reports(actual, rows)
        self.assertEqual(len(actual), len(expected))
        for person, original in zip(actual, expected):
            self.assertEqual({k: v for k, v in person.items() if k != "reports"},
                             {k: v for k, v in original.items() if k != "reports"})
        first = next(person for person in actual if person["profile_url"] == profile(1))
        reports = [report for report in first["reports"] if report["database"] == "オキニラブ"]
        self.assertEqual({report["source"] for report in reports}, {
            "https://oki.invalid/direct", "https://oki.invalid/alias",
            "https://oki.invalid/no-score", "https://oki.invalid/ambiguous1",
        })
        self.assertEqual(len(reports), 4)
        self.assertFalse(any(report["database"] == "オキニラブ"
                             for person in actual if person is not first for report in person["reports"]))
        html = expanded_saved_output(actual, weekly.schedule_dates(), {}, {},
                                    display_sources=["東海風俗", "NS専門"],
                                    output=weekly.OUTPUT.with_name("weekly_schedule_tokai_ns.html"))
        self.assertIn("オキニラブ 4件", html)
        self.assertIn("評価なしの本文", html)
        self.assertIn("参考表示のみ", html)


class OkiniYoungTests(unittest.TestCase):
    def test_filters_by_age_and_mean(self):
        def person(key, ages, mean, reports=()):
            return {"key": key, "reported_ages": ages, "score": 0, "tier": "対象外",
                    "provisional": True, "ratings": {"オキニラブ": {"mean": mean}},
                    "reports": [{"score": s, "date": d} for s, d in reports]}
        fresh = [(5, "2026-10-01")]
        people = [
            person("a", [25], 5.0, fresh), person("b", [29, 31], 4.0, [(4, "2026-10-01")]),
            person("c", [30], 5.0, fresh), person("d", [], 5.0, fresh), person("e", [22], 3.9, fresh),
        ]
        chosen = weekly.okini_young_people(people)
        self.assertEqual([p["key"] for p in chosen], ["a", "b"])
        self.assertEqual([p["rank"] for p in chosen], [1, 2])
        self.assertTrue(all(p["tier"] == "対象" and not p["provisional"] for p in chosen))

    def test_ranking_penalizes_low_and_old_and_small_samples(self):
        def person(key, stars_dates):
            return {"key": key, "reported_ages": [25], "score": 0, "tier": "", "provisional": True,
                    "ratings": {"オキニラブ": {"mean": 5.0}},
                    "reports": [{"score": s, "date": d} for s, d in stars_dates]}
        steady = person("steady", [(5, "2026-09-01")] * 10)
        flawed = person("flawed", [(5, "2026-09-01")] * 9 + [(2, "2026-09-01")])
        single = person("single", [(5, "2026-09-01")])
        chosen = weekly.okini_young_people([single, flawed, steady])
        self.assertEqual([p["key"] for p in chosen], ["steady", "single", "flawed"])

    def test_blends_unambiguous_ns_and_tokai_scores(self):
        def report(source, database="オキニラブ", score=5):
            return {"identity": (database, source), "database": database, "source": source,
                    "score": score, "date": "2026-09-01"}
        def people():
            def person(key, reports):
                return {"key": key, "reported_ages": [25], "score": 0, "tier": "", "provisional": True,
                        "ratings": {"オキニラブ": {"mean": 5.0, "count": len(reports), "score": 0}},
                        "reports": reports}
            # Okinilove-only order: top (100), second (50), last (0).
            return [person("top", [report("a"), report("a2")]),
                    person("second", [report("c1", score=5), report("c2", score=4)]),
                    person("last", [report("b", score=3)])]
        ns_report = report("ns", "NS専門", 10)
        full = [
            {"key": "full-top", "ratings": {"NS専門": {"score": 0.0, "count": 1, "mean": 10}},
             "reports": [report("a"), report("a2"), ns_report]},
            {"key": "full-second", "ratings": {"東海風俗": {"score": 100.0, "count": 1, "mean": 90}},
             "reports": [report("c1"), report("c2")]},
        ]
        self.assertEqual([p["key"] for p in weekly.okini_young_people(people())], ["top", "second", "last"])
        chosen = weekly.okini_young_people(people(), full)
        self.assertEqual([p["key"] for p in chosen], ["second", "top", "last"])
        self.assertEqual([p["score"] for p in chosen], [75.0, 50.0, 0.0])
        self.assertEqual([p["rank"] for p in chosen], [1, 2, 3])
        top = chosen[1]
        self.assertIn(ns_report, top["reports"])
        self.assertEqual((top["source_count"], top["review_count"]), (2, 3))
        # Articles split across two people in the full ranking: no join.
        full[1]["reports"] = [report("c1")]
        full.append({"key": "full-c2", "ratings": {}, "reports": [report("c2")]})
        chosen = weekly.okini_young_people(people(), full)
        self.assertEqual([p["key"] for p in chosen], ["top", "second", "last"])
        self.assertEqual([p["score"] for p in chosen], [50.0, 50.0, 0.0])
        self.assertEqual([p["rank"] for p in chosen], [1, 1, 3])
        self.assertNotIn("東海風俗", chosen[1]["ratings"])

    def test_ranking_penalizes_bad_tags(self):
        def person(key, tags):
            return {"key": key, "reported_ages": [25], "score": 0, "tier": "", "provisional": True,
                    "ratings": {"オキニラブ": {"mean": 5.0}},
                    "reports": [{"score": 5, "date": "2026-09-01",
                                 "tags": [("スタイル", [(tag, "")])] if tag else []} for tag in tags]}
        clean = person("clean", [""] * 4)
        tagged = person("tagged", ["デブ", "デブ", "", ""])
        mild = person("mild", ["ムッチリ"] * 4)
        chosen = weekly.okini_young_people([tagged, clean, mild])
        self.assertEqual(chosen[-1]["key"], "tagged")
        self.assertEqual(weekly.okini_adjusted_value(clean), weekly.okini_adjusted_value(mild))
        for tag in ("老けてる", "ぽっちゃり", "おなかぽっこり", "サバサバ"):
            self.assertIn(tag, weekly.OKINI_BAD_TAGS)


class WeeklyCalendarTests(unittest.TestCase):
    def setUp(self):
        self.dates = weekly.schedule_dates(datetime(2026, 10, 19, 19, tzinfo=weekly.JST))
        self.assets_directory = TemporaryDirectory()
        self.addCleanup(self.assets_directory.cleanup)
        output_patch = patch.object(weekly, "OUTPUT", Path(self.assets_directory.name) / "weekly.html")
        output_patch.start()
        self.addCleanup(output_patch.stop)

    def test_profile_cup_uses_only_unambiguous_profile_sizes(self):
        examples = [
            ('<p class="sp_style"><span class="size">T161・83(C&nbsp;cup)・56・84</span></p>', "C"),
            ('<p class="gtd_style"><span class="size">T１６１･Ｂ８３（ｆカップ）･５６･８４</span></p>', "F"),
            ('<li class="pro_item"><p class="item_title">3サイズ</p>'
             '<p class="item_answer">T161･83(C)･56･84</p></li>', "C"),
            ('<p>レビュー B90(Gカップ)</p>', None),
            ('<p class="sp_style"><span class="size">T161・83・56・84</span></p>', None),
            ('<p class="sp_style"><span class="size">T161・83(C cup)・56・84</span></p>'
             '<p class="gtd_style"><span class="size">T161・83(D cup)・56・84</span></p>', None),
        ]
        for html, expected in examples:
            with self.subTest(html=html):
                self.assertEqual(weekly.parse_profile_cup(html), expected)

    def test_saved_cup_uses_latest_profile_read_not_failed_or_legacy_results(self):
        windows = {
            "earlier": {profile(1): {"cup": "C", "fetched_at": "2026-10-19T10:00:00+09:00"}},
            "later": {profile(1): {"error": "HTTP 403", "fetched_at": "2026-10-20T10:00:00+09:00"},
                      profile(2): {"fetched_at": "2026-10-20T10:00:00+09:00"}},
        }
        self.assertEqual(weekly.saved_profile_cups(windows), {profile(1): "C"})
        windows["latest"] = {profile(1): {"cup": None, "fetched_at": "2026-10-21T10:00:00+09:00"}}
        self.assertIsNone(weekly.saved_profile_cups(windows)[profile(1)])

    def test_collection_error_preserves_previous_cup_and_its_timestamp(self):
        schedules = {profile(1): {"cup": "C", "fetched_at": "2026-10-19T10:00:00+09:00"}}
        weekly.merge_collected_schedules(schedules, {
            profile(1): {"error": "HTTP 403", "fetched_at": "2026-10-20T10:00:00+09:00"},
        })
        self.assertEqual(schedules[profile(1)]["cup"], "C")
        self.assertEqual(schedules[profile(1)]["cup_fetched_at"], "2026-10-19T10:00:00+09:00")
        weekly.merge_collected_schedules(schedules, {
            profile(1): {"cup": None, "fetched_at": "2026-10-21T10:00:00+09:00"},
        })
        self.assertIsNone(schedules[profile(1)]["cup"])

    def test_today_jst_including_monday_and_year_rollover(self):
        self.assertEqual(self.dates, [f"2026-10-{day}" for day in range(19, 26)])
        sunday = weekly.schedule_dates(datetime(2026, 10, 18, tzinfo=weekly.JST))
        self.assertEqual(sunday, [f"2026-10-{day}" for day in range(18, 25)])
        # Sunday UTC already Monday in Japan.
        self.assertEqual(weekly.schedule_dates(datetime(2026, 10, 18, 15, tzinfo=timezone.utc)), self.dates)
        self.assertEqual(weekly.schedule_dates(datetime(2026, 12, 28, tzinfo=weekly.JST))[-1], "2027-01-03")
        with self.assertRaises(ValueError):
            weekly.schedule_dates(datetime(2026, 10, 18))

    def test_explicit_daily_states_and_weekdays_are_preserved(self):
        days = weekly.parse_month_calendar(calendar_html([
            ("10/19(月)", "10:00 - 18:00"), ("10/20(火)", "お休み"),
            ("10/21(水)", "未定"), ("10/22(木)", "未公開"),
            ("10/23(金)", "電話確認"), ("10/24(土)", ""),
            ("10/26(月)", "10:00 - 18:00"),
        ]), self.dates)
        self.assertEqual([day["state"] for day in days],
                         ["working", "off", "undecided", "unpublished", "unknown",
                          "unpublished", "unpublished"])
        self.assertEqual(days[0]["text"], "10:00 - 18:00")
        self.assertEqual(days[-1]["date"], "2026-10-25")
        self.assertEqual(weekly.schedule_state("-"), "unknown")
        self.assertEqual(weekly.schedule_state("未定 10:00 - 18:00"), "undecided")
        self.assertEqual(weekly.schedule_state("22:00 ～ 翌3:00"), "unknown")
        self.assertEqual(weekly.schedule_state("22:00 ～ LAST"), "working")

    def test_month_and_year_boundary_no_inferred_shifts(self):
        dates = weekly.schedule_dates(datetime(2026, 12, 28, tzinfo=weekly.JST))
        days = weekly.parse_month_calendar(calendar_html([
            ("12/28(月)", "10:00 - 18:00"), ("1/1(金)", "休み"),
            ("2026/1/2", "10:00 - 18:00"), ("2027年1月3日", "調整中"),
        ]), dates)
        self.assertEqual(days[0]["state"], "working")
        self.assertEqual(days[4]["state"], "off")
        self.assertEqual(days[5]["state"], "unpublished")
        self.assertEqual(days[6]["state"], "undecided")

    def test_missing_or_changed_calendar_is_an_error_not_days_off(self):
        for html in [
            "<html>ログイン</html>", '<div id="syukin_month"></div>',
            '<div id="syukin_month"><div class="girlitem_waku"></div></div>',
            calendar_html([("明日", "休み")]),
            calendar_html([("13/40", "休み")]),
            calendar_html([("10/19", "休み"), ("10/19", "10:00 - 18:00")]),
        ]:
            with self.subTest(html=html), self.assertRaises(ValueError):
                weekly.parse_month_calendar(html, self.dates)

    def test_cached_data_rendering_escaping_and_atomic_persistence(self):
        people = weekly.rank_people(datasets(tokai_rows=[
            tokai(1, name="<script>name</script>", shop_name="<店>")
        ]))
        schedules = {profile(1): {
            "fetched_at": "2026-10-18T19:00:00+09:00", "error": "<error>",
            "days": weekly.daily_states(self.dates, "error"),
        }}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            cache = weekly.load_cache(path)
            cache["windows"][self.dates[0]] = schedules
            weekly.save_cache(cache, path)
            loaded = weekly.load_cache(path)
            self.assertEqual(loaded["windows"][self.dates[0]], schedules)
            self.assertFalse(path.with_name(".cache.json.tmp").exists())
            path.write_text('{"version": 2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                weekly.load_cache(path)
        page = BeautifulSoup(expanded_saved_output(people, self.dates, schedules, {}), "html.parser")
        self.assertEqual(len(page.select(".m-cal li")), 7)
        self.assertFalse(page.select("td script"))
        self.assertIn("<script>name</script>", page.get_text())
        self.assertIn("2026-10-18T19:00:00+09:00", page.get_text())
        self.assertEqual(page.select_one('.shop-cell [role="alert"]').get_text(), "<error>")
        self.assertIn("暫定", page.get_text())

    def test_unfetched_and_unmatched_are_not_unpublished_or_errors(self):
        person = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))[0]
        self.assertEqual(weekly.person_schedule(person, self.dates, {})["days"][0]["state"],
                         "not_fetched")
        person["profile_url"] = ""
        self.assertEqual(weekly.person_schedule(person, self.dates, {})["days"][0]["state"],
                         "no_profile")
        with self.assertRaises(ValueError):
            weekly.person_schedule(person, self.dates, {"": {"days": []}})

    def test_legacy_cache_migration_preserves_exact_dates_not_shifted(self):
        result = {
            "fetched_at": "2026-10-18T19:00:00+09:00", "error": "",
            "days": weekly.daily_states(self.dates, "working", "10:00 - 18:00"),
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            legacy = {"version": 1, "weeks": {self.dates[0]: {profile(1): result}}}
            path.write_text(json.dumps(legacy), encoding="utf-8")
            migrated = weekly.load_cache(path)
            self.assertEqual(migrated, {"version": 2, "windows": legacy["weeks"]})
            # Offline loading must not rewrite the legacy file.
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), legacy)
            sunday = weekly.schedule_dates(datetime(2026, 10, 18, tzinfo=weekly.JST))
            self.assertEqual(migrated["windows"].get(sunday[0], {}), {})
            weekly.save_cache(migrated, path)
            self.assertEqual(weekly.load_cache(path), migrated)
        person = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))[0]
        self.assertEqual(weekly.person_schedule(person, self.dates, {profile(1): result}), result)

    def test_cli_offline_has_no_collection_and_ignores_other_windows(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})),
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {
                "1999-01-01": {"unexpected": "must not be displayed"}
            }}),
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock) as collect,
            patch.object(weekly, "write_html") as write,
            patch.object(weekly, "save_cache") as save,
            patch.object(weekly, "fetch_profile_images") as image_fetch,
        ):
            self.assertEqual(weekly.main(["--offline"]), 0)
            collect.assert_not_called()
            save.assert_not_called()
            image_fetch.assert_not_called()
            self.assertNotIn("must not be displayed", write.call_args.args[1])
            self.assertIn("未取得", write.call_args.args[1])
        with self.assertRaises(SystemExit):
            weekly.main(["--offline", "--collect-images"])

    def test_carry_forward_reuses_overlapping_days_from_latest_earlier_window(self):
        windows = {"2026-11-12": {"p": {"fetched_at": "x", "error": "", "days": [
            {"date": f"2026-11-{12 + i}", "state": "work", "text": str(i)} for i in range(7)]}}}
        dates = [f"2026-11-{13 + i}" for i in range(7)]
        carried = weekly.carry_forward_schedules(windows, dates)
        self.assertEqual([d["date"] for d in carried["p"]["days"]], dates)
        self.assertEqual(carried["p"]["days"][0]["text"], "1")
        self.assertEqual(carried["p"]["days"][-1]["state"], "not_fetched")
        self.assertEqual(weekly.carry_forward_schedules(windows, ["2026-11-12"] + dates[:6]), {})

    def test_cli_display_sources_are_validated_and_passed_to_ranking(self):
        with (
            patch.object(weekly, "load_ranking", return_value=([], {})) as ranking,
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
            patch.object(weekly, "write_html") as write,
            patch.object(weekly, "fetch_profile_images") as image_fetch,
        ):
            self.assertEqual(weekly.main(["--offline", "--display-sources", "東海風俗", "NS専門"]), 0)
            ranking.assert_called_once_with(["東海風俗", "NS専門"])
            self.assertNotIn("オキニラブ", write.call_args.args[1])
            image_fetch.assert_not_called()
        with self.assertRaises(SystemExit):
            weekly.main(["--offline", "--display-sources", "不明"])
        with self.assertRaises(SystemExit):
            weekly.main(["--collect", "--display-sources", "NS専門",
                         "--collect-sources", "東海風俗"])

    def test_tokai_ns_output_enables_supplement(self):
        with (
            patch.object(weekly, "load_ranking", return_value=([], {})) as ranking,
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
            patch.object(weekly, "write_weekly_assets"),
            patch.object(weekly, "prune_weekly_assets"),
            patch.object(weekly, "write_html"),
        ):
            self.assertEqual(weekly.main([
                "--offline", "--display-sources", "NS専門", "東海風俗",
                "--output", "weekly_schedule_tokai_ns.html",
            ]), 0)
            ranking.assert_called_once_with(["NS専門", "東海風俗"], include_okinilove_reports=True)

    def test_cli_high_rated_collect_uses_filtered_population_not_collect_limit(self):
        people = weekly.rank_people(datasets(tokai_rows=[
            tokai(1, 90, repeat="返す"), tokai(2, 80, repeat="返す"),
        ]))
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})) as ranking,
            patch.object(weekly, "extra_collect_urls", return_value=set()),
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock, return_value={}) as collect,
            patch.object(weekly, "save_cache"),
            patch.object(weekly, "write_html"),
            patch.object(weekly, "fetch_profile_images", return_value={
                person["profile_url"]: {"status": "ok", "image_url": "https://example.invalid/photo.jpg"}
                for person in people
            }),
        ):
            self.assertEqual(weekly.main([
                "--collect", "--collect-high-rated", "--collect-limit", "1",
                "--display-sources", "東海風俗", "NS専門",
            ]), 0)
            ranking.assert_any_call(["東海風俗", "NS専門"])
            self.assertEqual(len(collect.call_args.args[0]), 2)

    def test_cli_notify_only_collects_just_targets_without_rendering(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(1, 90, repeat="返す")]))
        url = "https://www.cityheaven.net/x/y/shop/girlid-999/"
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})),
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
            patch.object(weekly.weekend_alerts, "load_targets", return_value=[url]),
            patch.object(weekly.weekend_alerts, "record_alerts") as record,
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock, return_value={}) as collect,
            patch.object(weekly, "save_cache"),
            patch.object(weekly, "write_html") as write,
        ):
            self.assertEqual(weekly.main(["--notify-only"]), 0)
            self.assertEqual([p["profile_url"] for p in collect.call_args.args[0]], [url])
            record.assert_called_once()
            write.assert_not_called()

    def test_cli_collect_persists_errors_and_a_follows_s(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(i, i) for i in range(20)]))
        dates = weekly.schedule_dates()
        failed_url = people[0]["profile_url"]
        results = {failed_url: {
            "profile_url": failed_url, "fetched_at": "2026-10-18T19:00:00+09:00",
            "days": weekly.daily_states(dates, "error"), "error": "HTTP 403",
        }}
        unselected = {"retained": "unselected profile"}
        cache = {"version": 2, "windows": {
            "1999-01-01": {"past": "retained"},
            dates[0]: {"unselected": unselected},
        }}
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})),
            patch.object(weekly, "extra_collect_urls", return_value=set()),
            patch.object(weekly, "load_cache", return_value=cache),
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock,
                         return_value=results) as collect,
            patch.object(weekly, "write_html") as write,
            patch.object(weekly, "save_cache") as save,
            patch.object(weekly, "fetch_profile_images", return_value={}),
        ):
            self.assertEqual(weekly.main(["--collect", "--include-a"]), 1)
            self.assertEqual([p["tier"] for p in collect.call_args.args[0]],
                             ["S", "S", "A", "A", "A"])
            self.assertEqual(save.call_args.args[0]["windows"][dates[0]],
                             {**results, "unselected": unselected})
            self.assertEqual(save.call_args.args[0]["windows"]["1999-01-01"], {"past": "retained"})
            self.assertIn("weeklyIndex", write.call_args.args[1])
            saved_lists = list((weekly.OUTPUT.parent / weekly.ASSET_DIRECTORY).glob("list-*.json"))
            self.assertTrue(any("HTTP 403" in path.read_text(encoding="utf-8") for path in saved_lists))

    def test_redirect_to_login_is_explicit_error(self):
        page = Mock(
            url="https://www.cityheaven.net/login/",
            goto=AsyncMock(return_value=Mock(status=200)),
            close=AsyncMock(),
            content=AsyncMock(),
        )
        context = Mock(new_page=AsyncMock(return_value=page))
        result = asyncio.run(weekly.fetch_person(context, {"profile_url": profile(1)}, self.dates))
        self.assertIn("転送", result["error"])
        self.assertTrue(all(day["state"] == "error" for day in result["days"]))
        page.content.assert_not_called()
        page.close.assert_awaited_once()

    def test_area_relocations_fetch_and_persist_under_original_keys(self):
        for shop, girl, old_area, new_area in [
            ("alamode", "31291565", "A230113", "A230101"),
            ("imperial-h", "12065159", "A230113", "A230101"),
            ("aitokkyu2006", "10798162", "A230103", "A230104"),
        ]:
            original = f"https://www.cityheaven.net/aichi/A2301/{old_area}/{shop}/girlid-{girl}/"
            resolved = original.replace(old_area, new_area)
            html = calendar_html([("10/19(月)", "10:00 - 18:00")])
            html += '<p class="sp_style"><span class="size">T161・83(C cup)・56・84</span></p>'
            html += '<img data-echo="/img/girls/t/shop/grpb1.jpg">'
            page = Mock(
                url=resolved + "?of=y", goto=AsyncMock(return_value=Mock(status=200)),
                content=AsyncMock(return_value=html), wait_for_selector=AsyncMock(),
                close=AsyncMock(),
            )
            context = Mock(new_page=AsyncMock(return_value=page))
            with self.subTest(shop=shop):
                result = asyncio.run(weekly.fetch_person(
                    context, {"profile_url": original, "names": ["人物"]}, self.dates,
                ))
                self.assertEqual(result["error"], "")
                self.assertEqual(result["profile_url"], original)
                self.assertEqual(result["resolved_profile_url"], resolved)
                self.assertEqual(result["days"][0]["state"], "working")
                self.assertEqual(result["cup"], "C")
                self.assertEqual(result["image"]["image_url"],
                                 "https://www.cityheaven.net/img/girls/t/shop/grpb1.jpg")
                page.wait_for_selector.assert_awaited_once()
                page.close.assert_awaited_once()
                cache = {"version": 2, "windows": {self.dates[0]: {original: result}}}
                path = Path(self.assets_directory.name) / "schedule.json"
                weekly.save_cache(cache, path)
                self.assertEqual(weekly.load_cache(path), cache)
                response = Mock(
                    status_code=200, url=resolved, headers={"content-type": "text/html"},
                    content=html.encode("utf-8"),
                )
                image_path = Path(self.assets_directory.name) / f"{shop}.json"
                with patch.object(profile_images.requests, "get", return_value=response):
                    images = profile_images.fetch_profile_images({original: "人物"}, image_path)
                self.assertEqual(set(images), {original})
                self.assertEqual(images[original]["status"], "ok")
                self.assertEqual(images[original]["resolved_profile_url"], resolved)
                self.assertEqual(profile_images.load_cache(image_path), images)

    def test_invalid_redirects_and_http_errors_never_parse_profiles(self):
        for destination, status in [
            (profile(2), 200),
            (profile(1).replace("/shop/", "/other-shop/"), 200),
            (profile(1) + "diary/", 200),
            ("http://img.cityheaven.net/cs/nenrei/", 200),
            ("https://www.cityheaven.net/login/girlid-1/", 200),
            (profile(1), 404), (profile(1), 410),
        ]:
            page = Mock(
                url=destination, goto=AsyncMock(return_value=Mock(status=status)),
                close=AsyncMock(), content=AsyncMock(),
            )
            context = Mock(new_page=AsyncMock(return_value=page))
            with self.subTest(destination=destination, status=status):
                result = asyncio.run(weekly.fetch_person(
                    context, {"profile_url": profile(1)}, self.dates,
                ))
                self.assertTrue(result["error"])
                self.assertEqual(result["resolved_profile_url"], "")
                self.assertTrue(all(day["state"] == "error" for day in result["days"]))
                page.content.assert_not_called()
                page.close.assert_awaited_once()
                response = Mock(status_code=status, url=destination)
                with patch.object(profile_images.requests, "get", return_value=response):
                    image = profile_images._fetch(profile(1), "人物")
                self.assertEqual(image["status"], "not_found" if status in {404, 410} else "error")
                self.assertEqual(image["image_url"], "")

    def test_resolved_links_keep_original_lookup_and_legacy_compatibility(self):
        original = profile(1)
        resolved = original.replace("/gifu/A2101/", "/aichi/A2301/A230101/")
        people = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))
        result = {
            "fetched_at": "", "error": "",
            "days": weekly.daily_states(self.dates, "working", "10:00 - 18:00"),
        }
        for schedules, images, expected in [
            ({original: {**result, "resolved_profile_url": resolved}}, {}, resolved),
            ({original: result}, {original: {"resolved_profile_url": resolved}}, resolved),
            ({original: result}, {}, original),
            ({original: {**result, "resolved_profile_url": profile(2)}}, {}, original),
            ({original: result}, {original: {"resolved_profile_url": resolved + "login/"}}, original),
        ]:
            with self.subTest(expected=expected, schedules=schedules, images=images):
                page = BeautifulSoup(
                    weekly.render_html(people, self.dates, schedules, {}, images=images), "html.parser",
                )
                self.assertEqual(page.select_one(".person-row a")["href"], expected)
                index = json.loads(page.select_one("#weeklyIndex").string)
                self.assertIn(original.casefold(), index["people"][0]["search"])
                self.assertIn(expected.casefold(), index["people"][0]["search"])
                self.assertEqual(people[0]["profile_url"], original)

    def test_report_navigation_template_preserves_calendar_holiday_content(self):
        from cityheaven.cityheaven_month_schedule import render_index_html

        html = render_index_html({"10/24(土)": []})
        self.assertIn('href="weekly_schedule_okinilove.html"', html)
        self.assertIn("トヨタカレンダー休日の出勤", html)
        self.assertIn("10/24(土)", html)

    def test_saved_images_reuse_and_old_snapshot_compatibility(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "data" / "ns_senmon_profile_image_cache.json").write_text(json.dumps({
                profile(1): {"status": "ok", "image_url": "https://img.invalid/saved.jpg"}
            }), encoding="utf-8")
            with patch.object(weekly, "ROOT", root):
                images = weekly.saved_images({profile(1): {"days": []}})
            self.assertEqual(images[profile(1)]["image_url"], "https://img.invalid/saved.jpg")
        person = weekly.rank_people(datasets(tokai_rows=[tokai(1)]))[0]
        html = weekly.image_html(person, images)
        self.assertIn('width="160" height="180"', html)
        self.assertIn("saved.jpg", html)
        self.assertIn("画像未取得", weekly.image_html(person, {}))
        self.assertIn("画像URL未検出", weekly.image_html(person, {profile(1): {"status": "no_image"}}))
        self.assertIn("画像取得失敗", weekly.image_html(person, {profile(1): {"status": "error"}}))

    def test_cityheaven_lazy_echo_image_is_extracted_without_javascript(self):
        html = """
            <meta property="og:image" content="https://img.cityheaven.net/img/icon/favicon.png">
            <img id="nowGirlImage" src="">
            <img data-echo="//img2.cityheaven.net/img/girls/t/shop/la_grpb0035197447_0000000000pc.jpg?imgopt=y"
                 alt="店舗の智永 なみ" itemprop="image">
            <img data-echo="//img2.cityheaven.net/img/girls/t/shop/la_grpb0035197447_0000000001pc.jpg"
                 alt="店舗の智永 なみ">
        """
        self.assertEqual(
            weekly.extract_profile_image_url(html, profile(35197447), "智永なみ"),
            "https://img2.cityheaven.net/img/girls/t/shop/la_grpb0035197447_0000000000pc.jpg?imgopt=y",
        )
        self.assertIsNone(weekly.extract_profile_image_url(
            '<img data-echo="/img/noimage.jpg"><img data-echo="/img/banner.jpg">',
            profile(1), "人物1",
        ))

    def test_shared_http_image_fetch_and_targeted_failure_cache_reprocessing(self):
        response = Mock(
            status_code=200, url=profile(1), headers={"content-type": "text/html"},
            content=b'<img data-echo="//img2.cityheaven.net/img/girls/t/shop/grpb1.jpg">',
        )
        now = datetime.now(timezone.utc).isoformat()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "images.json"
            path.write_text(json.dumps({
                profile(1): {"status": "no_image", "checked_at": now, "shop_checked": True},
                profile(2): {"status": "not_found", "checked_at": now},
            }), encoding="utf-8")
            original_needs_fetch = profile_images._needs_fetch
            with (
                patch.object(profile_images.requests, "get", return_value=response) as get,
                patch.object(profile_images, "_needs_fetch",
                             side_effect=lambda entry, time: entry.get("status") == "no_image"
                             or original_needs_fetch(entry, time)),
            ):
                results = profile_images.fetch_profile_images({profile(1): "人物1", profile(2): "人物2"}, path)
            get.assert_called_once()
            self.assertEqual(results[profile(1)]["status"], "ok")
            self.assertEqual(profile_images.load_cache(path)[profile(1)]["image_url"],
                             "https://img2.cityheaven.net/img/girls/t/shop/grpb1.jpg")
            self.assertEqual(results[profile(2)]["status"], "not_found")
            self.assertFalse(original_needs_fetch(results[profile(2)], datetime.now(timezone.utc)))
        response.url = "http://img.cityheaven.net/cs/nenrei/"
        with patch.object(profile_images.requests, "get", return_value=response):
            result = profile_images._fetch(profile(1), "人物1")
        self.assertEqual(result["status"], "error")
        self.assertIn("転送", result["error"])
        self.assertEqual(result["image_url"], "")

    def test_images_only_command_is_bounded_and_never_writes_schedules(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(i, 100-i) for i in range(30)]))
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})),
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
            patch.object(weekly, "saved_images", return_value={}),
            patch.object(weekly, "fetch_profile_images", return_value={}) as fetch,
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock) as collect,
            patch.object(weekly, "save_cache") as save,
            patch.object(weekly, "write_html"),
        ):
            self.assertEqual(weekly.main(["--collect-images", "--image-limit", "2"]), 1)
            self.assertEqual(len(fetch.call_args.args[0]), 2)
            self.assertEqual(fetch.call_args.kwargs["path"], weekly.IMAGE_CACHE)
            collect.assert_not_called()
            save.assert_not_called()

    def test_normal_generation_fills_all_eligible_missing_images_without_schedule_collection(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(i, i) for i in range(40)]))
        dates = weekly.schedule_dates()
        saved_a = next(person for person in people if person["tier"] == "A")
        schedules = {saved_a["profile_url"]: {
            "days": weekly.daily_states(dates, "off"), "error": "", "fetched_at": "saved",
        }}
        existing = {people[0]["profile_url"]: {"status": "ok", "image_url": "https://img.invalid/a.jpg"}}
        expected = {
            person["profile_url"] for person in people
            if person["tier"] == "S" or person["profile_url"] in schedules
        } - existing.keys()
        results = {url: {"status": "ok", "image_url": "https://img.invalid/new.jpg"} for url in expected}
        with (
            patch.object(weekly, "load_ranking", return_value=(people, {})),
            patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {dates[0]: schedules}}),
            patch.object(weekly, "saved_images", return_value=existing),
            patch.object(weekly, "fetch_profile_images", return_value=results) as fetch,
            patch.object(weekly, "collect_schedules", new_callable=AsyncMock) as collect,
            patch.object(weekly, "save_cache") as save,
            patch.object(weekly, "write_html"),
        ):
            self.assertEqual(weekly.main([]), 0)
            self.assertEqual(set(fetch.call_args.args[0]), expected)
            collect.assert_not_called()
            save.assert_not_called()

    def test_image_failure_cache_throttles_repeat_generation(self):
        people = weekly.rank_people(datasets(tokai_rows=[tokai(i) for i in range(3)]))
        entries = {
            person["profile_url"]: {
                "status": status, "image_url": "",
                "checked_at": datetime.now(timezone.utc).isoformat(), "shop_checked": True,
            }
            for person, status in zip(people, ["no_image", "error", "not_found"])
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "images.json"
            path.write_text(json.dumps(entries), encoding="utf-8")
            original = path.read_bytes()
            with (
                patch.object(weekly, "load_ranking", return_value=(people, {})),
                patch.object(weekly, "load_cache", return_value={"version": 2, "windows": {}}),
                patch.object(weekly, "saved_images", return_value=copy.deepcopy(entries)),
                patch.object(weekly, "IMAGE_CACHE", path),
                patch("ns_senmon.profile_images._fetch") as fetch,
                patch.object(weekly, "save_cache") as save,
                patch.object(weekly, "write_html"),
            ):
                self.assertEqual(weekly.main([]), 1)
                fetch.assert_not_called()
                save.assert_not_called()
                self.assertEqual(path.read_bytes(), original)


class BrowserFixtureTests(unittest.TestCase):
    def test_calendar_filters_layout_and_zero_states_preserve_ranking(self):
        async def run():
            now = datetime(2026, 10, 21, 0, 30, tzinfo=weekly.JST)
            dates = weekly.schedule_dates(now)
            people = weekly.rank_people(datasets(tokai_rows=[
                tokai(i, 100 - i, predict_age=29 if i == 1 else 31 if i == 2 else None)
                for i in range(1, 8)
            ]))
            original = copy.deepcopy(people)
            schedules = {}
            for i, person in enumerate(people):
                days = weekly.daily_states(dates, "unpublished")
                if i < 3:
                    day_index = [0, 3, 1][i]  # today (Wed), Saturday, Thursday
                    days[day_index] = {"date": dates[day_index], "state": "working",
                                       "text": "10:00 - 18:00"}
                elif i == 3:
                    days = weekly.daily_states(dates, "off")
                elif i == 4:
                    days = weekly.daily_states(dates, "undecided", "未定 10:00 - 18:00")
                elif i == 5:
                    days = weekly.daily_states(dates, "error")
                else:
                    continue  # not_fetched
                schedules[person["profile_url"]] = {
                    "fetched_at": now.isoformat(), "days": days,
                    "error": "HTTP 403" if i == 5 else "",
                }
            assets = {}
            html = weekly.render_html(people, dates, schedules, {}, now, assets=assets)
            self.assertEqual(people, original)
            soup = BeautifulSoup(html, "html.parser")
            self.assertIn("2026-10-21（水）", soup.get_text())
            self.assertIn("2026-10-27（火）", soup.get_text())
            self.assertEqual(len(soup.select(".person-row:not([hidden])")), 3)
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch()
                try:
                    for width in [390, 820, 1440]:
                        context = await browser.new_context(
                            viewport={"width": width, "height": 900},
                            timezone_id="Pacific/Honolulu",
                        )
                        page = await context.new_page()
                        await page.clock.install(time=now)
                        async def route_handler(route):
                            filename = route.request.url.rsplit("/", 1)[-1]
                            if filename in assets:
                                await route.fulfill(content_type="application/json", body=assets[filename])
                            elif filename in {"weekly_schedule.js", "weekly_schedule.css", "common.js", "common.css", "shop_prices.js", "shop_prices.css"}:
                                await route.fulfill(path=ROOT / "docs" / filename)
                            else:
                                await route.fulfill(content_type="text/html; charset=utf-8", body=html)
                        await context.route("**/*", route_handler)
                        await page.goto("https://report.invalid/weekly_schedule_okinilove.html")
                        await page.evaluate("document.querySelector('.mobile-filters')?.setAttribute('open', '')")
                        rows = page.locator(".person-row")
                        before = await rows.locator(".rank-info").all_text_contents()
                        self.assertEqual(await page.locator(".person-row:visible").count(), 3)
                        await page.select_option("#ageFilter", "under30")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 1)
                        await page.select_option("#scheduleFilter", "weekend")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        self.assertTrue(await page.locator("#noResults").is_visible())
                        await page.select_option("#ageFilter", "over30")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 1)
                        await page.select_option("#ageFilter", "unknown")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        await page.select_option("#ageFilter", "")
                        await page.select_option("#daySelect", dates[1])
                        self.assertEqual(await page.input_value("#scheduleFilter"), "date")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 1)
                        await page.select_option("#ageFilter", "under30")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        await page.select_option("#ageFilter", "")
                        await page.select_option("#daySelect", dates[2])
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        await page.select_option("#scheduleFilter", "today")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 1)
                        self.assertFalse(await page.locator("#staleNotice").is_visible())
                        await page.select_option("#scheduleFilter", "weekend")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 1)
                        visible_days = await page.locator(".person-row:visible .m-cal li:not([hidden])").count()
                        self.assertEqual(visible_days, 2)
                        if width < 1100:
                            self.assertEqual(await page.locator(".person-row:visible td[data-day]:visible").count(), 0)
                            self.assertTrue(await page.locator(".person-row:visible .m-cal").is_visible())
                            self.assertTrue(await page.evaluate(
                                "document.documentElement.scrollWidth <= window.innerWidth"
                            ))
                        else:
                            self.assertEqual(await page.locator(".person-row:visible td[data-day]:visible").count(), 2)
                        await page.select_option("#scheduleFilter", "all")
                        await page.wait_for_function("document.querySelectorAll('.person-row').length === 7")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 7)
                        self.assertEqual((await rows.locator(".rank-info").all_text_contents())[:3], before)
                        # A saved snapshot viewed after its date range must not call day 0 'today'.
                        await page.clock.set_fixed_time(datetime(2026, 11, 1, tzinfo=weekly.JST))
                        await page.select_option("#scheduleFilter", "today")
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        self.assertTrue(await page.locator("#noResults").is_visible())
                        self.assertTrue(await page.locator("#staleNotice").is_visible())
                        self.assertIn("全表示", await page.locator("#noResults").inner_text())
                        # With only unknown/off/error data, the default must show an explicit empty state.
                        await page.select_option("#daySelect", dates[6])
                        self.assertEqual(await page.locator(".person-row:visible").count(), 0)
                        self.assertTrue(await page.locator("#noResults").is_visible())
                        await context.close()
                finally:
                    await browser.close()
        asyncio.run(run())

    def test_real_browser_dom_collection_and_failure_states_without_network(self):
        async def run():
            dates = weekly.schedule_dates(datetime(2026, 10, 19, tzinfo=weekly.JST))
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch()
                try:
                    context = await browser.new_context()
                    context.set_default_timeout(200)
                    async def route_handler(route):
                        if "girlid-2/" in route.request.url:
                            await route.fulfill(status=403, body="Forbidden")
                        elif "girlid-3/" in route.request.url:
                            await route.fulfill(body="<html>Missing calendar</html>")
                        else:
                            await route.fulfill(
                                content_type="text/html; charset=utf-8",
                                body='<meta property="og:image" content="https://img.invalid/photo.jpg">' + calendar_html([("10/19(月)", "10:00 - 18:00"),
                                                    ("10/20(火)", "休み")]),
                            )
                    await context.route("**/*", route_handler)
                    for number in [1, 2, 3]:
                        result = await weekly.fetch_person(
                            context, {"profile_url": profile(number)}, dates
                        )
                        self.assertEqual(len(result["days"]), 7)
                        if number == 1:
                            self.assertEqual(result["days"][0]["state"], "working")
                            self.assertEqual(result["days"][1]["state"], "off")
                            self.assertEqual(result["days"][6]["state"], "unpublished")
                            self.assertEqual(result["error"], "")
                            self.assertEqual(result["profile_url"], profile(1))
                            self.assertEqual(result["resolved_profile_url"], profile(1))
                            self.assertEqual(result["image"], {
                                "status": "ok", "image_url": "https://img.invalid/photo.jpg",
                                "resolved_profile_url": profile(1),
                            })
                        else:
                            self.assertTrue(result["error"])
                            self.assertTrue(all(day["state"] == "error" for day in result["days"]))
                        self.assertTrue(result["fetched_at"].endswith("+09:00"))
                        self.assertEqual(context.pages, [])
                    await context.close()
                finally:
                    await browser.close()
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
