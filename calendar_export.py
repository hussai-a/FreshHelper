"""
Turns timelines into a .ics file, the standard calendar format that
Google Calendar, Apple Calendar, and Outlook can all import.

A .ics file is plain text. Each event looks like this:

    BEGIN:VEVENT
    UID:nist-surf-boulder-3@freshhelper
    DTSTART;VALUE=DATE:20270110
    DTEND;VALUE=DATE:20270111
    SUMMARY:Write a full draft (NIST SURF)
    END:VEVENT

VALUE=DATE means an all-day event. DTEND is the day after, because the
end date isn't included. The UID stays the same every time you export,
so importing again updates events instead of making copies.
"""

import datetime
from pathlib import Path


def _escape(text):
    """Calendar text has to escape backslashes, commas, semicolons, and
    new lines, or the importer reads them as part of the format."""
    return (str(text).replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line):
    """The format says lines should be at most 75 characters. Longer ones
    are split, and each extra piece starts with a space."""
    pieces = [line[:75]]
    line = line[75:]
    while line:
        pieces.append(" " + line[:74])
        line = line[74:]
    return "\r\n".join(pieces)


def _event(uid, date_text, summary, description, stamp):
    day = datetime.date.fromisoformat(date_text)
    next_day = day + datetime.timedelta(days=1)
    return [
        "BEGIN:VEVENT",
        f"UID:{uid}@freshhelper",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTEND;VALUE=DATE:{next_day:%Y%m%d}",
        f"SUMMARY:{_escape(summary)}",
        f"DESCRIPTION:{_escape(description)}",
        "END:VEVENT",
    ]


def build_ics(applications):
    """Return the text of a .ics file with every task, plus one event on
    each real deadline. Applications with no tasks are left out."""
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//FreshHelper//CS193T//EN", "CALSCALE:GREGORIAN"]

    for app in applications:
        if not app.get("tasks"):
            continue
        name = app.get("name") or app["id"]
        link = app.get("official_url") or ""
        for number, task in enumerate(app["tasks"], start=1):
            lines += _event(f"{app['id']}-{number}", task["date"],
                            f"{task['title']} ({name})",
                            f"{task.get('how') or ''}\n\n"
                            f"FreshHelper task {number} of "
                            f"{len(app['tasks'])}. {link}".strip(), stamp)
        if app.get("deadline"):
            lines += _event(f"{app['id']}-deadline", app["deadline"],
                            f"DEADLINE: {name}",
                            f"Official deadline. Check the time zone. {link}"
                            .strip(),
                            stamp)

    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def export_ics(applications, path="output/freshhelper.ics"):
    """Write every task from every application to a .ics file.
    Returns the path and how many tasks went in."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_ics(applications), encoding="utf-8", newline="")
    return path, sum(len(app.get("tasks") or []) for app in applications)
