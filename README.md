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
python main.py add my_list.txt    # summarize, approve, choose angles, plan, draft
python main.py status             # what's due today, what's next, what's overdue
python main.py export             # write your timeline to a calendar file
```

## Project structure

| File | What it does |
|---|---|
| `main.py` | The commands you run. Connects all the pieces. |
| `ai.py` | Every call to Claude lives here. |
| `scheduler.py` | Builds the day-by-day timeline from a deadline and a task list. |
| `storage.py` | Saves and loads applications as JSON files. |
| `calendar_export.py` | Turns a timeline into a `.ics` file for Google Calendar. |
| `profiles/` | Who you are. The sample is public; your real one stays local. |

## Status

Work in progress. The project skeleton is in place; stages are being built one at a time.

## Limitations

- A "Strong fit" label means you meet the written requirements, not that you will be accepted.
- AI summaries can get details wrong. Always check deadlines against the official page when you approve.
- Some programs restrict AI use in application essays. Check each program's rules before using any draft.
