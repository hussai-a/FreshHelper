"""
Tests for Stage 4 (the plan) and the calendar export. No AI is involved
in this stage, so these tests check exact dates.

Run them from the FreshHelper folder with:
    python -m unittest
"""

import datetime
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import calendar_export
import main
import scheduler
import storage

D = datetime.date  # shorter to type: D(2027, 1, 10)

PROGRAM = {
    "id": "test-program",
    "name": "Test Summer Research Program",
    "deadline": "2027-02-15",
    "requirements": ["resume", "transcript", "2 recommendation letters",
                     "personal statement"],
    "written_questions": ["Why research?", "Tell us about a challenge."],
    "official_url": "https://example.edu/program",
    "status": "angle chosen",
    "angle": {"title": "The robot that drove itself"},
    "tasks": [],
}


class MakeTasksTest(unittest.TestCase):

    def test_letters_first_submit_last(self):
        tasks = scheduler.make_tasks(PROGRAM)
        self.assertIn("Confirm the deadline", tasks[0])
        self.assertEqual(tasks[1], "Ask for: 2 recommendation letters")
        self.assertEqual(tasks[-1], "Submit Test Summer Research Program")

    def test_three_steps_per_question_and_angle_is_mentioned(self):
        tasks = scheduler.make_tasks(PROGRAM)
        self.assertEqual(sum("Why research?" in t for t in tasks), 3)
        self.assertTrue(any("The robot that drove itself" in t
                            for t in tasks))

    def test_statement_requirement_not_counted_twice(self):
        # "personal statement" is writing, and the program already listed
        # its written questions, so it shouldn't become its own task.
        tasks = scheduler.make_tasks(PROGRAM)
        self.assertFalse(any("personal statement" in t for t in tasks))

    def test_essay_requirement_used_when_no_questions_found(self):
        app = {"name": "X", "requirements": ["500-word essay"],
               "written_questions": []}
        tasks = scheduler.make_tasks(app)
        self.assertEqual(sum("500-word essay" in t for t in tasks), 3)

    def test_angle_but_no_questions_still_plans_writing(self):
        # Like CURIS: no prompts posted yet, but an angle was chosen.
        app = {"name": "X", "requirements": ["resume"],
               "written_questions": [], "angle": {"title": "Chess"}}
        tasks = scheduler.make_tasks(app)
        self.assertIn("Write a full draft: your written answers", tasks)


class BuildTimelineTest(unittest.TestCase):

    def test_every_task_before_deadline_minus_buffer_and_in_order(self):
        tasks = ["a", "b", "c", "d"]
        timeline = scheduler.build_timeline(
            tasks, deadline=D(2027, 1, 31), start_date=D(2027, 1, 1),
            buffer_days=3)
        dates = [D.fromisoformat(t["date"]) for t in timeline]
        self.assertEqual([t["title"] for t in timeline], tasks)
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[-1], D(2027, 1, 28))  # last free day
        self.assertGreaterEqual(dates[0], D(2027, 1, 1))

    def test_spread_out_one_task_per_day(self):
        timeline = scheduler.build_timeline(
            ["a", "b", "c"], deadline=D(2027, 1, 13),
            start_date=D(2027, 1, 1), buffer_days=3)
        # 10 free days (Jan 1 to 10), 3 tasks: no two on the same day,
        # and not all bunched at the end.
        self.assertEqual([t["date"] for t in timeline],
                         ["2027-01-03", "2027-01-06", "2027-01-10"])

    def test_busy_days_are_skipped(self):
        busy = scheduler.parse_busy("2027-01-02:2027-01-09")
        timeline = scheduler.build_timeline(
            ["a", "b"], deadline=D(2027, 1, 13), start_date=D(2027, 1, 1),
            busy_days=busy, buffer_days=3)
        self.assertEqual([t["date"] for t in timeline],
                         ["2027-01-01", "2027-01-10"])

    def test_not_enough_time_says_so_instead_of_cramming(self):
        with self.assertRaises(scheduler.NotEnoughTime):
            scheduler.build_timeline(
                ["a", "b", "c", "d", "e"], deadline=D(2027, 1, 6),
                start_date=D(2027, 1, 1), buffer_days=3)

    def test_more_per_day_makes_it_fit(self):
        timeline = scheduler.build_timeline(
            ["a", "b", "c", "d"], deadline=D(2027, 1, 5),
            start_date=D(2027, 1, 1), buffer_days=3, per_day=2)
        self.assertEqual([t["date"] for t in timeline],
                         ["2027-01-01", "2027-01-01",
                          "2027-01-02", "2027-01-02"])

    def test_short_deadline_shrinks_the_buffer(self):
        # Deadline in 2 days: a 3 day buffer can't fit, so finish the
        # day before the deadline.
        timeline = scheduler.build_timeline(
            ["a"], deadline=D(2027, 1, 3), start_date=D(2027, 1, 1))
        self.assertEqual(timeline[0]["date"], "2027-01-02")

    def test_parse_busy_rejects_backwards_range(self):
        with self.assertRaises(ValueError):
            scheduler.parse_busy("2027-01-09:2027-01-02")


class CalendarExportTest(unittest.TestCase):

    def app_with_tasks(self):
        app = dict(PROGRAM)
        app["tasks"] = [{"date": "2027-01-10", "title": "Draft, then rest",
                         "done": False}]
        return app

    def test_all_day_events_for_tasks_and_deadline(self):
        text = calendar_export.build_ics([self.app_with_tasks()])
        self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertIn("DTSTART;VALUE=DATE:20270110\r\n", text)
        self.assertIn("DTEND;VALUE=DATE:20270111\r\n", text)
        self.assertIn("UID:test-program-1@freshhelper", text)
        self.assertIn("SUMMARY:DEADLINE: Test Summer Research Program", text)
        self.assertIn("Draft\\, then rest", text)  # comma escaped
        self.assertEqual(text.count("BEGIN:VEVENT"), 2)

    def test_lines_are_folded_at_75(self):
        app = self.app_with_tasks()
        app["tasks"][0]["title"] = "x" * 200
        for line in calendar_export.build_ics([app]).split("\r\n"):
            self.assertLessEqual(len(line), 75)

    def test_target_date_is_not_shown_as_a_deadline(self):
        app = self.app_with_tasks()
        app["deadline"] = None
        app["target_date"] = "2027-03-01"
        text = calendar_export.build_ics([app])
        self.assertNotIn("DEADLINE", text)


class PlanCommandTest(unittest.TestCase):
    """Runs the whole `plan` command against a temporary folder."""

    def run_plan(self, app, answers=()):
        args = SimpleNamespace(busy=None, buffer=3, per_day=1, redo=False,
                               only=None, skip_weekdays=None,
                               max_per_day=None, weekend_per_day=None, simple=True, profile=None)
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(storage, "DATA_DIR", Path(folder)), \
                    mock.patch("builtins.input", side_effect=list(answers)), \
                    mock.patch("builtins.print"):
                storage.save_application(dict(app))
                main.cmd_plan(args)
                return storage.load_all()[0]

    def future(self, days):
        return (D.today() + datetime.timedelta(days=days)).isoformat()

    def test_saves_a_timeline(self):
        app = dict(PROGRAM, deadline=self.future(60))
        saved = self.run_plan(app)
        self.assertEqual(len(saved["tasks"]), len(scheduler.make_tasks(app)))
        self.assertLess(saved["tasks"][-1]["date"], app["deadline"])

    def test_no_deadline_asks_for_a_target_date(self):
        target = self.future(45)
        saved = self.run_plan(dict(PROGRAM, deadline=None), [target])
        self.assertEqual(saved["target_date"], target)
        self.assertIsNone(saved["deadline"])  # never invents a deadline
        self.assertTrue(saved["tasks"])

    def test_no_deadline_can_be_skipped(self):
        saved = self.run_plan(dict(PROGRAM, deadline=None), [""])
        self.assertEqual(saved["tasks"], [])

    def test_past_deadline_is_skipped(self):
        saved = self.run_plan(dict(PROGRAM, deadline=self.future(-5)))
        self.assertEqual(saved["tasks"], [])


if __name__ == "__main__":
    unittest.main()
