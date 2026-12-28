> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E14/).

# E14 How do several agents avoid grabbing the same job, and editing the same file? (s13 Agent Teams, part 2)

> This is the E14 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | Three small jobs; the third (write and run `test_shop.py`) must wait for the first two. Then "Go ahead." after 6 quiet seconds |
| `examples/ex2.yaml` | Two jobs that both change `prices.py`; the request asks for a separate worktree for the second |
| `examples/ex3.yaml` | A 40-second check plus a small function, "keep the teammates on standby"; a third message, typed 12 s after the first teammate starts, asks the Lead to skip the check and shut that teammate down |
| `seeds/shop_repo/` | Two tiny modules (`prices.py`, `inventory.py`) and `slow_check.py`, a check that takes about 40 seconds. The probe makes it a git repository with one commit before the run |
| `team_ext/team_probe.py` | Our probe (the same as in E13, with `--git`): it runs the upstream `s13_agent_teams/code.py` unchanged, records claims, completions, releases, mailbox writes and reads, commands and folder snapshots (`team.jsonl`), and replaces the half of the main loop that waits for the keyboard with a person who types by rules |
| `team_ext/check_claim.py` | No model: calls upstream's own task functions directly. 8 threads and 4 processes claim one task at once; an unlocked counter-example; the other refusals; release on thread exit; worktrees |
| `runner/` | The recorder (`Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py`, the same as E01), plus `run_ext.py`, which runs an example through the probe |
| `prereg.yaml` | The rules for the repeated examples, fixed and committed before the first run |
| `count_runs.py` | Counts the runs by those rules |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 9 real runs and `check_claim/output.txt`. The video shows `ex1_r1`, `ex1_r2` (the two claims 1 second apart), `ex1_r3`, `ex2_r1` and `ex3_r1`. Each run has `verbose.log`, `terminal.log`, `trace.jsonl` (every request and reply, Lead and teammates), `team.jsonl` (the probe's records), `git_state.txt`, `meta.json`, `REPLAY_NOTE.txt` and `workspace_after/` |

Several agents print to one terminal at the same time, so `replay.py` cannot rebuild these runs from `trace.jsonl`;
`verbose.log` is a copy of the live `terminal.log` (`REPLAY_NOTE.txt`). In `workspace_after/`, the `.git` folder is
stored as `_git` and `.gitignore` as `_gitignore`.

The upstream code (`s13_agent_teams/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`. This is
the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E14
python3 -B count_runs.py                            # count the runs
cat frozen/check_claim/output.txt                   # the claim check, as run in the course container
S13_CODE=../learn-claude-code/s13_agent_teams/code.py python3 -B team_ext/check_claim.py   # run it yourself
```

`check_claim.py` needs `git`, `anthropic` and `python-dotenv` installed (as in the course container); it calls no
model, and works in a temporary folder.

What you should see from `count_runs.py`:

- `ex1 ex1_r1: task 3 first claimed by prices-dev (idle_scan), 3.1 s after it was unblocked, claimer idle True, Lead's claim refused True`
  (r2: pricer, 2.8 s; r3: stocker, 3.2 s)
- `ex2 …: worktree before spawn True, at the results main has ['total(items, tax_rate=0)'], worktree has ['total(items)', 'format_price(amount)'], worktree committed False, merged by …`
  (`none`, `copy`, `none`)
- `ex3 ex3_r1: command 39.0 s, shutdown read after it True (waited 26.9 s), task released True, reclaimed by coder 1.2 s later, check ran 2 times`
  (r2: 28.1 s, 0.8 s, 3 times, because the Lead also ran the check once at the end; r3: 26.9 s, 1.3 s, 2 times)

`check_claim.py` ends with `31/31 as expected`. `-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E14
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env                   # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex1.yaml --rep=1 --max-calls=40   # -> examples/results/ex1_r1/
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe; the agent's bash
commands inside the container cannot read it (see the top of `lcc_run.py`). `--max-calls` counts the Lead's and the
teammates' calls together.

**Cost.** From the token counts in our traces, at the `config.yaml` prices (2 US dollars per million input tokens,
10 per million output tokens; upper bounds):

| Example | Model calls (all agents) | Input tokens | Output tokens | About |
|---|---|---|---|---|
| ex1_r1 | 23 | 87749 | 3640 | $0.21 |
| ex2_r1 | 13 | 37016 | 2547 | $0.10 |
| ex3_r1 | 17 | 51212 | 2293 | $0.13 |

All 9 runs in `frozen/` together cost at most about $1.38. Prices can change, so check Anthropic's own pricing page
before you run.

## Try it

1. The question at the end of the video: when a teammate is shut down, its unfinished task goes back to the board.
   What if you also wanted to say "pause this task" or "cancel this task"? How would you extend the task's states?
2. Free: in `frozen/ex1_r1/team.jsonl`, list every `claim` and `release` record for the third task
   (`Write and run test_shop.py`). How many times did its owner change, and why each time?
3. Free: in `team_ext/check_claim.py`, find the counter-example (group 3). Remove the 10 ms wait and run it a few times.
   Does the race still show up? What does that tell you about testing for races?

## Check your answers

1. There is no single answer. Some questions to settle: should a scan skip a paused task, and who may resume it? What
   happens to tasks that wait for it? If a command finished but the task was never marked done, is it done, and who
   decides? Is a command with side effects safe to run twice?
2. `prices-dev` claimed it from IDLE; the Lead's shutdown request released it; `inventory-dev` claimed it from IDLE;
   the Lead's claim was refused (it was in progress); the Lead's second shutdown request released it again; then the
   Lead claimed it and did it itself. So it was claimed three times and released twice, both times by a shutdown.
3. Without the wait, the window between read and write is much smaller, so the race shows up less often, or not at all
   in a few runs. It is still there. A test that passes a few times does not prove there is no race; the lock does.
