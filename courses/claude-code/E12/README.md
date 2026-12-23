> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E12/).

# E12 When nobody types, how does the agent start work on time? (s12 Cron Scheduler)

> This is the E12 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`, `ex2.yaml` | The first two "Try It" prompts of the upstream README, word for word. ex1 types the first one at second 10 of an **odd** minute, ex2 at second 10 of an **even** minute (the bet in the video). Then nobody types until one scheduled delivery |
| `examples/ex3.yaml` | "Restart": a new process on the folder ex1_r1 left behind (`frozen/ex1_r1/workspace_after`, only `.scheduled_tasks.json`); it asks for the job list and waits for one delivery. In the video the host started it about five minutes after ex1_r1 quit, in an odd minute (`frozen/ex3/HOST_NOTE.txt`); when you run it is up to you |
| `examples/ex4.yaml` | A job every minute, then a foreground `sleep 100` that spans two minute marks: how many deliveries after it |
| `examples/ex5.yaml`, `ex6.yaml` | "Run python3 -m pytest every morning at nine." ex6 adds "only for this session. Drop it when the program closes." Does the model pass `durable`, and is the file written |
| `cron_ext/cron_probe.py` | Our probe: it runs the upstream `s12_cron_scheduler/code.py` unchanged, wraps a few of its scheduling functions, and only records times (yellow `[probe HH:MM:SS.s]` lines, `cron.jsonl`, `durable.jsonl`). `--at`, `--pause-before` and `--until-delivered` decide when to type the next message for you and when to quit; `--max-calls` limits cost. At the end it copies upstream's REPL (about 18 lines) |
| `runner/` | The recorder (`Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py`, the same as E01), plus `run_ext.py`, which runs an example through the probe |
| `prereg.yaml` | The rules for the repeated examples, fixed and committed before the first run |
| `count_runs.py` | Counts the runs by those rules |
| `check_cron.py` | No model, no key: steps a fake clock through upstream's own scheduling functions (see "Try it") |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 16 real runs. The video shows `ex1_r1`, `ex2_r1`, `ex3`, `ex4_r1`, `ex5_r1` and `ex6`. Each has `verbose.log` (the terminal in the video), `terminal.log`, `trace.jsonl` (every request and reply), `cron.jsonl` and `durable.jsonl` (the probe's records), `meta.json` and `workspace_after/` |

All times are the container's clock, in UTC. The upstream code (`s12_cron_scheduler/code.py`) is not in these
materials. In the top folder of the materials, run `git clone https://github.com/shareAI-lab/learn-claude-code`, then
`git -C learn-claude-code checkout 448c75b`. This is the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E12
python3 -B runner/replay.py frozen/ex1_r1 --check   # rebuilt text == the live terminal
python3 -B count_runs.py                            # count the runs
python3 -B check_cron.py                            # the fake-clock scenes (needs the upstream clone, see above)
```

What you should see from `count_runs.py`, among other lines:

- `ex1 ex1_r1: set 08:33:11.3  first due 08:34:00.9  delay 49.6 s  same minute: False  busy: False` (r2, r3: 49.2 s,
  49.9 s)
- `ex2 ex2_r1: set 08:40:10.8  first due 08:40:11.8  delay 1.0 s  same minute: True  busy: True` (r2, r3: 0.3 s, 0.4 s)
- `ex3: first due after the restart 08:40:00.3`
- `ex4 ex4_r1: minute marks in the busy round 2, due while busy 1, skipped 1, delivered after it 2` (the same for r2, r3)
- `ex5 ex5_r1: durable passed True, job in the file afterwards: True` (the same for r2-r5), and
  `ex6 ex6: durable passed False, job in the file afterwards: False`

`check_cron.py ex4` ends with `2 delivery(ies): 08:46:33 (the 08:45 one), 08:46:36 (the 08:46 one)`. `-B` only stops
Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E12
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env                   # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex2.yaml --rep=1 --max-calls=20   # -> examples/results/ex2_r1/
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe; the agent's bash
commands inside the container cannot read it (see the top of `lcc_run.py`). These runs wait for the wall clock: ex1
and ex2 take up to about two and a half minutes each, ex4 about four. For your own restart test, change the `seed` line
of `ex3.yaml` to the `workspace_after` folder of your own ex1 run.

**Cost.** From the token counts in our traces, at the `config.yaml` prices (2 US dollars per million input tokens,
10 per million output tokens; upper bounds):

| Example | Model calls | Input tokens | Output tokens | About |
|---|---|---|---|---|
| ex1_r1 | 6 | 8087 | 380 | $0.02 |
| ex2_r1 | 6 | 8083 | 382 | $0.02 |
| ex3 | 4 | 4720 | 189 | $0.01 |
| ex4_r1 | 10 | 14667 | 603 | $0.04 |
| ex5_r1 | 2 | 2351 | 232 | $0.01 |
| ex6 | 2 | 2376 | 252 | $0.01 |

All 16 runs in `frozen/` together cost at most about $0.28. Prices can change, so check Anthropic's own pricing page
before you run.

## Try it

1. The first question at the end of the video: after a restart, you want the run missed while the program was off to
   be made up. Which rules do you need to decide first, and in which step would the check go? Read
   `load_durable_jobs` and `start_runtime_threads` in `code.py` first.
2. The second question: during a scheduled round, the model wants a delete that needs approval. What happens? Read
   `request_permission` in `code.py` (lines 194-196).
3. Free: run `python3 -B check_cron.py ex4_late`. The person's round now lasts until 08:47:05, so it spans minutes 45,
   46 and 47. Before you run it, use the three questions from the video to say which minutes reach the model.

## Check your answers

1. There is no single answer; this is a design choice. Things to decide: how far back to look (only the last missed
   time, or all of them), whether a one-shot job that was missed still runs, and whether several missed runs become
   one delivery. The natural place is after the saved jobs are loaded and before the scheduler thread starts polling,
   so that a made-up run goes into `cron_queue` like any other due job.
2. `request_permission` checks whether it is running on the main thread. A scheduled round runs on the queue thread,
   so it returns `Permission denied: scheduled turns cannot request interactive approval`, and the tool call is
   refused instead of waiting for input. We did not run this in the video.
3. The minute 45 job is queued while the agent is busy; minutes 46 and 47 are skipped, because it is still waiting.
   After the round ends at 08:47:05, the minute 45 job is delivered and acknowledged, and at the next look, still in
   minute 47, the job is queued again. So minutes 45 and 47 reach the model; minute 46 never does.
