import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cityheaven.cityheaven_month_schedule import ordered_schedule_dates, render_index_html


class ScheduleDateTests(unittest.TestCase):
    def test_year_boundary_order_and_weekends(self):
        dates = {"1/4(月)", "12/27(日)", "1/2(土)", "12/26(土)", "1/3(日)", "invalid"}
        ordered, weekends = ordered_schedule_dates(dates, datetime(2026, 12, 13))
        self.assertEqual(ordered, [
            "12/26(土)", "12/27(日)", "1/2(土)", "1/3(日)", "1/4(月)",
        ])
        self.assertEqual(weekends, ["12/26(土)", "12/27(日)", "1/2(土)", "1/3(日)"])
        html = render_index_html({date: [] for date in weekends})
        self.assertLess(html.index("12/27(日)"), html.index("1/2(土)"))
        self.assertNotIn("1/4(月)", html)
        self.assertEqual(html.count("<h1>"), 1)
        self.assertIn('<h2 class="calendar-title">土日出勤カレンダー</h2>', html)

    def test_same_year_order_and_leap_day(self):
        ordered, weekends = ordered_schedule_dates(
            {"3/1(水)", "2/29(火)", "2/28(月)"}, datetime(2028, 2, 1)
        )
        self.assertEqual(ordered, ["2/28(月)", "2/29(火)", "3/1(水)"])
        self.assertEqual(weekends, [])


if __name__ == "__main__":
    unittest.main()
