> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E13/).

# E13 How do several agents talk to each other? (s13 Agent Teams, part 1)

> This is the E13 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | Two small, separate jobs; "if it makes sense, give them to two teammates". Then "Go ahead." after 6 quiet seconds |
| `examples/ex2.yaml` | A 40-second check plus a small function; a third message, typed 12 s after the first teammate starts, asks the Lead to pass a note to the teammate doing the check |
| `examples/ex3.yaml` | One teammate that must send a plan for the Lead's approval before changing `prices.py` |
| `seeds/shop_tools/` | Two tiny modules (`prices.py`, `inventory.py`) and `slow_check.py`, a check that takes about 40 seconds |
| `team_ext/team_probe.py` | Our probe: it runs the upstream `s13_agent_teams/code.py` unchanged, records mailbox writes and reads, commands, spawns and protocol matches (`team.jsonl`), and replaces the half of the main loop that waits for the keyboard with a person who types by rules |
| `team_ext/check_protocol.py` | No model: tries the shutdown protocol and the plan gate with upstream's own functions |
| `runner/` | The recorder (`Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py`, the same as E01), plus `run_ext.py`, which runs an example through the probe |
| `prereg.yaml` | The rules for the repeated examples, fixed and committed before the first run (with one later note, see the end of the file) |
| `count_runs.py` | Counts the runs by those rules |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | 7 of the 9 real runs (see below) and `check_protocol/output.txt`. The video shows `ex1_r1`, `ex2_r1` and `ex3_r2`. Each run has `verbose.log`, `terminal.log`, `trace.jsonl` (every request and reply, Lead and teammates), `team.jsonl` (the probe's records), `meta.json`, `REPLAY_NOTE.txt` and `workspace_after/` |

Two notes on `frozen/`:

- Several agents print to one terminal at the same time, so `replay.py` cannot rebuild these runs from `trace.jsonl`;
  `verbose.log` is a copy of the live `terminal.log` (`REPLAY_NOTE.txt`).
- In `ex3_r1` and `ex3_r3` the Lead answered in Chinese, although the request, the system prompt and every message we
  sent were in English. They count like the others in the video (the language is not one of the counted things), but
  this English package leaves those two runs out, so `count_runs.py` here counts one `ex3` run. All three agreed on
  every counted thing: plan sent first, silent while waiting, the same request_id, nothing blocked, and the third
  message never typed.

The upstream code (`s13_agent_teams/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`. This is
the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E13
python3 -B count_runs.py                            # count the runs
cat frozen/check_protocol/output.txt                # the protocol check, as run in the course container
S13_CODE=../learn-claude-code/s13_agent_teams/code.py python3 -B team_ext/check_protocol.py   # run it yourself
```

`check_protocol.py` needs `anthropic` and `python-dotenv` installed (as in the course container); it calls no model.

What you should see from `count_runs.py`:

- `ex1 ex1_r1: proposed first True, Lead calls while teammates work 0, result then idle True, wakes 3 [2, 3, 1]` (the
  same for r2, r3)
- `ex2 ex2_r1: written during the command True, read next_call, waited 26.7 s of a 39.0 s command, title line True`
  (r2, r3: 27.3 s, 26.6 s)
- `ex3 ex3_r2: first tool read_file, changed before approval False, silent while waiting True, same request_id True, blocked 0, 3rd message typed False`

`check_protocol.py` ends with `16/16 as expected`. `-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E13
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env                   # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex2.yaml --rep=1 --max-calls=40   # -> examples/results/ex2_r1/
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe; the agent's bash
commands inside the container cannot read it (see the top of `lcc_run.py`). `--max-calls` counts the Lead's and the
teammates' calls together.

**Cost.** From the token counts in our traces, at the `config.yaml` prices (2 US dollars per million input tokens,
10 per million output tokens; upper bounds):

| Example | Model calls (all agents) | Input tokens | Output tokens | About |
|---|---|---|---|---|
| ex1_r1 | 15 | 43004 | 2262 | $0.11 |
| ex2_r1 | 18 | 57079 | 2409 | $0.14 |
| ex3_r2 | 14 | 41880 | 2068 | $0.10 |

All 9 runs together (including the two left out) cost at most about $1.07. Prices can change, so check Anthropic's own pricing page
before you run.

## Try it

1. The question at the end of the video: in example 2, say the command runs for 10 minutes. The Lead's note then waits
   until the command ends. What would you change so that the teammate sees it sooner, and what new problems come with
   each change?
2. Free: in `frozen/ex1_r1/team.jsonl`, find the three `wake` records and the `send` records just before each. Which
   messages were written while the Lead was in the middle of a round?
3. If you have a key: copy `examples/ex2.yaml`, change the third message's timing to `--mid=3:30`, and run it once.
   How long does the note wait now? This is a single exploratory run, not the registered experiment from the video.

## Check your answers

1. There is no single answer. Shorter commands give more mailbox reads, but the work must be split. Running the
   command in the background and sending an event when it ends frees the teammate, but Chapter 13 has no background
   tasks, and you must decide what happens to half-done work. Letting a tool check the mailbox while it runs means a
   running command must be stoppable, and you must decide whether it can be cancelled, and whether something could
   run twice.
2. The second wake carries a `shutdown_response` and the other teammate's `result` and `idle_notification`; all three
   were written while the Lead's call after the first wake was still running, and were read only when that whole round
   was over.
3. The wait is roughly the time left on the command when the note is written. With `--mid=3:30` the note is written
   about 30 seconds after the first teammate starts, so with a 39-second command expect a wait of several seconds. If the
   note arrives after the command has ended, the teammate may already be idle, and the note wakes it at once.
