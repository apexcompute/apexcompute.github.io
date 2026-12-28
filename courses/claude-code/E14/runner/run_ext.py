#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_ext.py - run an example as "upstream code.py unchanged, with a probe around it" (E14: team_ext/team_probe.py records inbox writes,
reads, claims, completions, releases and worktrees, and replaces the stdin half of upstream's main loop). English
edition of the Chinese edition's E14/run_ext.py.

    python3 run_ext.py ex1.yaml            # results go to results/ex1/
    python3 run_ext.py ex1.yaml --rep=2    # results go to results/ex1_r2/

It uses runner/run_example.py as it is (../runner/ in the course repository, runner/ next to it in the materials: it
prepares the workspace, starts the course container, passes the key through a pipe, scans for the key afterwards and
writes verbose.log) and does only two more things:
  1. mounts the folder of the example's ext read-only into the container at /course/ext;
  2. before the container starts, changes "code" in spec.json to /course/ext/<script>, so the recorder runs the probe
     instead of code.py.
Upstream code.py is still mounted read-only at /course/<chapter>/, and the probe imports it from there. The shared
runner is not changed.
"""
import importlib.util, json, os, subprocess, sys, types
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
_runner = os.path.join(HERE, "runner") if os.path.isdir(os.path.join(HERE, "runner")) else os.path.join(HERE, "..", "runner")
_spec = importlib.util.spec_from_file_location("run_example", os.path.join(_runner, "run_example.py"))
RE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RE)

ex_path = os.path.abspath(sys.argv[1])
ex = yaml.safe_load(open(ex_path, encoding="utf-8"))
ext = os.path.abspath(os.path.join(os.path.dirname(ex_path), ex["ext"]))
ext_dir, ext_name = os.path.dirname(ext), os.path.basename(ext)


NOTE = ("replay.py could not rebuild this run from trace.jsonl (the teammates' threads print in a different order from\n"
        "the calls in trace.jsonl). verbose.log is a byte copy of the live terminal.log (for one-thread runs replay.py\n"
        "checks that the two are identical). See prereg.yaml, the 2026-11-18 note.\n")


def _run(cmd, *a, **kw):
    if len(cmd) > 3 and cmd[1].endswith("replay.py") and cmd[3] == "--write":
        p = subprocess.run(cmd, *a, **{k: v for k, v in kw.items() if k != "check"})
        if p.returncode:
            import shutil
            shutil.copyfile(os.path.join(cmd[2], "terminal.log"), os.path.join(cmd[2], "verbose.log"))
            open(os.path.join(cmd[2], "REPLAY_NOTE.txt"), "w", encoding="utf-8").write(NOTE)
            print("replay.py could not rebuild this run; verbose.log = terminal.log (REPLAY_NOTE.txt)")
        return p
    if cmd and cmd[0] == "docker":
        out = next(v.rsplit(":", 1)[0] for v in cmd if v.endswith(":/out"))
        sp = json.load(open(os.path.join(out, "spec.json"), encoding="utf-8"))
        sp["code"] = f"/course/ext/{ext_name}"
        sp["ext"] = os.path.relpath(ext, os.path.dirname(ex_path))
        json.dump(sp, open(os.path.join(out, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        cmd = cmd[:-1] + ["-v", f"{ext_dir}:/course/ext:ro", cmd[-1]]
    return subprocess.run(cmd, *a, **kw)


RE.subprocess = types.SimpleNamespace(run=_run, STDOUT=subprocess.STDOUT)
if "--dry" in sys.argv:
    sys.exit("run_ext.py has no --dry (spec.json can only be changed inside a results folder)")
RE.main()
