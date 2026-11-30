"""
Stage 4: builds the day-by-day timeline. This part is plain Python on
purpose: dates have to be exactly right, so no AI is involved here.

There are two steps:

1. make_tasks(app) turns a saved application into a list of small tasks
   (confirm the details, ask for letters, outline, draft, revise, submit).
   It only uses what Stage 1 already saved, so it's fast, free, and
   gives the same answer every time.

2. build_timeline(tasks, deadline, start_date) gives each task a date:
   - Start from the deadline and work backward.
   - Leave a buffer: aim to finish a few days before the real deadline.
   - Spread tasks out so no single day gets overloaded.
   - Skip days the user marks as busy (midterm weeks, travel).
   - If there isn't enough time, say so clearly instead of cramming.
"""

import datetime

DEFAULT_BUFFER_DAYS = 3   # finish this many days before the real deadline
DEFAULT_PER_DAY = 1       # most tasks for one program on one day


class NotEnoughTime(Exception):
    """Raised when the tasks don't fit before the deadline.
    Like a custom exception class in Java (class X extends Exception)."""


# Words that tell us a requirement is something you ask another person for,
# so it goes first (letters take other people's time).
ASK_SOMEONE_WORDS = ("recommendation", "reference", "letter", "recommender")

# Words that tell us a requirement is writing. If the program listed its
# written questions, those already cover this, so we don't double count.
WRITING_WORDS = ("essay", "statement", "short answer", "question", "prompt",
                 "response")


def _has_any(text, words):
    text = text.lower()
    return any(word in text for word in words)


def make_tasks(app):
    """Turn one saved application into an ordered list of task titles.

    Order matters: the scheduler keeps this order, so things that take
    other people's time (letters) come first and submitting comes last."""
    name = app.get("name") or "this program"
    requirements = [str(r) for r in app.get("requirements") or []]
    questions = [str(q) for q in app.get("written_questions") or []]

    # If Stage 1 found no written questions but the requirements mention
    # an essay or statement, treat those requirements as the questions.
    if not questions:
        questions = [r for r in requirements if _has_any(r, WRITING_WORDS)]
    other = [r for r in requirements if not _has_any(r, WRITING_WORDS)]

    tasks = ["Confirm the deadline and requirements on the official page"]
    tasks += [f"Ask for: {r}" for r in other if _has_any(r, ASK_SOMEONE_WORDS)]
    tasks += [f"Prepare: {r}" for r in other
              if not _has_any(r, ASK_SOMEONE_WORDS)]

    angle = (app.get("angle") or {}).get("title")
    # Stage 1 found no prompts, but you chose an angle, so there will be
    # writing. Plan for it under a general name until the real prompts post.
    if not questions and angle:
        questions = ["your written answers"]
    for question in questions:
        about = f" (angle: {angle})" if angle else ""
        tasks.append(f"Outline your answer to: {question}{about}")
        tasks.append(f"Write a full draft: {question}")
        tasks.append(f"Revise and cut to the word limit: {question}")

    tasks.append("Read everything one last time")
    tasks.append(f"Submit {name}")
    return tasks


def parse_busy(text):
    """Turn '2026-12-08' or '2026-12-08:2026-12-12' into a set of dates.
    Raises ValueError if the dates aren't real."""
    first, _, last = text.partition(":")
    start = datetime.date.fromisoformat(first.strip())
    end = datetime.date.fromisoformat(last.strip()) if last else start
    if end < start:
        raise ValueError(f"{text}: the end comes before the start")
    return {start + datetime.timedelta(days=n)
            for n in range((end - start).days + 1)}


WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_weekdays(text):
    """Turn 'tue,thu' into {1, 3} (Monday is 0, like Python's weekday()).
    Raises ValueError for anything that isn't a weekday name."""
    days = set()
    for name in text.lower().replace(" ", "").split(","):
        if name[:3] not in WEEKDAYS or not name:
            raise ValueError(f"'{name}' isn't a weekday. Use mon, tue, ...")
        days.add(WEEKDAYS.index(name[:3]))
    return days


def weekday_dates(weekdays, start, end):
    """Every date from start to end that falls on one of the weekdays.
    The scheduler already skips busy dates, so this turns 'every Tuesday'
    into a set of busy dates it understands."""
    return {start + datetime.timedelta(days=n)
            for n in range((end - start).days + 1)
            if (start + datetime.timedelta(days=n)).weekday() in weekdays}


def room_on(day, day_load, per_day=DEFAULT_PER_DAY, weekend_per_day=None,
            max_per_day=None):
    """How many of one program's tasks can go on this day.

    Weekdays: per_day. Weekends (Saturday, Sunday): weekend_per_day if
    given, so weekends can be heavier. If max_per_day is set, it caps the
    total across ALL programs (day_load counts tasks already planned), and
    on weekends weekend_per_day is the total cap instead."""
    weekend = day.weekday() >= 5
    room = weekend_per_day if weekend and weekend_per_day else per_day
    if max_per_day:
        cap = weekend_per_day if weekend and weekend_per_day else max_per_day
        room = min(room, cap - day_load.get(day, 0))
    return max(room, 0)


MAX_AI_STEPS = 15
FIRST_STEP = "Confirm the deadline and requirements on the official page"


def steps_from_ai(app, steps):
    """Check the AI's steps and wrap them with the steps code always adds.

    Code, not AI, guarantees the first and last steps (confirm the facts,
    read it over, submit), so they can never be forgotten. Steps marked
    start_soon (they wait on other people) move to the front.
    Returns a list of {"title", "how", "start_soon"} dicts.
    Raises ValueError if the AI's answer isn't usable."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_AI_STEPS:
        raise ValueError(f"expected 1 to {MAX_AI_STEPS} steps")
    cleaned = []
    for step in steps:
        title = str((step or {}).get("title") or "").strip()
        if not title:
            raise ValueError("a step had no title")
        cleaned.append({"title": title,
                        "how": str(step.get("how") or "").strip(),
                        "start_soon": bool(step.get("start_soon"))})

    soon = [s for s in cleaned if s["start_soon"]]
    later = [s for s in cleaned if not s["start_soon"]]
    name = app.get("name") or "this program"
    return ([{"title": FIRST_STEP, "how": app.get("official_url") or "",
              "start_soon": True}]
            + soon + later
            + [{"title": "Read everything one last time", "how": "",
                "start_soon": False},
               {"title": f"Submit {name}", "how": app.get("official_url")
                or "", "start_soon": False}])


def steps_from_template(app):
    """The simple, no-AI version: make_tasks titles as step dicts."""
    return [{"title": title, "how": "",
             "start_soon": title == FIRST_STEP or title.startswith("Ask for:")}
            for title in make_tasks(app)]


def schedule_steps(steps, deadline, start_date, busy_days=None,
                   buffer_days=DEFAULT_BUFFER_DAYS, per_day=DEFAULT_PER_DAY,
                   room=None):
    """Give each step a date. Steps at the front marked start_soon get the
    earliest free days; the rest are spread out as usual.
    Returns {"date", "title", "how", "done"} dicts."""
    front = 0
    while front < len(steps) and steps[front].get("start_soon"):
        front += 1
    timeline = build_timeline([s["title"] for s in steps], deadline,
                              start_date, busy_days, buffer_days, per_day,
                              front=front, room=room)
    for task, step in zip(timeline, steps):
        task["how"] = step.get("how") or ""
    return timeline


def build_timeline(tasks, deadline, start_date, busy_days=None,
                   buffer_days=DEFAULT_BUFFER_DAYS, per_day=DEFAULT_PER_DAY,
                   front=0, room=None):
    """Return a list of {"date", "title", "done"} dicts, one per task,
    in the same order as `tasks`.

    room, if given, is a function that says how many tasks fit on a given
    day (see room_on). Otherwise every free day fits per_day tasks.

    The first `front` tasks take the earliest free slots, back to back
    (for things that wait on other people). The rest are spread evenly.

    Raises NotEnoughTime if the tasks can't fit, instead of cramming."""
    busy_days = busy_days or set()
    finish_by = deadline - datetime.timedelta(days=buffer_days)

    # If the buffer doesn't fit, use as much of it as we can: finish the
    # day before the deadline rather than refusing outright.
    if finish_by < start_date:
        finish_by = deadline - datetime.timedelta(days=1)

    # Every day from start_date to finish_by that isn't busy.
    free_days = []
    day = start_date
    while day <= finish_by:
        if day not in busy_days:
            free_days.append(day)
        day += datetime.timedelta(days=1)

    # A "slot" is one task's worth of room on one day.
    room = room or (lambda day: per_day)
    slots = [d for d in free_days for _ in range(room(d))]
    if len(tasks) > len(slots):
        raise NotEnoughTime(
            f"{len(tasks)} tasks but only {len(free_days)} free day(s) "
            f"between {start_date} and {finish_by}. Free up some busy days, "
            f"allow more tasks per day (--per-day), or skip this one.")

    # The front tasks go in the first slots, one after another.
    timeline = []
    for i, title in enumerate(tasks[:front]):
        timeline.append({"date": slots[i].isoformat(), "title": title,
                         "done": False})

    # Spread the rest evenly over the slots that are left, working back
    # from the end so the last task always lands on the last free day.
    # Example: 3 tasks and 9 slots puts them in slots 2, 5, and 8.
    rest, rest_slots = tasks[front:], slots[front:]
    for i, title in enumerate(rest):
        slot = (i + 1) * len(rest_slots) // len(rest) - 1
        timeline.append({"date": rest_slots[slot].isoformat(),
                         "title": title, "done": False})
    return timeline
