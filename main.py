"""
FreshHelper: turns a list of programs into approved applications,
day-by-day task timelines, and fill-in-the-blank drafts.

Run `python main.py --help` to see the commands.

Coming from Java? This file is like a class with a `main` method,
except Python doesn't need the class. The line at the very bottom,
`if __name__ == "__main__":`, is Python's version of
`public static void main(String[] args)`.
"""

import argparse  # Python's built-in tool for reading command-line arguments
import datetime
import re
from pathlib import Path

import calendar_export
import scheduler
import storage

DEFAULT_PROFILE = "profiles/my_profile.md"


# ---------- checking the AI's facts with plain code ----------

def parse_date(text):
    """Return a date if text is a real YYYY-MM-DD date, otherwise None."""
    try:
        return datetime.date.fromisoformat(str(text))
    except ValueError:
        return None


def deadline_warning(deadline):
    """Code, not AI, decides whether a deadline looks wrong or urgent."""
    if deadline is None:
        return "No confirmed deadline. Check the official page."
    days_left = (deadline - datetime.date.today()).days
    if days_left < 0:
        return "This date is in the past. It may be last year's cycle."
    if days_left <= 14:
        return f"Only {days_left} days left."
    return None


def _normalize(text):
    """Lowercase, drop a leading "- " bullet, and squash spaces, so small
    formatting differences don't count as a mismatch."""
    text = re.sub(r"\s+", " ", str(text)).strip().lower()
    return text.removeprefix("- ").strip(" .")


def unverified_evidence(angle, profile_text):
    """Code, not AI, checks that every profile line an angle relies on
    really is in the profile. Returns the lines that aren't.

    Claude is asked to copy them word for word. If one doesn't match,
    either Claude paraphrased it or it made something up, and either way
    the user should look before trusting it."""
    profile = _normalize(profile_text)
    return [line for line in angle.get("profile_evidence") or []
            if _normalize(line) not in profile]


def print_summary(number, total, s):
    """Show one program's summary as a card in the terminal."""
    print("\n" + "=" * 60)
    print(f"[{number}/{total}] {s.get('name')}  ({s.get('organization')})")
    print("=" * 60)
    print(s.get("what_it_is", ""))
    print(f"\nFIT: {s.get('fit')}. {s.get('fit_reason', '')}")
    print(f"DEADLINE: {s.get('deadline') or 'not found'}"
          f"  {s.get('deadline_note') or ''}")
    warning = deadline_warning(parse_date(s.get("deadline")))
    if warning:
        print(f"  !! {warning}")
    print(f"ELIGIBILITY: {s.get('eligibility')}")
    print("REQUIREMENTS: " + ", ".join(s.get("requirements") or ["none found"]))
    for question in s.get("written_questions") or []:
        print(f"  - {question}")
    if s.get("ai_policy"):
        print(f"AI POLICY: {s['ai_policy']}")
    print(f"SOURCE: {s.get('official_url')}")
    if s.get("notes"):
        print(f"NOTES: {s['notes']}")


def review(summary):
    """Human review point 1: approve, reject, or fix the deadline.
    Returns the (possibly corrected) summary, or None if rejected."""
    while True:
        choice = input("\nApprove? (y = yes, n = no, d = fix deadline): ")
        choice = choice.strip().lower()
        if choice == "y":
            return summary
        if choice == "n":
            return None
        if choice == "d":
            fixed = parse_date(input("Correct deadline (YYYY-MM-DD): ").strip())
            if fixed:
                summary["deadline"] = fixed.isoformat()
                summary["deadline_checked_by_user"] = True
                print(f"Deadline set to {fixed}.")
            else:
                print("That isn't a valid date. Use the format 2027-01-26.")


def print_angles(app, result, profile_text):
    """Show one program's proposed angles as numbered options.
    Also records, on each angle, any evidence the code couldn't find."""
    print("\n" + "=" * 60)
    print(f"{app.get('name')}  (deadline: {app.get('deadline') or 'not found'})")
    print("=" * 60)
    questions = app.get("written_questions") or []
    if questions:
        print("Written questions:")
        for question in questions:
            print(f"  - {question}")
    if result.get("question_note"):
        print(f"({result['question_note']})")
    for warning in result.get("heads_up") or []:
        print(f"\n  HEADS UP: {warning}")

    for number, angle in enumerate(result["angles"], start=1):
        angle["unverified_evidence"] = unverified_evidence(angle, profile_text)
        print(f"\n  {number}. {angle.get('title')}")
        print(f"     {angle.get('pitch')}")
        for line in angle.get("profile_evidence") or []:
            flag = ("  !! not found word for word in your profile, check it"
                    if line in angle["unverified_evidence"] else "")
            print(f"     from your profile: \"{line}\"{flag}")
        if angle.get("fits_questions"):
            print("     answers: " + "; ".join(angle["fits_questions"]))
        for gap in angle.get("missing") or []:
            print(f"     you'd add: {gap}")


def pick_angle(angles):
    """Human review point 2: pick an angle, write your own, or skip.
    Returns the chosen angle (a dict), or None to skip for now."""
    count = len(angles)
    while True:
        choice = input(f"\nPick an angle (1-{count}), w = write your own, "
                       "s = skip for now: ").strip().lower()
        if choice == "s":
            return None
        if choice == "w":
            title = input("Short name for your angle: ").strip()
            pitch = input("In a sentence or two, what will you write about? ")
            if title:
                return {"title": title, "pitch": pitch.strip(),
                        "profile_evidence": [], "missing": [],
                        "source": "me"}
            print("Give it a name so you can recognize it later.")
            continue
        if choice.isdigit() and 1 <= int(choice) <= count:
            chosen = angles[int(choice) - 1]
            chosen["source"] = "ai"
            return chosen
        print(f"Type a number from 1 to {count}, w, or s.")


# ---------- commands ----------

def cmd_add(args):
    """Stage 1: summarize each program on the list.
    Stage 2: the user approves or rejects each one.
    Stage 3 is its own command (`angles`), so you can take a break
    between approving and choosing."""
    import ai  # imported here so `status` works even without an API key

    programs = [line.strip() for line in
                Path(args.list_file).read_text(encoding="utf-8").splitlines()
                if line.strip()]
    profile = Path(args.profile).read_text(encoding="utf-8")
    print(f"Looking up {len(programs)} program(s). This can take a minute.")

    approved = 0
    for number, line in enumerate(programs, start=1):
        print(f"\nSearching: {line} ...")
        try:
            summary = ai.summarize_program(line, profile,
                                           use_search=not args.no_search)
        except Exception as error:  # one bad lookup shouldn't stop the rest
            print(f"Couldn't summarize '{line}': {error}")
            continue

        print_summary(number, len(programs), summary)
        decision = review(summary)
        if decision is None:
            print("Skipped.")
            continue

        decision["id"] = storage.make_id(decision.get("name") or line)
        decision["your_line"] = line
        decision["status"] = "approved"
        decision["angle"] = None
        decision["tasks"] = []
        path = storage.save_application(decision)
        approved += 1
        print(f"Saved to {path}")

    print(f"\nDone. {approved} of {len(programs)} approved.")
    if approved:
        print("Next: python main.py angles   (choose what to write about)")


# Fields that belong to you and your progress, not to the program.
# Re-reading the application must never overwrite these.
YOUR_FIELDS = ["id", "your_line", "status", "angle", "heads_up", "tasks",
               "target_date", "deadline_checked_by_user"]


def find_application(name_part):
    """Return the one saved application whose name contains name_part,
    or None (after explaining why) if there are zero or several."""
    matches = [a for a in storage.load_all()
               if name_part.lower() in (a.get("name") or "").lower()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        print(f"No saved program has '{name_part}' in its name. "
              "Run `python main.py status` to see the names.")
    else:
        print(f"'{name_part}' matches {len(matches)} programs. Be more specific:")
        for app in matches:
            print(f"  - {app.get('name')}")
    return None


def cmd_details(args):
    """Fix what the web search missed. You open the real application,
    copy all its text into a file, and Claude re-reads the program from
    that text. You approve the new summary before anything is saved."""
    import ai

    app = find_application(args.name)
    if app is None:
        return
    text = Path(args.text_file).read_text(encoding="utf-8")
    if len(text.strip()) < 50:
        print("That file looks almost empty. Copy the whole application "
              "page (Ctrl+A, then Ctrl+C) and paste it into the file.")
        return
    profile = Path(args.profile).read_text(encoding="utf-8")

    print(f"Reading the application text for {app.get('name')} ...")
    try:
        program_only = {k: v for k, v in app.items() if k not in YOUR_FIELDS}
        updated = ai.read_application_text(program_only, text, profile)
    except Exception as error:
        print(f"Couldn't read it: {error}")
        return

    print_summary(1, 1, updated)
    if review(updated) is None:
        print("Kept the old version. Nothing changed.")
        return

    for key in YOUR_FIELDS:  # your progress always comes from the old file
        updated.pop(key, None)
        if key in app:
            updated[key] = app[key]
    updated["details_from_your_copy"] = True

    old_questions = app.get("written_questions") or []
    if app.get("angle") and updated.get("written_questions") != old_questions:
        updated["angle"] = None
        updated["heads_up"] = []
        updated["status"] = "approved"
        print("The written questions changed, so your old angle was cleared.")

    path = storage.save_application(updated)
    print(f"Saved to {path}")
    print(f"Next: python main.py angles --only \"{args.name}\"")


def cmd_angles(args):
    """Stage 3: for each approved program, Claude proposes angles from
    your profile and you pick one.

    The profile is read fresh every time, so if you edit it, the next
    run uses the new version. By default this only shows programs that
    don't have an angle yet. Use --redo to choose again for all of them."""
    import ai

    profile = Path(args.profile).read_text(encoding="utf-8")
    applications = storage.load_all()
    if args.only:
        applications = [a for a in applications
                        if args.only.lower() in (a.get("name") or "").lower()]
    todo = [a for a in applications
            if a.get("status") != "rejected"
            and (args.redo or not a.get("angle"))]
    if not todo:
        print("Nothing to do: every approved program already has an angle. "
              "Use --redo to choose again.")
        return

    print(f"Proposing angles for {len(todo)} program(s).")
    chosen_count = 0
    for app in todo:
        print(f"\nThinking about: {app.get('name')} ...")
        try:
            result = ai.propose_angles(app, profile)
        except Exception as error:  # one bad call shouldn't stop the rest
            print(f"Couldn't propose angles for {app.get('name')}: {error}")
            continue

        print_angles(app, result, profile)
        angle = pick_angle(result["angles"])
        if angle is None:
            print("Skipped. Run `python main.py angles` again later.")
            continue

        app["angle"] = angle
        app["heads_up"] = result.get("heads_up") or []  # for the drafts later
        app["status"] = "angle chosen"
        storage.save_application(app)
        chosen_count += 1
        print(f"Saved: {angle['title']}")

    print(f"\nDone. Chose an angle for {chosen_count} of {len(todo)}.")


def cmd_status(args):
    """Show what's saved and how close each deadline is."""
    applications = storage.load_all()
    if not applications:
        print("No applications yet. Run: python main.py add my_list.txt")
        return
    for app in sorted(applications, key=lambda a: a.get("deadline") or "9999"):
        deadline = parse_date(app.get("deadline"))
        target = parse_date(app.get("target_date"))
        if deadline:
            days = f"{(deadline - datetime.date.today()).days} days left"
        elif target:
            days = f"no official deadline, your target is {target}"
        else:
            days = "no deadline"
        print(f"- {app['name']}: {app.get('deadline')} ({days}), "
              f"{app.get('fit')}, {app.get('status')}")
        if app.get("angle"):
            print(f"    angle: {app['angle'].get('title')}")

    # The daily brief: what's due today, what's late, and what's next.
    today = datetime.date.today().isoformat()
    tasks = sorted((task["date"], task["title"], app["name"])
                   for app in applications for task in app.get("tasks") or []
                   if not task.get("done"))
    overdue = [t for t in tasks if t[0] < today]
    due_today = [t for t in tasks if t[0] == today]
    upcoming = [t for t in tasks if t[0] > today][:3]
    for heading, group in [("Overdue", overdue), ("Today", due_today),
                           ("Next up", upcoming)]:
        if group:
            print(f"\n{heading}:")
            for date, title, name in group:
                print(f"  {date}  {title} ({name})")


def ask_target_date(app):
    """Human decision for a program with no confirmed deadline (CURIS
    summer, for example). We never guess a deadline. Instead the user can
    set their own target date, which is saved separately so it's never
    mistaken for the official one. Returns a date, or None to skip."""
    print(f"\n{app.get('name')} has no confirmed deadline.")
    while True:
        text = input("Pick your own target date (YYYY-MM-DD), "
                     "or press Enter to skip for now: ").strip()
        if not text:
            return None
        target = parse_date(text)
        if target and target > datetime.date.today():
            return target
        print("Use a future date in the format 2027-01-26.")


def make_steps(app, profile, deadline, buffer_days, simple):
    """Stage 4, part 1: what the steps are. Claude breaks the application
    into concrete steps (judgment). If that fails, or you pass --simple,
    a plain code template is used instead, so planning never breaks."""
    if simple:
        return scheduler.steps_from_template(app)
    import ai
    finish_by = deadline - datetime.timedelta(days=buffer_days)
    try:
        return scheduler.steps_from_ai(
            app, ai.break_down(app, profile, finish_by))
    except Exception as error:
        print(f"Couldn't get AI steps ({error}). Using the simple template.")
        return scheduler.steps_from_template(app)


def cmd_plan(args):
    """Stage 4: break each program into small, concrete steps (Claude),
    then give each step a date, working back from the deadline (plain
    code). Claude never picks a date.

    By default this only plans programs that don't have a timeline yet.
    Use --redo to plan all of them again (for example, after adding
    busy days)."""
    busy = set()
    for text in args.busy or []:
        try:
            busy |= scheduler.parse_busy(text)
        except ValueError as error:
            print(f"Couldn't read busy day '{text}': {error}")
            return
    skip_weekdays = set()
    if args.skip_weekdays:
        try:
            skip_weekdays = scheduler.parse_weekdays(args.skip_weekdays)
        except ValueError as error:
            print(f"Couldn't read --skip-weekdays: {error}")
            return

    today = datetime.date.today()
    profile = ""
    if not args.simple:
        profile = Path(args.profile).read_text(encoding="utf-8")
    applications = storage.load_all()
    if args.only:
        applications = [a for a in applications
                        if args.only.lower() in (a.get("name") or "").lower()]
    todo = [a for a in applications if a.get("status") != "rejected"
            and (args.redo or not a.get("tasks"))]
    if not todo:
        print("Nothing to plan: every program already has a timeline. "
              "Use --redo to plan again.")
        return

    # Earliest deadline first, so the most urgent program gets first pick
    # of the days when there's a cap on tasks per day across programs.
    todo.sort(key=lambda a: a.get("deadline") or a.get("target_date")
              or "9999")

    # Count tasks already on each day from programs we aren't replanning.
    day_load = {}
    for other in storage.load_all():
        if any(other.get("id") == a.get("id") for a in todo):
            continue
        for task in other.get("tasks") or []:
            day = parse_date(task.get("date"))
            if day:
                day_load[day] = day_load.get(day, 0) + 1

    planned = 0
    for app in todo:
        deadline = parse_date(app.get("deadline"))
        if deadline is None:
            deadline = parse_date(app.get("target_date"))
            if deadline is None or args.redo:
                deadline = ask_target_date(app)
            if deadline is None:
                print("Skipped. Run `python main.py plan` again once you "
                      "know the date.")
                continue
            app["target_date"] = deadline.isoformat()
        if deadline <= today:
            print(f"\n{app.get('name')}: the deadline {deadline} has passed "
                  "or is today, so there's nothing to plan. Skipped.")
            continue

        if not args.simple:
            print(f"\nBreaking down {app.get('name')} ...")
        steps = make_steps(app, profile, deadline, args.buffer, args.simple)
        blocked = busy | scheduler.weekday_dates(skip_weekdays, today,
                                                 deadline)

        def room(day):
            return scheduler.room_on(day, day_load, args.per_day,
                                     args.weekend_per_day, args.max_per_day)

        try:
            app["tasks"] = scheduler.schedule_steps(
                steps, deadline, today, busy_days=blocked,
                buffer_days=args.buffer, per_day=args.per_day, room=room)
        except scheduler.NotEnoughTime as error:
            print(f"\n{app.get('name')}: not enough time. {error}")
            continue

        for task in app["tasks"]:
            day = parse_date(task["date"])
            day_load[day] = day_load.get(day, 0) + 1
        storage.save_application(app)
        planned += 1
        label = "target date" if app.get("target_date") and \
            not app.get("deadline") else "deadline"
        print(f"\n{app.get('name')} ({label} {deadline}):")
        for task in app["tasks"]:
            print(f"  {task['date']}  {task['title']}")
            if task.get("how"):
                print(f"              how: {task['how']}")

    print(f"\nDone. Planned {planned} of {len(todo)}.")
    if planned:
        print("Next: python main.py export   (put it on your calendar)")


def cmd_export(args):
    """Write every timeline to a calendar file you can import."""
    applications = [a for a in storage.load_all() if a.get("tasks")]
    if not applications:
        print("No timelines yet. Run: python main.py plan")
        return
    path, count = calendar_export.export_ics(applications, args.output)
    print(f"Wrote {count} tasks from {len(applications)} program(s) "
          f"to {path}")
    print("To add it to Google Calendar: Settings > Import & export > "
          "Import, then pick this file.")


def main():
    parser = argparse.ArgumentParser(
        prog="freshhelper",
        description="Break applications into daily tasks and fill-in drafts.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add programs from a list file")
    add.add_argument("list_file", help="text file, one program per line")
    add.add_argument("--profile", default=DEFAULT_PROFILE,
                     help=f"your profile file (default: {DEFAULT_PROFILE})")
    add.add_argument("--no-search", action="store_true",
                     help="skip web search (cheaper, but less accurate)")
    add.set_defaults(func=cmd_add)

    details = commands.add_parser(
        "details", help="fill in what the search missed, from the real page")
    details.add_argument("name", help="part of the program's name, e.g. DRIVE")
    details.add_argument("text_file",
                         help="text file with the application page copied in")
    details.add_argument("--profile", default=DEFAULT_PROFILE,
                         help=f"your profile file (default: {DEFAULT_PROFILE})")
    details.set_defaults(func=cmd_details)

    angles = commands.add_parser(
        "angles", help="choose what to write about for each approved program")
    angles.add_argument("--profile", default=DEFAULT_PROFILE,
                        help=f"your profile file (default: {DEFAULT_PROFILE})")
    angles.add_argument("--redo", action="store_true",
                        help="choose again, even for programs that have one")
    angles.add_argument("--only", metavar="NAME",
                        help="only programs whose name contains NAME")
    angles.set_defaults(func=cmd_angles)

    status = commands.add_parser("status", help="what's saved and what's due")
    status.set_defaults(func=cmd_status)

    plan = commands.add_parser(
        "plan", help="break each program into dated daily tasks")
    plan.add_argument("--busy", action="append", metavar="DATE[:DATE]",
                      help="a day or range to keep free, like 2026-12-08 or "
                           "2026-12-08:2026-12-12 (use it more than once "
                           "for more)")
    plan.add_argument("--buffer", type=int,
                      default=scheduler.DEFAULT_BUFFER_DAYS,
                      help="finish this many days early (default: "
                           f"{scheduler.DEFAULT_BUFFER_DAYS})")
    plan.add_argument("--per-day", type=int,
                      default=scheduler.DEFAULT_PER_DAY,
                      help="most tasks per program per day (default: "
                           f"{scheduler.DEFAULT_PER_DAY})")
    plan.add_argument("--skip-weekdays", metavar="DAYS",
                      help="never plan on these weekdays, like tue,thu "
                           "(your heaviest class days)")
    plan.add_argument("--max-per-day", type=int, metavar="N",
                      help="most tasks on one day across ALL programs "
                           "(for example 1). Off by default")
    plan.add_argument("--weekend-per-day", type=int, metavar="N",
                      help="most tasks on a Saturday or Sunday, so weekends "
                           "can be heavier (with --max-per-day, this is the "
                           "weekend total across all programs)")
    plan.add_argument("--redo", action="store_true",
                      help="plan again, even for programs that have one")
    plan.add_argument("--simple", action="store_true",
                      help="skip the AI breakdown and use the basic task "
                           "template (free, works offline)")
    plan.add_argument("--profile", default=DEFAULT_PROFILE,
                      help=f"your profile file (default: {DEFAULT_PROFILE})")
    plan.add_argument("--only", metavar="NAME",
                      help="only programs whose name contains NAME")
    plan.set_defaults(func=cmd_plan)

    export = commands.add_parser("export", help="export timelines to .ics")
    export.add_argument("--output", default="output/freshhelper.ics",
                        help="where to write the file "
                             "(default: output/freshhelper.ics)")
    export.set_defaults(func=cmd_export)

    args = parser.parse_args()
    args.func(args)  # runs whichever cmd_ function matches the command


if __name__ == "__main__":
    main()
