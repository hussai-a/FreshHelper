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

import storage

DEFAULT_PROFILE = "profiles/my_profile.md"


def cmd_add(args):
    """Stages 1 to 5: summarize each program on a list, let the user approve
    or reject each one, ask which angle to take, build the timeline,
    and write fill-in-the-blank drafts."""
    print(f"add: would read programs from {args.list_file} "
          f"using profile {args.profile}")
    print("Not built yet. This is the next piece we build.")


def cmd_status(args):
    """Show what's due today, what's next, and what's overdue."""
    applications = storage.load_all()
    if not applications:
        print("No applications yet. Run: python main.py add my_list.txt")
        return
    for app in applications:
        print(f"- {app['name']} (deadline {app['deadline']})")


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
    add.set_defaults(func=cmd_add)

    status = commands.add_parser("status", help="what's due today and next")
    status.set_defaults(func=cmd_status)

    export = commands.add_parser("export", help="export timelines to .ics")
    export.set_defaults(func=cmd_export)

    args = parser.parse_args()
    args.func(args)  # runs whichever cmd_ function matches the command


if __name__ == "__main__":
    main()
