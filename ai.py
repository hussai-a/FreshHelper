"""
Every call to Claude lives in this file, so the rest of the program never
talks to the AI directly. That makes the AI part easy to find, test, and
swap out.

Rule for every function here: only use facts from the profile. Anything
the profile doesn't say becomes a [FILL IN] blank, never a guess.
"""


def summarize_programs(list_text, profile_text):
    """Stage 1. Read the user's list and return one summary per program:
    name, deadline, requirements, and a fit label
    (Strong fit / Reach / Not eligible yet) with a one-line reason."""
    raise NotImplementedError("Stage 1: next thing we build")


def propose_angles(program, profile_text):
    """Stage 3. Suggest 2 or 3 angles for the written questions, each
    drawn from real experiences in the profile."""
    raise NotImplementedError


def break_down(program):
    """Stage 4 (AI half). Split an application into small tasks
    (update resume, draft essay 1, revise essay 1, ...). The scheduler
    decides the dates, not the AI."""
    raise NotImplementedError


def write_drafts(program, angle, profile_text):
    """Stage 5. Fill-in-the-blank drafts in the user's voice."""
    raise NotImplementedError
