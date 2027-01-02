---
name: notes_app project overview and commands
description: What notes_app is, how it stores data, and the main commands, as described
  in README.md
type: project
---

notes_app is a small command-line notebook. Notes are stored in `notes.json` as a list of {"title", "body"} objects. Commands: `python3 notes.py add "title" "body"` adds a note; `python3 notes.py list` prints every title; `python3 run_tests.py` runs the tests (about 25 seconds); `python3 check.py` checks `notes.json` for empty titles; `python3 build.py` packs the app into `dist/` (about 45 seconds).
