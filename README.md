# FreshHelper

An AI workflow that helps first-year students find the applications they can actually land, break each one into small daily tasks, and get started on the writing.

Built by Hussai Arias for CS193T (Thinking with AI) at Stanford, fall 2026.

## The problem

As a first-year student, applications for research, internships, and early programs pile up fast. Each one feels like one big overwhelming task, so it gets pushed off, and deadlines get missed. There is no "today I do this, tomorrow I do that."

## How it works

```
your list of programs
        │
        ▼
1. SUMMARIZE   AI reads each program: what it is, deadline, requirements,
               and a fit label (Strong fit / Reach / Not eligible yet)
        │
        ▼
2. APPROVE     You approve or reject each one          ← you decide
        │
        ▼
3. CHOOSE      For each approved program, AI proposes angles from your
   AN ANGLE    profile for the written questions. You pick one.  ← you decide
        │
        ▼
4. PLAN        Code builds a day-by-day task timeline back from the
               deadline and exports it to your calendar
        │
        ▼
5. DRAFT       AI writes fill-in-the-blank drafts in your voice.
               Anything it doesn't know about you is left as a blank.
```

## Design principles

- **AI for judgment, code for facts that must be exact.** Claude handles reading programs, judging fit, and drafting. Plain Python handles dates, scheduling, and tracking, because a wrong deadline is the worst possible bug for this tool.
- **The human makes the key decisions.** You choose which programs to pursue and which story to tell. The tool never submits anything.
- **No invented facts.** Drafts only use what is in your profile. Gaps become `[FILL IN]` blanks, and the final words are yours.
- **Private by default.** Your real profile, your API key, and your generated drafts stay on your computer and are never uploaded.

## Setup

1. Install Python 3.10 or newer.
2. Clone this repo and install the dependencies:
   ```
   git clone https://github.com/hussai-a/FreshHelper.git
   cd FreshHelper
   python -m pip install -r requirements.txt
   ```
3. Get an API key from [console.anthropic.com](https://console.anthropic.com). Copy `.env.example` to a new file named `.env` and paste your key into it.
4. Copy `profiles/sample_profile.md` to `profiles/my_profile.md` and replace the contents with your own information.

## Usage

```
python main.py add my_list.txt    # Stages 1 and 2: summarize and approve
python main.py details DRIVE form.txt   # fix what the search missed (see below)
python main.py angles             # Stage 3: choose what to write about
python main.py plan               # Stage 4: dated daily tasks for each program
python main.py export             # Stage 4: write your timeline to a calendar file
python main.py status             # what's due today, what's next, what's overdue
```

`plan` first asks Claude to break each application into concrete steps, each with a short "how" (for example, "Email your top 3 mentors with one question each", sent before winter break). Steps that wait on other people go first. Then plain code picks every date. Claude never chooses a date, and code always adds the first step (confirm the deadline) and the last two (read it over, submit).

`plan` options:

- `--simple` skips the AI breakdown and uses a basic template (free, works offline). If the AI call fails, `plan` falls back to this on its own.

- `--busy 2026-12-07:2026-12-12` keeps those days free (finals, travel). Use it more than once for more ranges, or give one day like `--busy 2026-12-20`.
- `--skip-weekdays tue,thu` never plans on those weekdays (your heaviest class days).
- `--max-per-day 1` is the most application tasks on one day across **all** programs combined. The program with the earliest deadline gets first pick of the days.
- `--weekend-per-day 3` lets Saturdays and Sundays take more tasks than weekdays, so weekends are heavier. With `--max-per-day`, it's the weekend total across all programs. Example: `--max-per-day 1 --weekend-per-day 3` means 1 task on a weekday and up to 3 on a weekend day.
- `--buffer 3` finishes this many days before the real deadline (default 3).
- `--per-day 1` is the most tasks per program on one day (default 1). If the tasks don't fit, the tool tells you instead of cramming them, and raising this is one way to make them fit.
- `--redo` plans again (for example after adding busy days). `--only NAME` plans just one program.

If a program has no confirmed deadline, `plan` never guesses one. It asks you for your own target date (or Enter to skip), saves it as `target_date`, and keeps it separate from the official deadline, so the calendar never shows it as a "DEADLINE".

To get it into Google Calendar: Settings, then Import & export, then Import, and pick `output/freshhelper.ics`. Importing again after a new `plan` updates the same events instead of making copies.

### When the search misses something

Some applications hide their questions inside a form that web search can't read (for example, a Smartsheet or Google Form). If a summary is missing questions you can see on the real page:

1. Open the application in your browser, press Ctrl+A, then Ctrl+C.
2. Run `notepad form.txt`, paste, and save.
3. Run `python main.py details <part of the name> form.txt`.

Claude rebuilds the summary from your copy, you approve it, and then `python main.py angles --only <name>` proposes angles for the real questions. Stage 3 also warns you ("HEADS UP") when a question asks for something your profile doesn't show yet, like interest in a specific field.

## Project structure

| File | What it does |
|---|---|
| `main.py` | The commands you run. Connects all the pieces. |
| `ai.py` | Every call to Claude lives here. |
| `scheduler.py` | Builds the day-by-day timeline from a deadline and a task list. |
| `storage.py` | Saves and loads applications as JSON files. |
| `calendar_export.py` | Turns a timeline into a `.ics` file for Google Calendar. |
| `prompts/` | The plain-English instructions Claude follows at each stage. |
| `profiles/` | Who you are. The sample is public; your real one stays local. |
| `tests/` | Offline tests with a fake Claude. Run `python -m unittest`. |

## Status

Work in progress. Stages 1 to 4 (summarize, approve, choose an angle, plan) work. Stage 5 (draft) is next.

Stage 4 is plain Python, no AI. The task list comes from what Stage 1 saved: confirm the details, ask for letters first (they take other people's time), prepare each other requirement, then outline, draft, and revise each written question, then a final read and submit.

Stage 3 reads your profile fresh every run, so after you edit it, run `python main.py angles --redo` to get new suggestions. Every profile line an angle cites is checked by code against your profile, and anything that doesn't match word for word is flagged for you to check.

## Limitations

- A "Strong fit" label means you meet the written requirements, not that you will be accepted.
- AI summaries can get details wrong. Always check deadlines against the official page when you approve.
- Some programs restrict AI use in application essays. Check each program's rules before using any draft.
