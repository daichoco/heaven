import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cityheaven.cityheaven_month_schedule import (
    is_toyota_holiday,
    load_toyota_calendar,
    ordered_schedule_dates,
    render_index_html,
)


class ScheduleDateTests(unittest.TestCase):
    def test_year_boundary_order_and_toyota_holidays(self):
        dates = {
            "12/26(土)", "12/27(日)", "1/2(土)", "1/3(日)",
            "1/4(月)", "1/5(火)", "1/6(水)", "1/11(月)", "1/12(火)", "invalid",
        }
        ordered, holidays = ordered_schedule_dates(dates, datetime(2026, 12, 13))
        self.assertEqual(ordered, [
            "12/26(土)", "12/27(日)", "1/2(土)", "1/3(日)", "1/4(月)",
            "1/5(火)", "1/6(水)", "1/11(月)", "1/12(火)",
        ])
        self.assertEqual(holidays, [
            "12/26(土)", "12/27(日)", "1/2(土)", "1/3(日)",
            "1/4(月)", "1/5(火)", "1/11(月)",
        ])
        html = render_index_html({date: [] for date in holidays})
        self.assertLess(html.index("12/27(日)"), html.index("1/2(土)"))
        self.assertIn("1/4(月)", html)
        self.assertNotIn("1/6(水)", html)
        self.assertEqual(html.count("<h1>"), 1)
        self.assertIn('<h2 class="calendar-title">トヨタカレンダー休日の出勤</h2>', html)

    def test_added_holidays_and_working_days(self):
        ordered, holidays = ordered_schedule_dates(
            {"4/29(木)", "5/1(土)", "5/3(月)", "5/6(木)"},
            datetime(2027, 4, 1),
            {
                "2027": {
                    "additional_weekday_holidays": ["2027-05-03"],
                    "working_days": ["2027-05-01"],
                }
            },
        )
        self.assertEqual(ordered, ["4/29(木)", "5/1(土)", "5/3(月)", "5/6(木)"])
        self.assertEqual(holidays, ["5/3(月)"])

    def test_fiscal_year_holidays_and_leap_day(self):
        ordered, holidays = ordered_schedule_dates(
            {"2/27(日)", "2/29(火)", "3/1(水)"}, datetime(2028, 2, 1)
        )
        self.assertEqual(ordered, ["2/27(日)", "2/29(火)", "3/1(水)"])
        self.assertEqual(holidays, ["2/27(日)"])

    def test_missing_fiscal_year_calendar_fails_explicitly(self):
        with self.assertRaisesRegex(ValueError, "FY2028"):
            ordered_schedule_dates({"4/1(土)"}, datetime(2028, 4, 1))

    def test_calendar_entries_match_published_annual_holiday_totals(self):
        fiscal_years = load_toyota_calendar()
        for fiscal_year, expected_holidays in (("2026", 121), ("2027", 122)):
            current = datetime(int(fiscal_year), 4, 1)
            end = datetime(int(fiscal_year) + 1, 3, 31)
            holidays = 0
            while current <= end:
                holidays += is_toyota_holiday(current, fiscal_years)
                current += timedelta(days=1)
            self.assertEqual(holidays, expected_holidays, fiscal_year)


if __name__ == "__main__":
    unittest.main()
