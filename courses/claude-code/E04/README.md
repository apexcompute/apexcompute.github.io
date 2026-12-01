> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E04/).

# E04 Without changing the loop, how do we add work around a tool? (s04 Hooks)

> This is the E04 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex6.yaml` | The examples in the video: chapter, starting workspace, requests, and approval answers (`approvals`; once used up, the answer is always `n`) |
| `examples/hooks_ext/audit_hooks.py` | Our two extra hooks (a read-only guard before a tool, an audit line after it). It imports the upstream `s04_hooks/code.py` without changing it and registers the hooks with its own `register_hook`. |
| `run_ext.py` | Runs ex4–ex6: the same as `runner/run_example.py`, but the container runs `audit_hooks.py` instead of `code.py` |
| `seeds/notes_project/` | The small workspace for all examples |
| `runner/` | The recorder (the same as in E01) |
| `count_runs.py` | Counts the repeated runs by the rules we fixed before the first run |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The real runs shown in the video (`verbose.log`, `terminal.log`, `trace.jsonl`, `meta.json`, `workspace_after/`; ex4–ex6 also `audit.jsonl`) |

The upstream code (`s04_hooks/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.
It is under the MIT licence. The last lines of `audit_hooks.py` are copied from that file (lines 261–282).

## Free: no API key, no cost

```bash
cd E04
python3 -B runner/replay.py frozen/ex1             # three [HOOK] lines: input, before read_file, Stop
python3 -B runner/replay.py frozen/ex3_r1          # rm refused: no "[HOOK] bash(" line for it
python3 -B runner/replay.py frozen/ex6_r1 --check  # check that the rebuilt text is the same as the live terminal
python3 -B count_runs.py                           # count the repeated runs
cat frozen/ex4/audit.jsonl                         # the two calls our audit hook recorded
```

What you should see:

- `frozen/ex1`: `[HOOK] UserPromptSubmit: working in /workspace`, then `[HOOK] read_file([...])` before the tool
  runs, then `[HOOK] Stop: session used 1 tool calls`. None of these lines is in any request in `trace.jsonl`.
- `frozen/ex3_r1`: `Allow? [y/N] n`, and right after it round 2. The tool result is `Permission denied by user`.
- `count_runs.py`: ex3 refused 1, refused but logged 0, in all 3 runs; ex5 used bash twice and changed the README
  in all 3 runs; ex6 called `read_file`, then `edit_file`, which was blocked and logged, in all 3 runs.
- `audit.jsonl` of ex4 has 2 lines, one for each bash call that ran. The refused `rm` is not there.

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E04
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_example.py examples/ex1.yaml   # results go to examples/results/ex1/
python3 runner/run_example.py examples/ex3.yaml --rep=1
python3 run_ext.py examples/ex6.yaml --rep=1      # with our two extra hooks
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe.
A run stops after 8 model calls (`max_calls` in `config.yaml`).

**Cost.** At the `config.yaml` prices (2 US dollars per million input tokens, 10 per million output tokens), most
runs here make 2 or 3 model calls and cost about $0.005–0.010 each. All 12 runs in `frozen/` together cost about
$0.09. Prices can change, so check Anthropic's own pricing page before you run.

## Try it

1. The first question at the end of the video. Make the log hook record refused calls too. What is the smallest
   change? When is the line printed then, and does the log hook know whether the call was allowed?
2. The second question: what is hard about making the read-only hook cover bash? Write down three bash commands
   that change `README.md`.
3. Free: in `frozen/ex4/verbose.log`, find the two `[HOOK] Stop` lines. Why does the second one say 3 tool calls
   when `audit.jsonl` has only 2 lines?

## Check your answers

1. One way: register `log_hook` before `permission_hook` (swap lines 214 and 215 of `code.py`). Then the line is
   printed before the approval question, for every call, so it cannot know yet whether the call will be allowed.
   Another way is a PostToolUse-style record written by the loop itself when a call is blocked; that needs a change
   to the loop.
2. For example `echo "x" >> README.md`, `sed -i '$a x' README.md`, `python3 -c "open('README.md','a').write('x')"`.
   A hook that reads bash command text would have to recognize all of them.
3. `summary_hook` counts every `tool_result` in the whole conversation, including the refused one. The audit hook
   only runs after a tool really ran.
