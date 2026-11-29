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
  "status": "approved",
  "angle": null,
  "tasks": []
}

In Python, that shape is a dict (like a Java HashMap), and the list of
tasks is a list (like an ArrayList).
"""

import json
import re
from pathlib import Path

DATA_DIR = Path("applications")


def make_id(name):
    """Turn a program name into a safe file name.
    'NIST SURF (Boulder)' becomes 'nist-surf-boulder'."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "program"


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
