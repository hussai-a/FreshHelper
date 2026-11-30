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
python main.py status             # what's due today, what's next, what's overdue
python main.py export             # write your timeline to a calendar file
```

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

Work in progress. Stages 1 to 3 (summarize, approve, choose an angle) work. Stages 4 and 5 (plan, draft) are next.

Stage 3 reads your profile fresh every run, so after you edit it, run `python main.py angles --redo` to get new suggestions. Every profile line an angle cites is checked by code against your profile, and anything that doesn't match word for word is flagged for you to check.

## Limitations

- A "Strong fit" label means you meet the written requirements, not that you will be accepted.
- AI summaries can get details wrong. Always check deadlines against the official page when you approve.
- Some programs restrict AI use in application essays. Check each program's rules before using any draft.
