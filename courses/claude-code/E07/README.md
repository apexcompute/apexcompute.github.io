> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E07/).

# E07 Should the know-how go into the system prompt up front? (s07 Skill Loading)

> This is the E07 folder of the materials for my study log of learn-claude-code. It follows the video.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml`–`ex7.yaml` | The examples: ex1 asks which skills there are; ex2 asks for a review; ex3 asks for a fix; ex4 is ex2 without `skills/`; ex5 is ex2 with all four SKILL.md files in the system prompt; ex6 asks a second question after the review; ex7 asks that question alone |
| `examples/allin_ext/all_in_system.py` | ex5's add-on: imports the upstream `s07_skill_loading/code.py` unchanged and puts the four full SKILL.md files in the system prompt instead of the catalog |
| `run_ext.py` | Runs ex5: the same as `runner/run_example.py`, but the container runs `all_in_system.py` instead of `code.py` |
| `seeds/library_skills/` | Our small library module `library/loans.py` (three faults left in on purpose) plus `skills/` |
| `seeds/library_noskills/` | The same module without `skills/` (ex4) |
| `runner/` | The recorder (the same as in E01) |
| `count_runs.py` | Counts the repeated runs by the rules we fixed before the first run |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The real runs shown in the video (`verbose.log`, `terminal.log`, `trace.jsonl`, `meta.json`, `workspace_after/`) |

`seeds/library_skills/skills/` is an unchanged copy of the upstream `skills/` folder of shareAI-lab/learn-claude-code
(commit `448c75b`), under the MIT licence, Copyright (c) 2024 shareAI Lab. The upstream code (`s07_skill_loading/code.py`)
is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.

## Free: no API key, no cost

```bash
cd E07
python3 -B runner/replay.py frozen/ex2             # load_skill and read_file in one reply; the review ends with three boxes
python3 -B runner/replay.py frozen/ex3             # read_file, then edit_file; no load_skill
python3 -B runner/replay.py frozen/ex6 --check     # the instructions are still in messages for the second question
python3 -B count_runs.py                           # count the repeated runs
```

What you should see:

- `count_runs.py`: ex1 r1–r5 call no tool and name all four skills; ex2 r1–r5 load `code-review` in the first reply,
  end with three verdict boxes and find all three faults; ex3 r1–r5 never load it and fix the fine every time; ex4
  r1–r5 find all three faults with no verdict boxes.
- Round 1 input tokens of the same review request (`meta.json` / `trace.jsonl`): `frozen/ex4` 900 (no skills),
  `frozen/ex2` 1253 (catalog), `frozen/ex5` 7479 (all four files).

`-B` only stops Python from writing a `__pycache__` folder.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E07
docker build -t lcc-course-en:v0.1 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env       # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_example.py examples/ex3.yaml --rep=1 --max-calls=12   # results go to examples/results/ex3_r1/
python3 run_ext.py examples/ex5.yaml --max-calls=12
python3 -B count_runs.py examples/results
```

You need Python 3 with PyYAML, and Docker. The key goes into the container only through a pipe.
We ran every example with `--max-calls=12`.

**Cost.** At the `config.yaml` prices (2 US dollars per million input tokens, 10 per million output tokens), a run
costs about $0.005–0.05; the review runs cost the most. All 27 runs in `frozen/` together cost about $0.42. Prices can
change, so check Anthropic's own pricing page before you run.

## Try it

1. The question at the end of the video. Two subfolders of `skills/` each have a SKILL.md with the same `name`. How
   many catalog lines are there, and which file does `load_skill` return? Look at `code.py` lines 95 and 109.
2. Free: compare `frozen/ex2_r1` and `frozen/ex4_r1`. Which headings does each review use?
3. Free: in `seeds/library_skills/skills/code-review/SKILL.md`, find the section that lists patterns to flag. Which
   two of our three faults are in it?

## Check your answers

1. `scan` reads the files in sorted path order and stores each under its name (`self.skills[name] = …`), so the later
   file overwrites the earlier one. The catalog has one line for that name, and `load_skill` returns the later file.
2. ex2_r1: Summary, Critical Issues, Improvements, Positive Notes, Verdict (the format the SKILL.md sets out). ex4_r1:
   headings it chose itself, such as Bugs and Smaller issues.
3. "Common Patterns to Flag": SQL injection and the mutable default argument. The off-by-one fine is not in it.
