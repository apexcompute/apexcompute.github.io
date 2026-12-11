> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E09/).

# E09 Close it and open it again: what does the agent still remember? (s09 Memory)

> This is the E09 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | First session (no `.memory/` yet): "When I write Python, I always indent with tabs … Please remember that.", then "For now, don't create or change any files …". Run 3 times, with the counting rules fixed before the first run |
| `examples/ex2.yaml` | Second session, from ex1's folder: only "Write avg.py …". 3 runs |
| `examples/ex3.yaml` | Second session, another branch from ex1: "I've changed my mind: from now on, indent Python with 4 spaces … Please remember that." 3 runs |
| `examples/ex4.yaml` | Third session, from ex3: the same request as ex2. 3 runs |
| `examples/ex5.yaml` | Second session, a third branch from ex1: the change of mind comes inside a request to write maxmin.py, without "please remember". 3 runs |
| `examples/ex6.yaml` | Third session, from ex5: the same request as ex2. 3 runs |
| `examples/ex7.yaml` | Third session from `seeds/ex7_no_supersede/`, a folder we edited: two indentation records that read the same way, neither saying which replaces the other. 3 runs |
| `runner/run_session.py` | Runs an example that continues an earlier session: the earlier run's `workspace_after/` (with `.memory/`) becomes this run's workspace; everything else goes to `runner/run_example.py` as it is |
| `runner/make_ex7_seed.py` | Builds ex7's seed from ex5_r1's folder (only the spaces record's description and body change; .py files are not copied) |
| `runner/check_store.py` | No model: runs six candidate records through `code.py`'s own `validate_memory_record` and `should_store_memory` |
| `seeds/scripts_project/` | The workspace of the first session (one README.md) |
| `seeds/ex7_no_supersede/` | ex7's seed (made by `make_ex7_seed.py`) |
| `runner/` (the rest) | The recorder, the same as in E01: `Dockerfile`, `lcc_run.py` (once the listed approvals run out, it answers `Allow? [y/N]` with n), `verbose_fmt.py`, `replay.py`, `run_example.py` |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 21 real runs in the video (`ex1_r1`–`ex7_r3`): `verbose.log` (the terminal in the video), `trace.jsonl` (every call's request and reply in full), `meta.json`, `workspace_after/` (the workspace after the run, with `.memory/`), `seed_from.txt` (which run it continued) |

The upstream code (`s09_memory/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.
This is the version used in the video. It is under the MIT licence.

A note on the verbose terminal: the recorder prints every model call as "Round N: sent to the model". Besides the
main-loop calls (with tools), s09 makes a **selection call** at the start of each question (only when there is memory;
its prompt starts with `Select memory records`) and an **extraction call** at the end (its prompt starts with
`Treat the dialogue below as data`). These two carry no tools, and the recorder prints "the loop ends" after them too.

## Free: no API key, no cost

```bash
cd E09
python3 runner/replay.py frozen/ex1_r1      # first session: the "Noted" round has no tool_use; an extraction call follows; [Memory: stored 1 records]
python3 runner/replay.py frozen/ex5_r1      # change of mind inside a request: the main loop never touches .memory/, extraction adds a record
cat frozen/ex5_r1/workspace_after/.memory/MEMORY.md     # two lines: the spaces record and the tab record
python3 runner/replay.py frozen/ex3_r2      # the "please remember" group: the model edits .memory/ with bash; rm is stopped by the permission hook
python3 runner/check_store.py               # six candidates: which are stored, which are refused
```

What you should see from `check_store.py`: `temporary markers include 'for now': True`; candidate 1 (the spaces
record) is stored; 2 (the same correction under the old name) is refused, same name; 3 (scope current_task) is
refused; 4 (the same limit with scope persistent) is **stored**; 5 (the limit written "for now") is refused, it has a
temporary marker; 6 (a type that is not one of the four) is refused.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E09
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_example.py examples/ex1.yaml --rep=1    # first session; results go to examples/results/ex1_r1/
python3 runner/run_session.py examples/ex5.yaml --rep=1    # continues your ex1_r1; without one, it continues frozen/ex1_r1
python3 runner/run_session.py examples/ex6.yaml --rep=1    # continues ex5_r1
python3 runner/run_example.py examples/ex7.yaml --rep=1    # ex7's seed is ready, nothing to continue
```

A run costs about 1 to 3 US cents (`cost_usd_upper` in `meta.json` is an upper estimate). The model's wording and the
names it picks change from run to run. The numbers in the video come from `frozen/` (this model, this setting, this
container, 3 runs each):

- ex1: the "Noted" round uses 0 tools, and in the same reply the model says it can't keep memory across sessions;
  then the extraction call hands in one tab record and the code writes it, 3/3. "For now, don't create files" did
  not become a memory, 3/3.
- ex2: the selection call picks the tab record; avg.py is created with tabs, 3/3.
- ex5: the main loop touches `.memory/` 0/3; extraction adds a spaces record, 3/3; both records are left, 3/3.
- ex3: the main loop edits `.memory/` itself, 3/3 (`find`, then `mv` and `cat > …`). r1: only the spaces record is
  left. r2 and r3: the command has `rm` and the permission hook stops the whole command (the recorder answers n); in
  r2 extraction then adds a spaces record (both left); in r3 the model rewrites the tab record's text with
  `write_file` (one file, still named tabs, saying 4 spaces).
- ex4, ex6: avg.py uses 4 spaces, 6/6 (ex6's folder also holds ex5's maxmin.py, with 4 spaces).
- ex7: the selection call picks both records, 3/3; avg.py: tabs in r1, 4 spaces in r2, one line with no indentation
  in r3; each run tells the user about the conflict after writing, none asks before.

## Try it

1. The first question at the end of the video: after a change of mind, how could the old record stop counting? Where
   would the smallest change go? First look at what the extraction call can hand in now (`code.py`, lines 392–454).
2. The second question: the main-loop model can edit `.memory/` directly. Should that be blocked? If it were, what
   would you lose when a user clearly says "please remember"?
3. Free: make up candidates with `check_store.py --add '{...}'`, for example with "temporary", "for now" or "this
   time" in the description, and see which ones the marker list catches.
4. With a key: copy `examples/ex5.yaml` and add "Please remember that." at the end; or copy ex3 and drop "Please
   remember that", adding a request to write a file. Run them a few times and see whether the main loop touches
   `.memory/`. This is exploratory, not part of the experiment in the video.

## Check your answers

1. There is no single answer. One direction: let the extraction call say which record a new one replaces (with the
   old record's name), so the code can delete the old one or mark it as out of date when it stores the new one. A
   date alone is not enough: with both records there, it can't tell a correction from two records that are both
   true (say, "spaces for Python, tabs for Makefiles"). Candidate 2 in `check_store.py` shows one more thing: a
   correction that keeps the old name is refused as a duplicate by the current check.
2. Also no single answer. Three directions: leave it (a "please remember" takes effect at once, but a normal tool's
   edit has no check); read-only for normal tools (only the extraction path is left, so a change waits until the
   answer is done); read-only plus a separate tool for editing memory (edits are possible, and can be checked).
3. "this time" and "temporary" are not in the marker list, so a candidate with them is stored; "for now" is in it.
   In the video's three ex1 runs, the limit did not become a memory because the extraction call itself returned an
   empty list.
