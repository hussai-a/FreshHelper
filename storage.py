"""
Saves and loads applications. Each application is one JSON file in the
applications/ folder (which never gets uploaded to GitHub).

One application looks like this:

{
  "id": "nist-surf-boulder",
  "name": "NIST SURF (Boulder)",
  "deadline": "2027-01-26",
  "fit": "Strong fit",
  "fit_reason": "Open to first-years; no prior research required.",
  "angle": "Building HeatHaven: learning by testing and measuring",
  "tasks": [
    {"title": "Update resume", "date": "2027-01-10", "done": false}
  ]
}

In Python, that shape is a dict (like a Java HashMap), and the list of
tasks is a list (like an ArrayList).
"""

import json
from pathlib import Path

DATA_DIR = Path("applications")


def save_application(app):
    """Write one application to applications/<id>.json and return the path."""
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / f"{app['id']}.json"
    path.write_text(json.dumps(app, indent=2), encoding="utf-8")
    return path


def load_all():
    """Return every saved application as a list of dicts."""
    if not DATA_DIR.exists():
        return []
    return [json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(DATA_DIR.glob("*.json"))]
