"""
Tests for fitting the plan around classes: skipping weekdays and capping
tasks per day across all programs. Plain code, exact dates.

Run them from the FreshHelper folder with:
    python -m unittest
"""

import datetime
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import main
import scheduler
import storage
from tests.test_scheduler import PROGRAM

D = datetime.date


class WeekdayTest(unittest.TestCase):

    def test_parse_weekdays(self):
        self.assertEqual(scheduler.parse_weekdays("tue,thu"), {1, 3})
        self.assertEqual(scheduler.parse_weekdays("Tuesday, Thursday"), {1, 3})

    def test_bad_weekday_is_an_error(self):
        for bad in ("tu", "funday", ""):
            with self.assertRaises(ValueError):
                scheduler.parse_weekdays(bad)

    def test_weekday_dates(self):
        # December 1, 2026 is a Tuesday.
        days = scheduler.weekday_dates({1, 3}, D(2026, 12, 1), D(2026, 12, 10))
        self.assertEqual(days, {D(2026, 12, 1), D(2026, 12, 3),
                                D(2026, 12, 8), D(2026, 12, 10)})


class RoomOnTest(unittest.TestCase):
    MON, SAT = D(2026, 12, 7), D(2026, 12, 12)

    def test_defaults(self):
        self.assertEqual(scheduler.room_on(self.MON, {}), 1)
        self.assertEqual(scheduler.room_on(self.SAT, {}), 1)

    def test_weekends_can_be_heavier(self):
        self.assertEqual(scheduler.room_on(self.MON, {}, 1, 3), 1)
        self.assertEqual(scheduler.room_on(self.SAT, {}, 1, 3), 3)

    def test_cap_counts_other_programs(self):
        self.assertEqual(scheduler.room_on(self.MON, {self.MON: 1}, 1, None,
                                           1), 0)
        self.assertEqual(scheduler.room_on(self.SAT, {self.SAT: 2}, 1, 3,
                                           1), 1)

    def test_no_cap_means_load_is_ignored(self):
        self.assertEqual(scheduler.room_on(self.MON, {self.MON: 9}), 1)


class PlanAroundClassesTest(unittest.TestCase):

    def run_plan(self, apps, **options):
        args = SimpleNamespace(busy=None, buffer=3, per_day=1, redo=False,
                               only=None, simple=True, profile=None,
                               skip_weekdays=None, max_per_day=None,
                               weekend_per_day=None)
        for key, value in options.items():
            setattr(args, key, value)
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(storage, "DATA_DIR", Path(folder)), \
                    mock.patch("builtins.print"):
                for app in apps:
                    storage.save_application(dict(app))
                main.cmd_plan(args)
                return storage.load_all()

    def future(self, days):
        return (D.today() + datetime.timedelta(days=days)).isoformat()

    def test_skipped_weekdays_get_no_tasks(self):
        app = dict(PROGRAM, deadline=self.future(60))
        saved = self.run_plan([app], skip_weekdays="tue,thu")[0]
        self.assertTrue(saved["tasks"])
        for task in saved["tasks"]:
            self.assertNotIn(D.fromisoformat(task["date"]).weekday(), {1, 3})

    def test_cap_across_programs(self):
        apps = [dict(PROGRAM, id="a", name="A", deadline=self.future(40)),
                dict(PROGRAM, id="b", name="B", deadline=self.future(50)),
                dict(PROGRAM, id="c", name="C", deadline=self.future(60))]
        saved = self.run_plan(apps, max_per_day=1)
        dates = [t["date"] for app in saved for t in app["tasks"]]
        self.assertEqual(len(saved), 3)
        self.assertTrue(all(app["tasks"] for app in saved))
        self.assertEqual(len(dates), len(set(dates)))  # never 2 on one day

    def test_weekends_get_more_tasks(self):
        apps = [dict(PROGRAM, id="a", name="A", deadline=self.future(40)),
                dict(PROGRAM, id="b", name="B", deadline=self.future(45))]
        saved = self.run_plan(apps, max_per_day=1, weekend_per_day=3)
        count = {}
        for app in saved:
            for task in app["tasks"]:
                day = D.fromisoformat(task["date"])
                count[day] = count.get(day, 0) + 1
        for day, n in count.items():
            self.assertLessEqual(n, 3 if day.weekday() >= 5 else 1)
        self.assertTrue(any(n > 1 for day, n in count.items()
                            if day.weekday() >= 5))

    def test_without_a_cap_programs_can_share_days(self):
        apps = [dict(PROGRAM, id="a", name="A", deadline=self.future(40)),
                dict(PROGRAM, id="b", name="B", deadline=self.future(40))]
        saved = self.run_plan(apps)
        dates = [t["date"] for app in saved for t in app["tasks"]]
        self.assertGreater(len(dates), len(set(dates)))


if __name__ == "__main__":
    unittest.main()
