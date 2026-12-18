#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_tasks.py - no model is called: s10's own task code builds the graph, claims and completes tasks in a
temporary folder, and prints what each step returns and what is left on disk.

The task pieces (Task, TaskStore, create_task ... complete_task, run_list_tasks) are taken from the text of the
upstream code.py (ast picks out only these; anthropic is not imported and no client is made), so if you change
code.py, this follows.  Clone the upstream repository into the top folder of the materials (see README.md there).
Run it inside E10/:

    python3 -B runner/check_tasks.py              # the graph in the video: four tasks, two edges; a refused claim,
                                                  # then the two prerequisites completed one after the other
    python3 -B runner/check_tasks.py --quiz       # the two questions at the end of the video
    python3 -B runner/check_tasks.py --code <your changed code.py>
    python3 -B runner/check_tasks.py --keep       # keep the temporary folder and print where it is (cat .tasks/*.json)

IDs are random, so they differ every run; the titles are the four tasks ex1_r1 created in the video.
"""
import argparse
import ast
import json
import os
import re
import secrets
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CODE = os.path.join(HERE, "..", "..", "learn-claude-code", "s10_task_system", "code.py")   # this file is in E10/runner/
KEEP_NAMES = ("TASKS_DIR", "TASK_ID_PATTERN", "TASKS")
KEEP_CLASSES = ("Task", "TaskStore")
KEEP_FUNCS = ("create_task", "update_task", "load_task", "list_tasks", "get_task", "incomplete_dependencies",
              "can_start", "claim_task", "complete_task", "run_list_tasks")
SUBJECTS = ("Write count_words function", "Write top_n function", "Write main command-line entry point",
            "Write tests")   # the four ex1_r1 created in the video


def load(code_path, workdir):
    tree = ast.parse(open(code_path, encoding="utf-8").read(), code_path)
    keep = [n for n in tree.body
            if (isinstance(n, ast.FunctionDef) and n.name in KEEP_FUNCS)
            or (isinstance(n, ast.ClassDef) and n.name in KEEP_CLASSES)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in KEEP_NAMES for t in n.targets))]
    ns = {"__name__": "s10_tasks", "json": json, "re": re, "secrets": secrets, "asdict": asdict, "dataclass": dataclass,
          "Path": Path, "WORKDIR": Path(workdir)}
    exec(compile(ast.Module(body=keep, type_ignores=[]), code_path, "exec"), ns)
    missing = [f for f in KEEP_FUNCS + KEEP_CLASSES + KEEP_NAMES if f not in ns]
    if missing:
        raise SystemExit(f"not found in code.py: {missing}")
    return ns


def call(label, fn, *a):
    try:
        r = fn(*a)
    except Exception as e:      # update_task raises ValueError; execute_tool in code.py hands it to the model as "Error: ..."
        r = f"Error: {e}"
    if hasattr(r, "id"):
        r = f"{r.id} blockedBy={r.blockedBy}"
    print(f"{label:<34} -> {r}")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default=DEFAULT_CODE)
    ap.add_argument("--quiz", action="store_true")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.code):
        raise SystemExit(f"{a.code} not found: clone the upstream repository into the top folder of the materials and check out 448c75b")
    work = tempfile.mkdtemp(prefix="s10_tasks_")
    ns = load(a.code, work)
    t = [ns["create_task"](s) for s in SUBJECTS]          # phase 1: the nodes only (the four create_task of round 1)
    c, n, m, ts = (x.id for x in t)
    print("created:", ", ".join(f"{x.id} {x.subject}" for x in t))
    call("update_task(main, [count_words, top_n])", ns["update_task"], m, [c, n])   # phase 2: edges with the IDs
    call("update_task(tests, [main])", ns["update_task"], ts, [m])
    print("\nlist_tasks (sorted by file name; the file names are random IDs):\n" + ns["run_list_tasks"]())
    print()
    if a.quiz:
        call("Q1 update_task(main, [tests])", ns["update_task"], m, [ts])
        ns["claim_task"](c); ns["complete_task"](c)
        call("Q2 update_task(count_words, [top_n])", ns["update_task"], c, [n])
    else:
        call("claim_task(tests)", ns["claim_task"], ts)
        call("claim_task(count_words)", ns["claim_task"], c)
        call("complete_task(count_words)", ns["complete_task"], c)
        call("claim_task(top_n)", ns["claim_task"], n)
        call("complete_task(top_n)", ns["complete_task"], n)
        print("\nmain's file (blockedBy is not crossed off):\n" + open(os.path.join(work, ".tasks", f"{m}.json"), encoding="utf-8").read())
    print("\nlist_tasks:\n" + ns["run_list_tasks"]())
    if a.keep:
        print("\ntemporary folder:", work)
    else:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
