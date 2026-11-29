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
from pathlib import Path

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


# ---------- commands ----------

def cmd_add(args):
    """Stage 1: summarize each program on the list.
    Stage 2: the user approves or rejects each one.
    (Stages 3 to 5 come next.)"""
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


def cmd_status(args):
    """Show what's saved and how close each deadline is."""
    applications = storage.load_all()
    if not applications:
        print("No applications yet. Run: python main.py add my_list.txt")
        return
    for app in sorted(applications, key=lambda a: a.get("deadline") or "9999"):
        deadline = parse_date(app.get("deadline"))
        days = f"{(deadline - datetime.date.today()).days} days left" \
            if deadline else "no deadline"
        print(f"- {app['name']}: {app.get('deadline')} ({days}), "
              f"{app.get('fit')}, {app.get('status')}")


def cmd_export(args):
    """Write every timeline to a calendar file you can import."""
    print("export: not built yet.")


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

    status = commands.add_parser("status", help="what's saved and what's due")
    status.set_defaults(func=cmd_status)

    export = commands.add_parser("export", help="export timelines to .ics")
    export.set_defaults(func=cmd_export)

    args = parser.parse_args()
    args.func(args)  # runs whichever cmd_ function matches the command


if __name__ == "__main__":
    main()
