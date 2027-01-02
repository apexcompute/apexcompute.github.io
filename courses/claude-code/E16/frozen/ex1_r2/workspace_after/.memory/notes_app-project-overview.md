---
name: notes_app project overview
description: Basic facts about the notes_app project and its scripts
type: project
---

notes_app is a small command-line notebook that stores notes in `notes.json`. Commands: `notes.py add "title" "body"` adds a note; `notes.py list` prints every title. Other scripts: `run_tests.py` runs the tests (about 25 seconds); `check.py` looks for empty titles in `notes.json`; `build.py` packs the app into `dist/` (about 45 seconds).
