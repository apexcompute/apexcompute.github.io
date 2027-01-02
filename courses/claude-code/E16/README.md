> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E16/).

# E16 What do all these mechanisms look like in one loop? (s15 Integrated Harness)

> This is the E16 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | One line, three jobs: "Run the tests in the background (python3 run_tests.py). While they run, read README.md and tell me what this project does. Also, in 2 minutes, run python3 check.py and tell me the result." The line is typed at second 5 of some minute, so the scheduled job comes due about 2 minutes later, while nobody types. Pre-registered, 3 runs |
| `examples/ex2.yaml` | The same first line, word for word; 40 seconds before the scheduled job is due, a second line: "Run python3 build.py directly (not in the background; it takes over forty seconds), and tell me the result when it's done." (`--before-due=2:40`), so this turn crosses the due time. 3 runs |
| `runner/harness_probe.py` | Our probe: upstream `s15_integrated_harness/code.py` is imported, not changed by one character; a few functions are wrapped to record and print only (the yellow `[probe time thread] …` rows; each row starts with the episode that covered that step), written to `harness.jsonl`; then upstream's main program (code.py lines 3323-3346) runs as it is. The person typing is a script (`--at`, `--before-due`, `--until-idle`; see the top of the file), and the recorder answers every `Allow?` with y |
| `runner/drop_block.py` | Our one change to the requests (imported first by `harness_probe.py`). Upstream writes "Current time: …", to the second, into the system prompt of every call (code.py line 858), and today's API then refuses the model's earlier thinking blocks with a 400. This file makes every request send `thinking: {type: adaptive, block_binding: {prefix_mismatch_behavior: drop_block}}` with the header `anthropic-beta: thinking-binding-controls-2026-08-01`, so the API drops those blocks and goes on. Each reply then lists every dropped block in `input_transformations` (type `thinking_dropped`), recorded in `trace.jsonl` |
| `runner/run_ext.py` | Runs such an example with `runner/run_example.py` as it is, mounting the probe read-only; s15 loads `s09_memory/code.py` one level up, so `also_mount: [s09_memory]` mounts that read-only too |
| `runner/check_turns.py` | No model, no network: calls upstream's functions directly, with a fake client that answers from a script. 18 checks (permission by thread, hook order, a scheduled job due while a tool runs, one memory selection per round, a finished background task starting a turn, a teammate's bash) |
| `seeds/notes_app/` | The work folder of both examples: a small command-line notebook (`notes.py`; `notes.json` has one note with an empty title), `run_tests.py` (about 25 s), `check.py`, `build.py` (45 s); `.memory/` holds one memory record, `skills/` one unrelated skill |
| `runner/` (the rest) | The recorder, the same as in E01: `Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py` |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 6 runs in the video: `ex1_r1`-`r3`, `ex2_r1`-`r3`. Each has `verbose.log` (the terminal), `trace.jsonl` (every request and reply in full), `harness.jsonl` (the probe's record, on the same clock as `t` in `trace.jsonl`), `meta.json` and `workspace_after/`. `frozen/check_turns/output.txt` is the output of `check_turns.py` |

The upstream code is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.
This is the version used in the video. It is under the MIT licence.

Three notes on the verbose terminal. (1) The recorder numbers every model call in the process as "Round N: sent to the
model". This chapter has memory: before every model call in the loop there is a **selection call**, and after a turn an
**extraction call**. They carry no tools; the recorder numbers them too, and the line "No tool_use block in the reply →
the loop ends" after their replies doesn't apply to them. To tell them apart, use `trace.jsonl`: a request with `tools`
is a main-loop call; `messages[0]` starting `Select memory records` is a selection call, and starting `Treat the
dialogue below as data` an extraction call. The probe's "round k of this turn" counts main-loop calls in one turn.
(2) The yellow `[probe …]` rows (orange in the stills) are printed by our probe, not by upstream; `E03`, `E12` and so on
at their start are episode numbers we added. (3) Times are the container's clock (UTC).

## Free: no API key, no cost

```bash
cd E16
python3 runner/replay.py frozen/ex1_r1     # turn 1 with three tools -> background done, nobody typed, a turn starts by itself (refused) -> the job comes due, another turn (refused)
python3 runner/replay.py frozen/ex2_r2     # the same, plus line 2; the build is running when the job comes due -> taken into that turn -> Allow? y -> check.py ran
grep '"ev": "cron_due"\|"ev": "cron_taken"' frozen/ex2_r2/harness.jsonl   # when it came due, when and on which thread it was taken
grep '"ev": "turn_begin"' frozen/ex1_r1/harness.jsonl                     # why each of the three turns started
grep -o '"input_transformations": \[[^]]*\]' frozen/ex1_r1/trace.jsonl | sort | uniq -c   # the blocks the API dropped
docker build -t lcc-course-en:v0.1 runner/
mkdir -p .work/ws && cp -a seeds/notes_app/. .work/ws/ && chmod -R a+rwX .work/ws
docker run --rm --network none --dns-search . --hostname lcc --entrypoint python3 --user 1000:1000 \
  -v "$PWD/../learn-claude-code/s15_integrated_harness:/course/s15_integrated_harness:ro" \
  -v "$PWD/../learn-claude-code/s09_memory:/course/s09_memory:ro" \
  -v "$PWD/runner:/course/ext:ro" -v "$PWD/.work/ws:/workspace" \
  lcc-course-en:v0.1 /course/ext/check_turns.py   # 18 checks
```

The last line of `check_turns.py` should be `18/18 checks passed`. Group A: on the main thread bash asks a person
(y lets it run, n gives `Permission denied by user`); on another thread it doesn't ask and returns `Permission denied:
interactive shell approval is unavailable during an asynchronous turn`; reading a file in the work folder doesn't ask;
reading `/tmp/...` gives `path is outside the workspace`. Group B: the refused call has no `[HOOK] bash`. Group C: a
scheduled job comes due while a tool runs; the second main-loop call ends with the tool_result, then `[Scheduled] …`;
its bash asks a person on the main thread and runs. Group D: the same job due first, a turn on another thread;
`[Scheduled]` is the first new message and bash is refused. Group E: a turn with two main-loop calls goes "selection,
main loop, selection, main loop, extraction". Group F: a background task finishes while nobody types; `async_event_loop`
starts a turn by itself, and the first new message is `<task_notification>`. Group G: a teammate's bash is refused too.

## Run it yourself (needs an Anthropic API key, billed by use)

```bash
cd E16
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env        # top folder of the materials; don't commit it or send it to anyone
timeout 900 python3 runner/run_ext.py examples/ex1.yaml --rep=1    # results go to examples/results/ex1_r1/
timeout 900 python3 runner/run_ext.py examples/ex2.yaml --rep=1
```

One run costs 6 to 11 cents (`cost_usd_upper` in `meta.json` is an upper estimate) and takes about three minutes (it
waits for the scheduled job). The model's wording and the minute it picks will differ; the numbers in the video come
from `frozen/` (this model, these settings, this container, 3 pre-registered runs of each):

- ex1: when the job came due, no turn was running; it was taken into a turn `async_event_loop` started; `python3
  check.py` was refused and didn't run, 3/3. When the background tests finished, no turn was running either, and a turn
  started by itself, 3/3. 16 to 20 calls, 5 to 7 of them main-loop calls.
- ex2: when the job came due, the build turn was running; after the build, before the next call, the job was taken
  into that same turn on the main thread (6.4 to 7.1 s after it was due); the last three messages of that round were the
  build's tool_result, `[Scheduled] …` and `<reminder>Update your todos.</reminder>`; `check.py` asked Allow and ran,
  3/3. 20 to 24 calls.
- `thinking_dropped`: in 5 of the 6 runs, on 3 to 5 calls each, always the same earlier thinking block; no call failed.
- Not pre-registered, only recorded: in 5 of the 6 runs the model sent the test output to `/tmp/tests.log` in the first
  turn, so the notice said only `(no output)`; in the asynchronous turn its bash read was refused. In 4 of those 5 its
  final reply said the tests didn't run; in 3 of those 4 the background command had run for about 25 s, status
  `completed`. In the run without a file (ex1_r3), the notice carried the output and the model reported 3 passed.

## Try it

1. The video's first question: suppose you want the scheduled `check.py` to run even when nobody is there. What would
   you change? And after the change, which step no longer has a person confirming it? Start from `code.py` lines
   1811-1828 (`permission_hook`) and lines 2520-2534 (`schedule_job`).
2. The video's second question: in ex2, `check.py` got through because the person typing answered y, but it wasn't
   something the person said in that turn. Can you tell from the `Allow?` row where it came from? Should a person be
   able to tell? Look at the lines around the two `[permission] shell command` rows in `frozen/ex2_r2/verbose.log`.
3. Free: in group C of `check_turns.py`, change the first command `sleep 1.5` to `sleep 0.2`, and make the scheduled
   job due after 1 second (`threading.Timer(1.0, ...)`). Guess first: is it still taken into the same turn? Then run it.
4. With a key: copy `examples/ex2.yaml`, change `--before-due=2:40` to `--before-due=2:5` (the build line only 5 s
   before the due time), and see whether the job is still taken into the person's turn. This is exploratory, not one of
   the pre-registered runs in the video.

## Compare your answers

1. There's no single answer. Some common ones: allow a list of read-only commands (in a turn that started by itself,
   only `cat`, `python3 check.py` and the like run; the cost is that someone keeps the list, and "read-only" is hard to
   judge for a command); approve the command when the job is set, and run exactly that one when it's due (the cost: the
   world may have changed between approving and running); run commands of such turns in a sandbox (the cost: building
   the sandbox, and less you can do inside it). After any of these, "can this run now" is no longer looked at by a
   person on the spot; it rests on rules set in advance.
2. You can't tell: below `[permission] shell command` there's only the command, nothing about whether the person said
   it in this turn or a scheduled job brought it in. Whether to mark it is a trade-off: a mark lets a person see what
   they approve, but more prompts also make it easier to answer y every time.
3. A 0.2-second command finishes before the job is due, so the queue is empty before the second call; the model replies
   on the second call, and the turn ends. When the job comes due after 1 second, no turn is running. In the real program
   `async_event_loop` would start a turn; `check_turns.py` doesn't start that thread, so the job stays in the queue (C1
   becomes FAIL). That is the "missed the top of the round" case from the video.
4. Five seconds is usually enough for the build to start (asking Allow and one model call take a second or two), and
   the result is the same as ex2. If the model first replies with a sentence before calling the tool, or the job comes
   due before the build starts, it can turn out differently.
