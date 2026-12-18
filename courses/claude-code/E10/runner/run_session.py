#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_session.py - run an example that continues an earlier session (E10: s10 Task System, create the tasks in one
run, pick them up in the next). English edition of the Chinese edition's E10/run_session.py.

    python3 run_session.py ex1.yaml --rep=1      # first session; the seed is the example's own seed -> results/ex1_r1/
    python3 run_session.py ex2.yaml --rep=1      # second session: seed_rep: same, so the seed is results/ex1_r1/workspace_after
    python3 run_session.py ex6.yaml              # seed_from names one run (ex1_r1); results/ex6/
    python3 run_session.py ex5.yaml --rep=2 --max-calls=20    # other arguments go on to run_example.py
    (in the materials package, when results/<seed_from...> is missing, it continues ../frozen/<seed_from...>/workspace_after,
     the run shown in the video)

s10's code.py keeps its tasks in .tasks/ under the current folder (/workspace in the container; the s05 control has no
such folder). "Close it and open it again" therefore means: the workspace the previous run left behind (the runner's
workspace_after/, including .tasks/) is copied unchanged into the next run's workspace.
The shared runner/run_example.py is used as it is (../runner/ in the course repository, runner/ next to this file in
the materials package); only the seed is replaced when it reads the example file. Where the seed came from is written
to seed_from.txt in the results folder.
"""
import importlib.util, os, sys, types
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
_runner = os.path.join(HERE, "runner") if os.path.isdir(os.path.join(HERE, "runner")) else os.path.join(HERE, "..", "runner")
_spec = importlib.util.spec_from_file_location("run_example", os.path.join(_runner, "run_example.py"))
RE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RE)

ex_path = os.path.abspath(sys.argv[1])
ex_dir = os.path.dirname(ex_path)
rep = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--rep=")), None)
ex0 = yaml.safe_load(open(ex_path, encoding="utf-8"))
src = None
if ex0.get("seed_from"):
    name = ex0["seed_from"] + (f"_r{rep}" if ex0.get("seed_rep") == "same" and rep else "")
    src = os.path.join(ex_dir, "results", name, "workspace_after")
    frozen = os.path.join(ex_dir, "..", "frozen", name, "workspace_after")   # materials package: continue the run in the video
    if not os.path.isdir(src) and os.path.isdir(frozen):
        src = os.path.abspath(frozen)
        print(f"results/{name} is missing; continuing from frozen/{name} (the run in the video)")
    if not os.path.isdir(src):
        sys.exit(f"cannot find the previous session's workspace {src}; run {name} first")


def _load(f, *a, **kw):
    d = yaml.safe_load(f, *a, **kw)
    if src and isinstance(d, dict) and "inputs" in d:     # only the example file, not config.yaml
        d["seed"] = os.path.relpath(src, ex_dir)
    return d


RE.yaml = types.SimpleNamespace(safe_load=_load)
if "--dry" in sys.argv:
    print("seed =", src or ex0.get("seed"))
RE.main()
if src and "--dry" not in sys.argv:
    out = os.path.join(ex_dir, "results", os.path.splitext(os.path.basename(ex_path))[0] + (f"_r{rep}" if rep else ""))
    open(os.path.join(out, "seed_from.txt"), "w", encoding="utf-8").write(os.path.relpath(src, ex_dir) + "\n")
