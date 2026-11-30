"""
Tests for the `details` command and the Stage 3 "heads up" warnings.
Offline, with a fake Claude, like tests/test_angles.py.

Run them from the FreshHelper folder with:
    python -m unittest
"""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import ai
import main
import storage
from tests.test_angles import CANNED_REPLY, FakeClient, SAMPLE_PROFILE, fenced

# What a saved program looks like after Stage 3, before the user fixes it.
OLD_APP = {
    "id": "drive",
    "name": "DRIVE in Research Pathway",
    "your_line": "DRIVE program",
    "deadline": "2027-01-19",
    "written_questions": [],
    "fit": "Not eligible yet",
    "status": "angle chosen",
    "angle": {"title": "Old angle"},
    "tasks": [],
}

# What Claude returns after reading the copied form text.
NEW_SUMMARY = {
    "name": "DRIVE in Research Pathway",
    "deadline": "2027-01-19",
    "written_questions": ["Personal Statement (300 words max)"],
    "requirements": ["Relevant courses", "Top 3 project choices"],
    "fit": "Strong fit",
    "fit_reason": "FLI first-year, which the program accepts.",
    # Claude should never set these, but if it does, code must ignore them:
    "status": "rejected",
    "angle": {"title": "Something Claude made up"},
}

FORM_TEXT = ("DRIVE Student Application. Application Deadline: January 19, "
             "2027. Personal Statement: please limit to 300 words. " * 3)


class ReadApplicationTextTest(unittest.TestCase):

    def test_prompt_has_the_copied_text_and_no_search(self):
        client = FakeClient(fenced(NEW_SUMMARY))
        ai.read_application_text({"name": "DRIVE"}, FORM_TEXT,
                                 SAMPLE_PROFILE, client=client)
        prompt = client.sent["messages"][0]["content"]
        self.assertIn("Personal Statement: please limit to 300 words", prompt)
        self.assertIn("Jordan Rivera", prompt)
        self.assertNotIn("{application_text}", prompt)
        self.assertEqual(client.sent["tools"], [])


class DetailsCommandTest(unittest.TestCase):

    def run_details(self, answers, text=FORM_TEXT):
        """Save OLD_APP, run `details DRIVE form.txt`, return what's saved."""
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "form.txt").write_text(text, encoding="utf-8")
            (folder / "profile.md").write_text(SAMPLE_PROFILE,
                                               encoding="utf-8")
            args = SimpleNamespace(name="drive",
                                   text_file=str(folder / "form.txt"),
                                   profile=str(folder / "profile.md"))
            reply = json.loads(json.dumps(NEW_SUMMARY))
            with mock.patch.object(storage, "DATA_DIR", folder / "apps"), \
                    mock.patch.object(ai, "read_application_text",
                                      return_value=reply) as fake_ai, \
                    mock.patch("builtins.input", side_effect=answers), \
                    mock.patch("builtins.print"):
                storage.save_application(json.loads(json.dumps(OLD_APP)))
                main.cmd_details(args)
                return storage.load_all()[0], fake_ai

    def test_approved_update_is_saved(self):
        saved, _ = self.run_details(["y"])
        self.assertEqual(saved["fit"], "Strong fit")
        self.assertEqual(saved["written_questions"],
                         ["Personal Statement (300 words max)"])
        self.assertTrue(saved["details_from_your_copy"])

    def test_claude_cannot_change_your_progress_fields(self):
        saved, _ = self.run_details(["y"])
        self.assertEqual(saved["id"], "drive")
        self.assertEqual(saved["your_line"], "DRIVE program")
        self.assertNotEqual(saved["status"], "rejected")

    def test_new_questions_clear_the_old_angle(self):
        saved, _ = self.run_details(["y"])
        self.assertIsNone(saved["angle"])
        self.assertEqual(saved["status"], "approved")

    def test_rejecting_keeps_the_old_version(self):
        saved, _ = self.run_details(["n"])
        self.assertEqual(saved["fit"], "Not eligible yet")
        self.assertEqual(saved["angle"], {"title": "Old angle"})

    def test_claude_only_sees_program_fields(self):
        _, fake_ai = self.run_details(["y"])
        sent_program = fake_ai.call_args.args[0]
        for key in main.YOUR_FIELDS:
            self.assertNotIn(key, sent_program)

    def test_empty_file_is_refused_before_calling_claude(self):
        saved, fake_ai = self.run_details([], text="   ")
        fake_ai.assert_not_called()
        self.assertEqual(saved["fit"], "Not eligible yet")

    def test_unknown_name_does_nothing(self):
        with mock.patch.object(storage, "load_all", return_value=[OLD_APP]), \
                mock.patch("builtins.print"):
            self.assertIsNone(main.find_application("CURIS"))


class HeadsUpTest(unittest.TestCase):

    def test_heads_up_is_printed_before_the_angles(self):
        result = json.loads(json.dumps(CANNED_REPLY))
        result["heads_up"] = ["The essay asks about maternal health."]
        with mock.patch("builtins.print") as fake_print:
            main.print_angles({"name": "DRIVE"}, result, SAMPLE_PROFILE)
        printed = "\n".join(str(c.args[0]) for c in fake_print.call_args_list
                            if c.args)
        self.assertIn("HEADS UP: The essay asks about maternal health.",
                      printed)
        self.assertLess(printed.index("HEADS UP"),
                        printed.index("The robot that drove itself"))


if __name__ == "__main__":
    unittest.main()
