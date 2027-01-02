# check_turns output

`harness_ext/check_turns.py` calls no model and has no network (`docker run --network none`). It runs in a copy of
`seeds/notes_app`, with upstream `s15_integrated_harness/code.py` (448c75b) and `s09_memory/code.py` mounted read-only
under `/course/`. Command:

    docker run --rm --network none --hostname lcc --dns-search . --user 1000:1000 \
      -v <fork>/s15_integrated_harness:/course/s15_integrated_harness:ro -v <fork>/s09_memory:/course/s09_memory:ro \
      -v <the folder above this one>/harness_ext:/course/ext:ro -v <seed copy>:/workspace \
      --entrypoint python3 lcc-course-en:v0.1 /course/ext/check_turns.py

Result in `output.txt`: 18/18 passed (2026-11-18). It does not load `drop_block.py` (no model calls, so no thinking blocks).
