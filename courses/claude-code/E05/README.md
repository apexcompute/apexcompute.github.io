> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E05/).

# E05 Why does an agent drift off course partway through? (s05 TodoWrite)

> This is the E05 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex5.yaml` | The examples: chapter, starting workspace, request. ex1 and ex2 give the same four-job request to s05 and s04; ex5 gives a five-step job to s05. ex3 and ex4 (a three-step job for s05 and s04) are extra runs that the video does not show. |
| `seeds/notes_project/` | The small notes folder (ex1, ex2) |
| `seeds/calc_project/` | A calculator module with three functions and its tests; `average` and `largest` are wrong on purpose (ex3–ex5) |
| `runner/` | The recorder (the same as in E01) |
| `count_runs.py` | Counts the repeated runs by the rules we fixed before the first run |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The real runs shown in the video (`verbose.log`, `terminal.log`, `trace.jsonl`, `meta.json`, `workspace_after/`) |

The upstream code (`s04_hooks/code.py`, `s05_todo_write/code.py`) is not in these materials. In the top folder of
the materials, run `git clone https://github.com/shareAI-lab/learn-claude-code`, then
`git -C learn-claude-code checkout 448c75b`. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E05
python3 -B runner/replay.py frozen/ex1             # s05: the plan is printed once, (0/4 completed), and never again
python3 -B runner/replay.py frozen/ex2             # s04: the same request, no plan
python3 -B runner/replay.py frozen/ex5 --check     # the reminder after round 4; check the rebuilt text matches the terminal
python3 -B count_runs.py                           # count the repeated runs
```

What you should see:

- `frozen/ex1`: round 1 has two tool calls, `todo_write` and `bash`. The plan has 4 items and ends `(0/4 completed)`.
  Round 2 does the rest with one bash command. 3 model calls in all.
- `count_runs.py`: ex1 r1–r5 all end with 0 items completed (three plans of 5 items, two of 4), with no reminder,
  3 calls each, all jobs done. ex2 r1–r5: 3 calls each, all jobs done. ex5 r1–r5: one reminder each, sent in call 5;
  the reply right after it calls `todo_write` every time; all end 5/5 with the tests passing.
- In `frozen/ex5/verbose.log`, the reminder is the text block `<reminder>Update your todos.</reminder>` at the end of
  the user message sent in round 5.

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E05
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_example.py examples/ex1.yaml --rep=1                  # results go to examples/results/ex1_r1/
python3 runner/run_example.py examples/ex5.yaml --rep=1 --max-calls=12
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe.
A run stops after 8 model calls (`max_calls` in `config.yaml`); we ran ex3–ex5 with `--max-calls=12`.

**Cost.** At the `config.yaml` prices (2 US dollars per million input tokens, 10 per million output tokens), an ex1
or ex2 run costs about $0.01–0.02 and an ex5 run about $0.05–0.08. All 20 runs in `frozen/` together cost about
$0.56. Prices can change, so check Anthropic's own pricing page before you run.

## Try it

1. The question at the end of the video. The model calls `todo_write` every round, but sends the same old list
   with no status changed. Does the reminder still appear? Look at `code.py` lines 334–335 and 340–344.
2. Free: in `frozen/ex5_r1/verbose.log`, count the `todo_write` calls before and after the reminder. How is this run
   different from `frozen/ex5_r2`?
3. Free: in `frozen/ex1/verbose.log`, find the round that would have needed a `todo_write` for the counter to stay
   at zero. Why did the counter never reach 3 in ex1?

## Check your answers

1. No. `used_todo` is set to true when a tool named `todo_write` runs (lines 334–335), whatever the list says, so the
   counter goes back to zero every round and never reaches 3.
2. ex5_r1 has 6 `todo_write` calls (9 model calls): after the reminder it updated the list after every step.
   ex5_r2 has 3 (7 model calls): round 1, right after the reminder, and with the last step.
3. Round 1 called `todo_write` (counter 0), round 2 did not (counter 1), and round 3 had only text, so the counter did
   not move and the loop ended. It never got past 1.
