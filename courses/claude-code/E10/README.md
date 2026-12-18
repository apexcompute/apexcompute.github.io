> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E10/).

# E10 Why write the plan to disk? (s10 Task System)

> This is the E10 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex6.yaml` | The six examples in the video: the chapter, the starting workspace, and the message we type |
| `seeds/wordcount_project/` | The starting workspace: a README for a word-counting tool and a three-line `sample.txt`, no code |
| `runner/` | The recorder (`Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py`, the same as E01), plus `run_session.py`, which starts a new run from the folder an earlier run left behind ("close it and open it again"), and `check_tasks.py` (below) |
| `prereg.yaml` | The rules for the repeated examples, fixed and committed before the first run |
| `count_runs.py` | Counts the repeated runs by those rules |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 22 real runs. The video shows `ex1_r1` → `ex2_r1`, `ex5_r1`, `ex6`, and `ex3_r1` → `ex4_r1`. Each has `verbose.log` (the terminal in the video), `terminal.log` (the same text, printed live), `trace.jsonl` (every request and reply in full), `meta.json` (tokens, time, an estimated cost), `workspace_after/` (the folder when the run ended, with `.tasks/`), and for a second session `seed_from.txt` (which run it continued) |

The upstream code (`s10_task_system/code.py`, and `s05_todo_write/code.py` for ex3 and ex4) is not in these
materials. In the top folder of the materials, run `git clone https://github.com/shareAI-lab/learn-claude-code`,
then `git -C learn-claude-code checkout 448c75b`. This is the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E10
python3 -B runner/check_tasks.py                    # s10's own task code, no model: build, claim, complete
python3 -B runner/replay.py frozen/ex1_r1           # the terminal of example 1, rebuilt from the trace
python3 -B runner/replay.py frozen/ex5_r1 --check   # rebuilt text == the live terminal
python3 -B count_runs.py                            # count the repeated runs
cat frozen/ex1_r1/workspace_after/.tasks/*.json     # the four task files the first run wrote
```

What you should see:

- `check_tasks.py` creates four tasks, adds the two edges, and lists them sorted by file name. Claiming the tests
  task returns `Blocked by: [...]`. Completing count_words prints no `Unblocked` line. Completing top_n prints
  `Unblocked: Write main command-line entry point`. main's file still lists both prerequisites in `blockedBy`.
  The IDs are random, so they are different every time.
- `replay.py frozen/ex1_r1` prints three rounds: four `create_task` in round 1, two `update_task` in round 2, a table
  in round 3. `--check` prints `replay: OK, … rebuilt text equals terminal.log`.
- `count_runs.py` prints, among other lines:
  - `ex1: reply 1 has 4 create_task and 0 update_task: 5 of 5`
  - `ex2: first tool is list_tasks: 5 of 5 | names count_words and top_n: 5 of 5 | .tasks unchanged: 5 of 5`
  - `ex4: first tool: ['bash', 'bash', 'bash'] | names count_words and top_n: 0 of 3`
  - `ex5: route: ['prereqs_first', …]` five times, and `main's code written before main was claimed: 5 of 5`
- With Docker and the course image, `count_runs.py --tests` also re-runs the tests ex5 wrote, inside the container
  with no network: `3 of 5`. `ex5_r1` and `ex5_r2` wrote pytest-style test functions, which `python3 -m unittest`
  does not find. ex5_r1 installed pytest by itself and saw `7 passed` (`messages[14]` of the last request in its `trace.jsonl`).

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E10
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env                  # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_session.py examples/ex1.yaml --rep=1      # first session -> examples/results/ex1_r1/
python3 runner/run_session.py examples/ex2.yaml --rep=1      # a new process in the folder ex1_r1 left behind
python3 runner/run_session.py examples/ex5.yaml --rep=1 --max-calls=20
python3 -B count_runs.py examples/results                    # count your own runs
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe; the agent's bash
commands inside the container cannot read it (see the top of `lcc_run.py`). A run stops after 8 model calls
(`max_calls` in `config.yaml`); ex5 needs about 10, so pass `--max-calls=20`, as we did. If `results/ex1_r1` is not
there, `run_session.py` continues `frozen/ex1_r1` instead, the run in the video.

**Cost.** From the token counts in our traces, at the `config.yaml` prices (2 US dollars per million input tokens,
10 per million output tokens; cache reads counted at full price, so these are upper bounds):

| Example | Model calls | Input tokens | Output tokens | About |
|---|---|---|---|---|
| ex1_r1 | 3 | 6129 | 798 | $0.02 |
| ex2_r1 | 2 | 3024 | 240 | $0.01 |
| ex3_r1 | 2 | 2624 | 411 | $0.01 |
| ex4_r1 | 3 | 4120 | 679 | $0.02 |
| ex5_r1 | 9 | 30291 | 2261 | $0.08 |
| ex6 | 3 | 4733 | 288 | $0.01 |

All 22 runs in `frozen/` together cost at most about $0.65. Prices can change, so check Anthropic's own pricing page
before you run. The model's answers change a little from run to run; the numbers in the video come from `frozen/`.

## Try it

1. The two questions at the end of the video. The tests already wait for main; ask main to wait for the tests. What
   does `update_task` return? Then add a dependency to a task that is already completed. Read lines 152–170 of
   `code.py` first, then check with `python3 -B runner/check_tasks.py --quiz`.
2. If you have a key: copy `examples/ex5.yaml` and change the message to "Only write the tests. Don't touch anything
   else." Run it once with `run_session.py` (`--max-calls=20`). Does it still do the three jobs in front first? This
   is a single exploratory run, not the registered experiment from the video.
3. Free: open `frozen/ex5_r1/verbose.log` at line 105. In what order do the four tool calls of round 4 run, and
   which one writes `main`? Compare with line 571 of `code.py`.

## Check your answers

1. `Error: Dependency cycle detected: <main's ID> -> <the tests' ID>` (lines 165–170). The second one:
   `Error: Task <ID> dependencies can only be updated while pending and unowned` (lines 153–157).
2. There is no fixed answer. Look at the order of `claim_task`, `write_file` and `complete_task` in your
   `verbose.log`.
3. In the order they appear in the reply (`for block in tool_calls`, line 571): `write_file` first, so the file with
   `def main` (line 15 of `workspace_after/wordcount.py`) exists before `count_words` and `top_n` are completed, and
   before main is claimed.
