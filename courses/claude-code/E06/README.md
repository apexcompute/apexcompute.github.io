> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E06/).

# E06 What does a subagent really save? (s06 Subagent)

> This is the E06 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex4.yaml` | The examples: ex1 reads `shop/` itself ("don't use task"), ex2 sends a subagent ("use task"), both then ask the same shipping question; ex3 doesn't say which way; ex4 asks for one subagent per file |
| `seeds/shop_project/` | A small practice shop: cart, discounts, shipping, stock, orders, daily report (seven files in `shop/`) |
| `runner/` | The recorder (the same as in E01) |
| `count_runs.py` | Counts the repeated runs by the rules we fixed before the first run |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The real runs shown in the video (`verbose.log`, `terminal.log`, `trace.jsonl`, `meta.json`, `workspace_after/`) |

The upstream code (`s06_subagent/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.
It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E06
python3 -B runner/replay.py frozen/ex2             # parent sends a task; [Subagent started] ... [Subagent done]
python3 -B runner/replay.py frozen/ex1             # the parent reads the seven files itself
python3 -B runner/replay.py frozen/ex4 --check     # seven subagents, one after another; check the rebuilt text
python3 -B count_runs.py                           # count the repeated runs
```

What you should see:

- `frozen/ex2`: in round 5 (the recorder counts parent and subagent calls together) the parent's messages have three
  entries: your request, its task call, and the subagent's summary. The input that round is 1418 tokens.
- `frozen/ex1`: in round 3 the parent's own messages hold the full text of the seven files (one tool result).
- `count_runs.py`: for the second question, ex1 r1–r5 call no tool and answer $21; ex2 r1–r5 all go back to
  `shop/shipping.py` (four with `read_file`, one with `bash`) and answer $21. When the question goes out, the parent's
  input is about 4,500 tokens for ex1 and about 1,900–2,050 for ex2. For the whole run, ex2 uses more every time.

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E06
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_example.py examples/ex2.yaml --rep=1 --max-calls=12   # results go to examples/results/ex2_r1/
python3 runner/run_example.py examples/ex4.yaml --max-calls=24
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe.
A run stops after 8 model calls by default (`max_calls` in `config.yaml`); subagent calls count too, so we ran
ex1–ex3 with `--max-calls=12` and ex4 with `--max-calls=24`.

**Cost.** At the `config.yaml` prices (2 US dollars per million input tokens, 10 per million output tokens), an ex1
or ex2 run costs about $0.03–0.05 and the ex4 run about $0.06. All 14 runs in `frozen/` together cost about $0.50.
Prices can change, so check Anthropic's own pricing page before you run.

## Try it

1. The question at the end of the video. A subagent can't see `task`, and `SUB_HANDLERS` has no `task`. If the model
   writes a `task` call anyway, what happens? Look at `code.py` lines 250–252 and 301–310.
2. Free: in `frozen/ex2_r1`, find the parent's text right before it reads `shop/shipping.py` for the second question.
   What does it say is missing from the summary?
3. Free: work out the shipping fee yourself from `seeds/shop_project/shop/shipping.py` for $150, 7.5 kg, Alaska.

## Check your answers

1. `execute_tool` finds no handler and returns `Unknown: task` as the tool result (line 252). The subagent's loop puts
   it back into its messages like any other result and goes round again; nothing stops with an error.
2. "I'll read the code first, since the summary doesn't give the base fee or say whether Alaska counts as remote."
3. $150 is at least $99, so no base fee (0). 7.5 kg is 2.5 kg over 5 kg, rounded up to 3 kg, times $2 = 6. Alaska is
   remote: + 15. Total $21.
