"""
Tests for Stage 3 (choosing an angle). They run offline: a fake Claude
client returns a canned reply, so no API key or credit is needed.

Run them from the FreshHelper folder with:
    python -m unittest

Coming from Java? unittest is Python's built-in version of JUnit. Each
method whose name starts with test_ is one test, and self.assertEqual is
like assertEquals.
"""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import ai
import main

SAMPLE_PROFILE = (Path(__file__).parent.parent / "profiles" /
                  "sample_profile.md").read_text(encoding="utf-8")

PROGRAM = {
    "id": "test-program",
    "name": "Test Summer Research Program",
    "organization": "Test University",
    "deadline": "2027-02-15",
    "written_questions": ["Why do you want to do research with us?"],
    "fit": "Strong fit",
    "status": "approved",
    "angle": None,
    "tasks": [],
}

CANNED_REPLY = {
    "question_note": "Answers the one written question.",
    "angles": [
        {
            "title": "The robot that drove itself",
            "pitch": "Write about staying late until the robot worked.",
            "profile_evidence": [
                "Robotics club, programming lead: wrote the autonomous "
                "routine for the team's robot"],
            "fits_questions": ["Why do you want to do research with us?"],
            "missing": ["What the hardest bug was"],
        },
        {
            "title": "Teaching as the test of understanding",
            "pitch": "Tutoring showed how to really learn something.",
            "profile_evidence": [
                "Tutoring taught me that explaining something is the real "
                "test of understanding it."],
            "fits_questions": [],
            "missing": [],
        },
    ],
}


class FakeClient:
    """Stands in for anthropic.Anthropic(). It remembers the prompt it was
    sent and answers with whatever text we give it."""

    def __init__(self, reply_text):
        self.reply_text = reply_text
        self.sent = None
        self.messages = self  # so client.messages.create(...) works

    def create(self, **kwargs):
        self.sent = kwargs
        block = SimpleNamespace(type="text", text=self.reply_text)
        return SimpleNamespace(stop_reason="end_turn", content=[block])


def fenced(data):
    return "Here you go.\n```json\n" + json.dumps(data) + "\n```"


class ProposeAnglesTest(unittest.TestCase):

    def test_returns_the_angles_claude_proposed(self):
        client = FakeClient(fenced(CANNED_REPLY))
        result = ai.propose_angles(PROGRAM, SAMPLE_PROFILE, client=client)
        self.assertEqual(len(result["angles"]), 2)
        self.assertEqual(result["angles"][0]["title"],
                         "The robot that drove itself")

    def test_prompt_contains_profile_and_program_but_no_search(self):
        client = FakeClient(fenced(CANNED_REPLY))
        ai.propose_angles(PROGRAM, SAMPLE_PROFILE, client=client)
        prompt = client.sent["messages"][0]["content"]
        self.assertIn("Jordan Rivera", prompt)          # the profile
        self.assertIn("Why do you want to do research", prompt)  # the question
        self.assertNotIn("{profile}", prompt)           # placeholders filled
        self.assertNotIn("{program}", prompt)
        self.assertEqual(client.sent["tools"], [])      # no web search

    def test_no_angles_is_an_error_not_a_silent_empty_list(self):
        client = FakeClient(fenced({"question_note": "", "angles": []}))
        with self.assertRaises(ValueError):
            ai.propose_angles(PROGRAM, SAMPLE_PROFILE, client=client)


class EvidenceCheckTest(unittest.TestCase):
    """Code checks that every profile line an angle cites is real."""

    def test_exact_quotes_pass(self):
        for angle in CANNED_REPLY["angles"]:
            self.assertEqual(main.unverified_evidence(angle, SAMPLE_PROFILE),
                             [])

    def test_small_formatting_differences_still_pass(self):
        angle = {"profile_evidence": [
            "- ROBOTICS club, programming lead:   wrote the autonomous "
            "routine for the team's robot."]}
        self.assertEqual(main.unverified_evidence(angle, SAMPLE_PROFILE), [])

    def test_invented_fact_is_caught(self):
        made_up = "Won first place at the state robotics championship"
        angle = {"profile_evidence": [made_up]}
        self.assertEqual(main.unverified_evidence(angle, SAMPLE_PROFILE),
                         [made_up])

    def test_angle_with_no_evidence_has_nothing_to_flag(self):
        self.assertEqual(main.unverified_evidence({}, SAMPLE_PROFILE), [])


class PickAngleTest(unittest.TestCase):
    """The human decision point. input() is replaced with canned answers."""

    def angles(self):
        return json.loads(json.dumps(CANNED_REPLY["angles"]))  # fresh copy

    def test_pick_by_number(self):
        with mock.patch("builtins.input", side_effect=["2"]):
            chosen = main.pick_angle(self.angles())
        self.assertEqual(chosen["title"],
                         "Teaching as the test of understanding")
        self.assertEqual(chosen["source"], "ai")

    def test_bad_input_asks_again(self):
        with mock.patch("builtins.input", side_effect=["7", "abc", "1"]), \
                mock.patch("builtins.print"):
            chosen = main.pick_angle(self.angles())
        self.assertEqual(chosen["title"], "The robot that drove itself")

    def test_skip_returns_none(self):
        with mock.patch("builtins.input", side_effect=["s"]):
            self.assertIsNone(main.pick_angle(self.angles()))

    def test_write_your_own(self):
        with mock.patch("builtins.input",
                        side_effect=["w", "My own idea", "About chess."]):
            chosen = main.pick_angle(self.angles())
        self.assertEqual(chosen["title"], "My own idea")
        self.assertEqual(chosen["source"], "me")


class AnglesCommandTest(unittest.TestCase):
    """Runs the whole `angles` command against a temporary folder."""

    def test_saves_the_chosen_angle(self):
        import tempfile
        import storage

        with tempfile.TemporaryDirectory() as folder:
            data_dir = Path(folder) / "applications"
            profile_path = Path(folder) / "profile.md"
            profile_path.write_text(SAMPLE_PROFILE, encoding="utf-8")
            args = SimpleNamespace(profile=str(profile_path), redo=False,
                                   only=None)
            fake_result = json.loads(json.dumps(CANNED_REPLY))

            with mock.patch.object(storage, "DATA_DIR", data_dir), \
                    mock.patch.object(ai, "propose_angles",
                                      return_value=fake_result), \
                    mock.patch("builtins.input", side_effect=["1"]), \
                    mock.patch("builtins.print"):
                storage.save_application(dict(PROGRAM))
                main.cmd_angles(args)
                saved = storage.load_all()[0]

        self.assertEqual(saved["status"], "angle chosen")
        self.assertEqual(saved["angle"]["title"],
                         "The robot that drove itself")
        self.assertEqual(saved["angle"]["unverified_evidence"], [])


if __name__ == "__main__":
    unittest.main()
