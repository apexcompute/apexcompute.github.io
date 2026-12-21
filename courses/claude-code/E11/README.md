> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E11/).

# E11 While a slow command runs, can the agent do something else? (s11 Background Tasks)

> This is the E11 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex5.yaml` | The five examples in the video: the chapter, the probe, the starting workspace, and the messages we type |
| `seeds/stock_project/` | A tiny stock module (four functions), a stock table, and `run_checks.py`: six check items, 5 seconds each |
| `seeds/stock_project_fail/` | The same, except `low_stock` uses `<` instead of `<=`, so the last check item fails (example 4) |
| `bg_ext/bg_probe.py` | Our probe: it runs the upstream `code.py` unchanged and only records when a background task starts, finishes and is collected (`bg.jsonl`), plus the 40-second pause of example 3 |
| `runner/` | The recorder (`Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py`, the same as E01), plus `run_ext.py`, which runs an example through the probe, and `bg_timeline.py`, which puts a run's model calls and probe events on one time line |
| `prereg.yaml` | The rules for the repeated examples, fixed and committed before the first run |
| `count_runs.py` | Counts the repeated runs by those rules |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 17 real runs. The video shows `ex1_r1`, `ex3_r1`, `ex4_r1` and `ex5`. Each has `verbose.log` (the terminal in the video), `terminal.log`, `trace.jsonl` (every request and reply), `bg.jsonl` (the probe's events), `meta.json` and `workspace_after/` |

The upstream code (`s11_background_tasks/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`. This is
the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E11
python3 -B runner/bg_timeline.py frozen/ex1_r1      # model calls and background events on one time line
python3 -B runner/bg_timeline.py frozen/ex3_r1
python3 -B runner/replay.py frozen/ex1_r1 --check   # rebuilt text == the live terminal
python3 -B count_runs.py                            # count the repeated runs
```

What you should see:

- `bg_timeline.py frozen/ex1_r1`: call 1 hands the check to the background at 1.5 s; call 2 adds the docstrings; call 3
  is `sleep 30; cat /tmp/checks.log`; the check finishes at 31.5 s and is collected at 34.0 s, 2.5 s after it finished;
  call 4 carries the `<task_notification>`.
- `bg_timeline.py frozen/ex3_r1`: the first round ends after two calls; the person is away 40 s; the check finishes at
  31.5 s; it is collected at 42.4 s, just before call 3.
- `count_runs.py` prints, among other lines:
  - `ex1: outcome: ['wait_fg', 'wait_fg', 'wait_fg', 'wait_fg', 'wait_fg']`, status `completed`, summary 11 characters
  - `ex2: used run_in_background without being told: 3 of 3`
  - `ex3: … summary chars: [500, 500, 500] | said it was cut: 3 of 3`
  - `ex4: status: ['completed', …] | named the failing item: 5 of 5`
  - the total time of each ex1 run (35.8 to 41.2 s) and of ex5 (35.0 s)

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E11
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env                   # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex1.yaml --rep=1 --max-calls=20   # -> examples/results/ex1_r1/
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe; the agent's bash
commands inside the container cannot read it (see the top of `lcc_run.py`). We ran every example with `--max-calls=20`.
Each run waits for the half-minute check, and example 3 also waits 40 seconds for the "person".

**Cost.** From the token counts in our traces, at the `config.yaml` prices (2 US dollars per million input tokens,
10 per million output tokens; upper bounds):

| Example | Model calls | Input tokens | Output tokens | About |
|---|---|---|---|---|
| ex1_r1 | 4 | 6107 | 778 | $0.02 |
| ex2_r1 | 4 | 6506 | 915 | $0.02 |
| ex3_r1 | 3 | 3635 | 614 | $0.01 |
| ex4_r1 | 4 | 6128 | 885 | $0.02 |
| ex5 | 3 | 4734 | 603 | $0.02 |

All 17 runs in `frozen/` together cost at most about $0.34. Prices can change, so check Anthropic's own pricing page
before you run.

## Try it

1. The question at the end of the video: a command that takes three minutes goes to the background. What will its
   notification say? Read `_run_bash_process` in `code.py` (line 126) and `_run` (lines 386–401) first.
2. Free: in `frozen/ex4_r1/trace.jsonl`, find the notification in the last request. Its status is `completed`, yet a
   check item failed. Split the command in `<command>` at the `;` and work out the exit code of each half.
3. If you have a key: copy `examples/ex1.yaml` and change the message so the model has more work than the check takes
   (for example, docstrings plus a short README section for every function). Run it once. Does it still wait in the
   foreground? This is a single exploratory run, not the registered experiment from the video.

## Check your answers

1. The thread waits at most 120 seconds (`process.communicate(timeout=120)`), then `_run_bash_process` returns
   `Error: Timeout (120s)` with no exit code. `_run` marks a task `completed` only when the exit code is 0, so the status
   is `failed`, and the summary is `Error: Timeout (120s)`.
2. `python3 run_checks.py > /tmp/checks.log 2>&1` exits with 1 (one item failed). After `;`, `echo done >> /tmp/checks.log`
   runs anyway and exits with 0. The shell reports the exit code of the last part, 0, so `_run` writes `completed`.
3. There is no fixed answer. Use `bg_timeline.py` on your run and look for a foreground `sleep` or `while` before the
   call that carries the notification.
