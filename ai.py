"""
Every call to Claude lives in this file, so the rest of the program never
talks to the AI directly. That makes the AI part easy to find, test, and
swap out.

The instructions Claude follows live in the prompts/ folder as plain
English, so you can change how the tool behaves without touching code.

Rule for every function here: only use facts from the profile. Anything
the profile doesn't say becomes a [FILL IN] blank, never a guess.
"""

import datetime
import json
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()  # reads your key from the .env file into the environment

PROMPTS_DIR = Path(__file__).parent / "prompts"
MODEL = os.environ.get("FRESHHELPER_MODEL", "claude-sonnet-5-5")

# Web search lets Claude look up each program's official page.
# max_uses caps how many searches it can run per program (and the cost).
WEB_SEARCH_TOOL = {"type": "web_search_20250305", "name": "web_search",
                   "max_uses": 5}


def _fill_prompt(name, **values):
    """Load prompts/<name>.md and replace each {placeholder} with a value."""
    text = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def _ask(prompt, use_search, client=None):
    """Send one prompt to Claude and return all of its text, joined.

    With web search on, Claude may pause partway through a long search.
    When that happens (stop_reason "pause_turn"), we send its work back
    so it can keep going.
    """
    client = client or anthropic.Anthropic()
    tools = [WEB_SEARCH_TOOL] if use_search else []
    messages = [{"role": "user", "content": prompt}]

    for _ in range(5):  # at most 5 rounds, so it can never loop forever
        response = client.messages.create(
            model=MODEL, max_tokens=4000, messages=messages, tools=tools)
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})

    return "\n".join(block.text for block in response.content
                     if block.type == "text")


def _extract_json(text):
    """Pull the JSON object out of Claude's reply.

    We asked for a ```json block. If it's missing, fall back to the text
    between the first "{" and the last "}".
    """
    match = re.search(r"```json\s*(.*?)```", text, re.DOTALL)
    raw = match.group(1) if match else text[text.find("{"):text.rfind("}") + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError("Claude's reply wasn't valid JSON:\n" + text[:500])


def summarize_program(program_line, profile_text, use_search=True,
                      client=None):
    """Stage 1. Look up one program and return a summary dict with its
    deadline, requirements, written questions, and a fit label
    (Strong fit / Reach / Not eligible yet / Unknown)."""
    prompt = _fill_prompt(
        "summarize",
        today=datetime.date.today().isoformat(),
        program_line=program_line,
        profile=profile_text,
    )
    return _extract_json(_ask(prompt, use_search, client))


def read_application_text(program, application_text, profile_text,
                          client=None):
    """Stage 1, by hand. When web search misses part of an application
    (for example, questions inside a form it can't read), the user copies
    the real page's text into a file and Claude rebuilds the summary from
    it. Returns a summary dict in the same shape as summarize_program."""
    prompt = _fill_prompt(
        "details",
        today=datetime.date.today().isoformat(),
        summary=json.dumps(program, indent=2),
        application_text=application_text,
        profile=profile_text,
    )
    return _extract_json(_ask(prompt, use_search=False, client=client))


# The parts of a saved application that Stage 3 needs. We leave out
# things like the status and tasks, which don't help Claude pick a story.
PROGRAM_FIELDS_FOR_ANGLES = ["name", "organization", "what_it_is",
                             "eligibility", "requirements",
                             "written_questions", "fit", "fit_reason",
                             "ai_policy", "notes"]


def propose_angles(program, profile_text, client=None):
    """Stage 3. Suggest 2 or 3 angles for the written questions, each
    drawn from real experiences in the profile.

    Returns a dict like {"question_note": "...", "angles": [...]}.
    No web search here: everything Claude needs is already in the saved
    summary and the profile, so this call is fast and cheap."""
    details = {key: program.get(key) for key in PROGRAM_FIELDS_FOR_ANGLES}
    prompt = _fill_prompt(
        "angles",
        program=json.dumps(details, indent=2),
        profile=profile_text,
    )
    result = _extract_json(_ask(prompt, use_search=False, client=client))
    if not result.get("angles"):
        raise ValueError("Claude didn't propose any angles.")
    return result


# The parts of a saved application that the breakdown needs.
PROGRAM_FIELDS_FOR_BREAKDOWN = PROGRAM_FIELDS_FOR_ANGLES + [
    "deadline", "deadline_note", "official_url", "angle", "heads_up"]


def break_down(program, profile_text, finish_by, client=None):
    """Stage 4 (AI half). Split an application into small, concrete steps
    (read the project list, email a mentor, draft essay 1, ...), each with
    a short "how". The scheduler decides the dates, not the AI.

    Returns a list of {"title", "how", "start_soon"} dicts."""
    details = {key: program.get(key) for key in PROGRAM_FIELDS_FOR_BREAKDOWN}
    prompt = _fill_prompt(
        "breakdown",
        today=datetime.date.today().isoformat(),
        finish_by=finish_by.isoformat(),
        program=json.dumps(details, indent=2),
        profile=profile_text,
    )
    steps = _extract_json(_ask(prompt, use_search=False,
                               client=client)).get("steps")
    if not steps:
        raise ValueError("Claude didn't propose any steps.")
    return steps


def write_drafts(program, angle, profile_text):
    """Stage 5. Fill-in-the-blank drafts in the user's voice."""
    raise NotImplementedError
