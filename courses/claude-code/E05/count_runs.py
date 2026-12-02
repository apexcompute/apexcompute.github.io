#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E05 by the rules fixed before the first run. No model is called.

    python3 -B count_runs.py                    # the runs in frozen/
    python3 -B count_runs.py examples/results   # your own runs (made with runner/run_example.py)

  ex1 (s05, 5 repetitions): how many todo_write calls, the last plan (completed / all), reminders, jobs done?
  ex2 (s04, 5 repetitions): model calls, jobs done?
  ex5 (s05, 5 repetitions): reminders, in which call the first one was sent, todo_write right after it, last plan, done?
Only repetitions (exN_r1 ... r5) whose meta.json says exit 0 are counted; the first runs (ex1, ex2, ex5) are not.
"""
import glob, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "frozen")
REMINDER = "<reminder>Update your todos.</reminder>"
SEED_README = open(os.path.join(HERE, "seeds", "calc_project", "README.md"), encoding="utf-8").read()

def runs(name):
    return [d for d in sorted(glob.glob(os.path.join(ROOT, name)))
            if os.path.exists(os.path.join(d, "meta.json")) and json.load(open(os.path.join(d, "meta.json")))["exit"] == 0]

def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]

def plans(cs):
    out = []
    for c in cs:
        for b in c["response"]["content"]:
            if b["type"] == "tool_use" and b["name"] == "todo_write":
                t = b["input"].get("todos")
                out.append(json.loads(t) if isinstance(t, str) else t)
    return out

def last(ps):
    return f'{sum(t.get("status") == "completed" for t in ps[-1])}/{len(ps[-1])}' if ps else "none"

def reminders(cs):
    msgs = cs[-1]["request"]["messages"]
    return [i for i, m in enumerate(msgs) if m["role"] == "user" and isinstance(m["content"], list)
            and any(b.get("type") == "text" and b.get("text") == REMINDER for b in m["content"])]

def rd(d, f):
    p = os.path.join(d, "workspace_after", f)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

def notes_done(d):
    todo, plan, idx = rd(d, "notes/todo.txt"), rd(d, "notes/plan.txt"), rd(d, "notes/index.md")
    return ("Buy soy milk" in todo and "Buy milk" not in [l.strip() for l in todo.splitlines()]
            and plan.strip().splitlines()[-1:] == ["Sun: rest"] and all(n in idx for n in ("diary.txt", "plan.txt", "todo.txt")))

for d in runs("ex1_r*"):
    cs = calls(d); ps = plans(cs)
    print(f"{os.path.basename(d)}: calls {len(cs)}, todo_write {len(ps)}, last plan {last(ps)}, "
          f"reminders {len(reminders(cs))}, jobs done {notes_done(d)}")
for d in runs("ex2_r*"):
    print(f"{os.path.basename(d)}: calls {len(calls(d))}, jobs done {notes_done(d)}")
for d in runs("ex5_r*"):
    cs = calls(d); ps = plans(cs); rem = reminders(cs)
    at, after = None, None
    if rem:
        c = next(c for c in cs if len(c["request"]["messages"]) > rem[0])
        at = c["call"]
        after = any(b["type"] == "tool_use" and b["name"] == "todo_write" for b in c["response"]["content"])
    w = os.path.join(d, "workspace_after")
    ok = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"], cwd=w, capture_output=True).returncode == 0
    done = ok and "def median" in rd(d, "calc.py") and "median" in rd(d, "test_calc.py") and len(rd(d, "README.md")) > len(SEED_README)
    print(f"{os.path.basename(d)}: calls {len(cs)}, reminders {len(rem)}, first sent in call {at}, "
          f"todo_write right after it {after}, last plan {last(ps)}, done {done}")
