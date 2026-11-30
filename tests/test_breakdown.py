"""
Tests for the AI half of Stage 4: Claude breaks an application into
concrete steps, and code checks them, adds the steps it always owns, and
picks every date. Offline, with a fake Claude.

Run them from the FreshHelper folder with:
    python -m unittest
"""

import datetime
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import ai
import main
import scheduler
import storage
from tests.test_angles import FakeClient, SAMPLE_PROFILE, fenced

D = datetime.date

APP = {
    "id": "drive",
    "name": "DRIVE",
    "deadline": "2027-01-19",
    "official_url": "https://example.edu/drive",
    "requirements": ["Top 3 project choices"],
    "written_questions": ["Personal Statement (300 words max)"],
    "heads_up": ["The essay asks about maternal health."],
    "status": "angle chosen",
    "tasks": [],
}

AI_STEPS = [
    {"title": "Read the project list and shortlist 5 projects",
     "how": "Open the PDF and look for data or ML.", "start_soon": False},
    {"title": "Email your top 3 mentors with one question each",
     "how": "Send before winter break, faculty reply slowly then.",
     "start_soon": True},
    {"title": "Outline the personal statement", "how": "", "start_soon": False},
]


class BreakDownTest(unittest.TestCase):

    def test_prompt_has_program_heads_up_and_no_search(self):
        client = FakeClient(fenced({"steps": AI_STEPS}))
        steps = ai.break_down(APP, SAMPLE_PROFILE, D(2027, 1, 16),
                              client=client)
        self.assertEqual(len(steps), 3)
        prompt = client.sent["messages"][0]["content"]
        self.assertIn("The essay asks about maternal health.", prompt)
        self.assertIn("2027-01-16", prompt)
        self.assertNotIn("{finish_by}", prompt)
        self.assertEqual(client.sent["tools"], [])

    def test_no_steps_is_an_error(self):
        client = FakeClient(fenced({"steps": []}))
        with self.assertRaises(ValueError):
            ai.break_down(APP, SAMPLE_PROFILE, D(2027, 1, 16), client=client)


class StepsFromAiTest(unittest.TestCase):

    def test_code_adds_first_and_last_steps(self):
        steps = scheduler.steps_from_ai(APP, AI_STEPS)
        self.assertEqual(steps[0]["title"], scheduler.FIRST_STEP)
        self.assertEqual(steps[-2]["title"], "Read everything one last time")
        self.assertEqual(steps[-1]["title"], "Submit DRIVE")
        self.assertEqual(len(steps), len(AI_STEPS) + 3)

    def test_start_soon_steps_move_to_the_front(self):
        steps = scheduler.steps_from_ai(APP, AI_STEPS)
        self.assertEqual(steps[1]["title"],
                         "Email your top 3 mentors with one question each")

    def test_bad_answers_are_rejected(self):
        for bad in ([], [{"title": ""}], [{"how": "no title"}],
                    [{"title": "x"}] * (scheduler.MAX_AI_STEPS + 1)):
            with self.assertRaises(ValueError):
                scheduler.steps_from_ai(APP, bad)


class ScheduleStepsTest(unittest.TestCase):

    def test_start_soon_steps_get_the_first_days(self):
        steps = scheduler.steps_from_ai(APP, AI_STEPS)
        timeline = scheduler.schedule_steps(steps, D(2027, 1, 19),
                                            D(2026, 12, 1))
        self.assertEqual(timeline[0]["date"], "2026-12-01")  # confirm
        self.assertEqual(timeline[1]["date"], "2026-12-02")  # email mentors
        self.assertEqual(timeline[-1]["date"], "2027-01-16")  # 3-day buffer
        self.assertEqual(timeline[1]["how"],
                         "Send before winter break, faculty reply slowly then.")

    def test_dates_stay_in_order_and_skip_busy_days(self):
        steps = scheduler.steps_from_ai(APP, AI_STEPS)
        busy = scheduler.parse_busy("2026-12-02:2026-12-10")
        timeline = scheduler.schedule_steps(steps, D(2027, 1, 19),
                                            D(2026, 12, 1), busy_days=busy)
        dates = [t["date"] for t in timeline]
        self.assertEqual(dates, sorted(dates))
        for date in dates:
            self.assertNotIn(D.fromisoformat(date), busy)


class PlanCommandWithAiTest(unittest.TestCase):

    def run_plan(self, fake_break_down):
        future = (D.today() + datetime.timedelta(days=60)).isoformat()
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "p.md").write_text(SAMPLE_PROFILE, encoding="utf-8")
            args = SimpleNamespace(busy=None, buffer=3, per_day=1,
                                   redo=False, only=None, simple=False,
                                   skip_weekdays=None, max_per_day=None, weekend_per_day=None,
                                   profile=str(folder / "p.md"))
            with mock.patch.object(storage, "DATA_DIR", folder / "apps"), \
                    mock.patch.object(ai, "break_down", fake_break_down), \
                    mock.patch("builtins.print"):
                storage.save_application(dict(APP, deadline=future))
                main.cmd_plan(args)
                return storage.load_all()[0]

    def test_ai_steps_are_planned_with_how(self):
        saved = self.run_plan(mock.Mock(return_value=json.loads(
            json.dumps(AI_STEPS))))
        titles = [t["title"] for t in saved["tasks"]]
        self.assertIn("Read the project list and shortlist 5 projects",
                      titles)
        self.assertTrue(any(t["how"] for t in saved["tasks"]))

    def test_ai_failure_falls_back_to_the_template(self):
        saved = self.run_plan(mock.Mock(side_effect=ValueError("no JSON")))
        titles = [t["title"] for t in saved["tasks"]]
        self.assertEqual(titles, scheduler.make_tasks(APP))


if __name__ == "__main__":
    unittest.main()
