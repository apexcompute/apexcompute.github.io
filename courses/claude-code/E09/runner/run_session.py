#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_session.py - run an example that continues an earlier session (E09: s09 Memory needs two sessions, one to
store and one to recall).

    python3 run_session.py ex1.yaml --rep=1      # first session, seed = the example's seed; results go to results/ex1_r1/
    python3 run_session.py ex2.yaml --rep=1      # a later session: with seed_rep: same the seed becomes
                                                 # results/<seed_from>_r1/workspace_after
    (in the materials package, when results/<seed_from...> is missing, ../frozen/<seed_from...>/workspace_after is
    used, the run in the video)

s09's code.py keeps memory under .memory/ in the current folder (/workspace in the container), so "close and open
again" means: the workspace the previous run left behind (the runner's workspace_after/, with .memory/) is copied as
it is into the next run's workspace. runner/run_example.py is used as it is (../runner/ in the course repository,
runner/ next to this file in the materials package); only the seed is swapped when it reads the example file. Where
the seed came from is written into the results folder as seed_from.txt.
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
    frozen = os.path.join(ex_dir, "..", "frozen", name, "workspace_after")   # materials: continue the run in the video
    if not os.path.isdir(src) and os.path.isdir(frozen):
        src = os.path.abspath(frozen)
        print(f"results/{name} is missing; continuing frozen/{name} (the run in the video)")
    if not os.path.isdir(src):
        sys.exit(f"no workspace of the earlier session at {src}; run {name} first")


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
