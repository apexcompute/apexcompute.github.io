> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E08/).

# E08 When the context fills up, what goes first? (s08 Context Compact)

> This is the E08 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | Two versions of one handbook, v1 and v2 (about 27,000 characters each, a little over the 50,000 limit together), read at once; which rules did v2 change? Run 5 times, with the counting rules fixed before the first run |
| `examples/ex2.yaml` | Six station logs (about 10,000 characters each), read one at a time; then a question about a detail in ch2.md |
| `examples/ex3.yaml` | After reading two logs, the model is asked to call the compact tool; then a question about a detail |
| `examples/ex4.yaml` | One log of about 240,000 characters, read at once; how many ERROR lines? |
| `seeds/` | The three workspaces `handbook_project/`, `chapters_project/`, `logs_project/`, made by `make_seeds.py` from fixed random seeds |
| `make_seeds.py` | Builds `seeds/` again (move the old one away first); prints each file's size and the number of ERROR lines in `server.log` |
| `runner/compact_probe.py` | The probe. Upstream `s08_context_compact/code.py` is not changed; the probe wraps `prepare` and each step, prints one `[probe] …` line with the character count before and after, and writes `probe.jsonl`. `--max-calls=N` stops after N model calls |
| `runner/simulate.py` | No model, no key: feeds made-up message lists to upstream `prepare`, five scenarios (`two_big`, `one_by_one`, `huge_one`, `many_small`, `long_text`); `--keep-recent=N` changes how many recent seen results are kept |
| `runner/run_ext.py` | Runs an example with the probe around the upstream code |
| `runner/` (the rest) | The recorder, the same as in E01: `Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py` |
| `count_compact.py` | No model: one line per run, with the exit code, model calls, how often each step changed something, `[auto compact]` lines, compact tool calls, saved copies read back, and where the API refused a request; for the handbook runs also "both full copies in one request?" and "all three rules named?" |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 8 runs in the video and the simulation: `ex1_r1`–`ex1_r5`, `ex2`, `ex3`, `ex4`, `sim/simulate.txt` (and `sim/simulate_keep5.txt`, the answer to the exercise). Each run folder has `verbose.log` (the terminal in the video), `trace.jsonl` (every request and reply in full), `probe.jsonl`, `meta.json` (tokens, time, cost estimate) and `workspace_after/` (the workspace after the run, with `.task_outputs/` and `.transcripts/`) |

The upstream code (`s08_context_compact/code.py`) is not in these materials. In the top folder of the
materials, run `git clone https://github.com/shareAI-lab/learn-claude-code`, then
`git -C learn-claude-code checkout 448c75b`. This is the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E08
python3 -B runner/replay.py frozen/ex1_r1        # the handbook run 1 in the video (lines 42-47: fit_tool_results replaces v1)
python3 -B count_compact.py                      # one line per run in frozen/
docker build -t lcc-course-en:v0.1 runner/
docker run --rm --network none --entrypoint python3 \
  -e S08_CODE=/course/s08_context_compact/code.py \
  -v "$PWD/../learn-claude-code/s08_context_compact:/course/s08_context_compact:ro" \
  -v "$PWD/runner:/course/ext:ro" -v "$PWD/seeds:/course/seeds:ro" \
  lcc-course-en:v0.1 -B /course/ext/simulate.py /course/seeds
```

The last command runs the simulation in the course container, with no network and no key. If `anthropic` is
installed on your computer, `S08_CODE=../learn-claude-code/s08_context_compact/code.py python3 -B runner/simulate.py seeds`
works too.

What you should see:

- `count_compact.py`: `ex1_r1` to `ex1_r4` have `"exit": 1` and `"refused_at_call": 3` (the API error starts
  `BadRequestError: Error code: 400`); `ex1_r5` has `"exit": 0`, `"all_three": true`; all five have
  `"both_full_ever": false` and `"auto_compact": 0`. `ex2` has `micro_compact` 2 times; `ex3` has
  `"compact_tool": 2` and `compact_history` 2 times; `ex4` has `tool_result_budget` 1 time.
- The simulation: `two_big` goes `54,915 → 28,854` (fit replaces 1 result); in `one_by_one`, prepare #7 and #8
  each replace 1 result with a path line; `huge_one` goes `244,254 → 2,483`; `many_small` says
  `messages 51 → 30`; in `long_text` the first three steps show `(no change)`, then `[auto compact]` and
  `57,348 → 272`. The simulation's assistant messages are plain dicts, so its counts are a little lower than in a
  real run (upstream stores SDK objects there).

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E08
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex4.yaml        # results go to examples/results/ex4/
python3 runner/run_ext.py examples/ex1.yaml --rep=1
python3 -B count_compact.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe.
In these examples the context grows to about 50,000 characters, so a run costs from about 1 to about 25 US cents
(estimates from `meta.json`: ex4 $0.013, ex2 $0.23, ex3 $0.08, each ex1 run about $0.03). The model's answers change
from run to run. The numbers in the video come from `frozen/`:

- ex4: prepare #2 gets 244,385 characters; after `tool_result_budget` persists the read, 2,624. The model counts 68
  with `grep -c ' ERROR '` on the original file.
- ex2: each log adds about 10,000 characters; before calls 6 and 7, `micro_compact` replaces the oldest seen log with
  `[Earlier tool result saved at …]`. Asked about ch2, the model checks the original file with grep and answers 47.
- ex1: prepare #2 gets 55,248 characters; `micro_compact` does nothing (no result has been seen yet) and
  `fit_tool_results` replaces v1 with a 1,000-character preview. In 4 of the 5 runs the model reads the saved v1
  back; prepare #3 then replaces v2, which comes before a thinking block in messages, and the API refuses call 3
  (`Invalid signature in thinking block … bound to a different conversation`). The program stops with exit code 1.
  In the fifth run the model runs `diff` at once and names R007, R118 and R231. No request carries both full copies.
- ex3: after the compact tool call, the `[Compacted]` message's `Current user request` is still "Please call the
  compact tool…", and the model calls it once more; after the second summary it stops. Asked about ch2, it checks the
  file with grep and answers 47.

## Try it

1. The question at the end of the video: in example 2, before call 6, the first log was replaced by a path. If the
   number of recent seen results that are kept goes from 3 to 5, does `micro_compact` still replace anything in that
   call? How does messages, at a little over 51,000, get back under the limit? Read lines 421-465 of
   `s08_context_compact/code.py` first.
2. Free: check question 1 with the simulation, `simulate.py … one_by_one --keep-recent=5` (in the container, add the
   last two words after `/course/seeds` in the command above).
3. With a key: save a copy of `examples/ex1.yaml` without "Use read_file", run it once, and see which tool it uses to
   read the two handbooks. This is an exploratory run, not part of the experiment in the video.

## Check your answers

1. No. At that point only 4 logs have been seen (the fifth has not been seen by the model yet), and keeping the 5 most
   recent leaves none to replace. Messages is still over 50,000, so `fit_tool_results`, which does not look at whether
   a result was seen, replaces the biggest results with 1,000-character previews plus paths until it is under 40,000.
2. In the simulation (`frozen/sim/simulate_keep5.txt`), prepare #6 of `one_by_one` shows
   `③ micro_compact: … (no change)` and `fit_tool_results: 50,419 → 33,064 chars (2 replaced by preview + path)`.
3. There is no fixed answer; look at your run's line in `count_compact.py examples/results` and at the `tool_use` in
   the first reply in its `verbose.log`.
