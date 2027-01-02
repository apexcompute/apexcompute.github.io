#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_ext.py - run an example where upstream code.py is not changed and a probe is wrapped around it (E16:
harness_ext/harness_probe.py records the times of s15's scheduling, background, hook and memory steps, and decides when
to type the next line); copied from the English E08 run_ext.py.

    python3 run_ext.py ex1.yaml            # results go to results/ex1/
    python3 run_ext.py ex1.yaml --rep=2    # results go to results/ex1_r2/

Uses runner/run_example.py as it is (../runner/ in the course repository, runner/ next to this file in the materials:
prepares the workspace, starts the course container, passes the key through a pipe, scans for the key after the run,
writes verbose.log). It does only three more things:
  1. mounts the folder of the example's ext read-only at /course/ext in the container;
  2. before the container starts, sets code in spec.json to /course/ext/<script>, so the recorder runs the probe, not
     code.py;
  3. (E16) mounts the upstream chapter folders listed in the example's also_mount read-only at /course/<folder>: s15's
     code.py lines 84-102 load the memory runtime from s09_memory/code.py one level up, so s15 needs s09_memory too.
Upstream code.py is still mounted read-only at /course/<chapter>/, and the probe imports it from there. The shared runner
is not changed.
"""
import importlib.util, json, os, subprocess, sys, types
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
_runner = os.path.join(HERE, "runner") if os.path.isdir(os.path.join(HERE, "runner")) else os.path.join(HERE, "..", "runner")
_spec = importlib.util.spec_from_file_location("run_example", os.path.join(_runner, "run_example.py"))   # in the materials package runner/ is next to this file
RE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RE)

ex_path = os.path.abspath(sys.argv[1])
ex = yaml.safe_load(open(ex_path, encoding="utf-8"))
ext = os.path.abspath(os.path.join(os.path.dirname(ex_path), ex["ext"]))
ext_dir, ext_name = os.path.dirname(ext), os.path.basename(ext)


def _run(cmd, *a, **kw):
    if cmd and cmd[0] == "docker":
        out = next(v.rsplit(":", 1)[0] for v in cmd if v.endswith(":/out"))
        sp = json.load(open(os.path.join(out, "spec.json"), encoding="utf-8"))
        sp["code"] = f"/course/ext/{ext_name}"
        sp["ext"] = os.path.relpath(ext, os.path.dirname(ex_path))
        json.dump(sp, open(os.path.join(out, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        fork = os.path.abspath(os.path.join(RE.HERE, "..", RE.CFG["fork_dir"]))
        extra = []
        for ch in ex.get("also_mount", []):
            extra += ["-v", f"{fork}/{ch}:/course/{ch}:ro"]
        cmd = cmd[:-1] + ["-v", f"{ext_dir}:/course/ext:ro"] + extra + [cmd[-1]]
    return subprocess.run(cmd, *a, **kw)


RE.subprocess = types.SimpleNamespace(run=_run, STDOUT=subprocess.STDOUT)
if "--dry" in sys.argv:
    sys.exit("run_ext.py has no --dry (spec.json is changed inside the results folder)")
RE.main()
