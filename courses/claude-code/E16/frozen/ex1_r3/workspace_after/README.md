# notes_app

A tiny command-line notebook. Notes live in `notes.json` as a list of
`{"title": ..., "body": ...}` objects.

- `python3 notes.py add "title" "body"` adds a note.
- `python3 notes.py list` prints every title.
- `python3 run_tests.py` runs the tests (slow: about 25 seconds).
- `python3 check.py` checks `notes.json` for empty titles.
- `python3 build.py` packs the app into `dist/` (slow: about 45 seconds).
