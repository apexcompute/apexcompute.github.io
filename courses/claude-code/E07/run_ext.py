#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_ext.py - run an example where the upstream code.py stays unchanged and extra hooks are added from a separate
file (E04 ex4-ex6; copied for E07 ex5).  English edition copy of the Chinese edition's run_ext.py (same logic, comments translated).

    python3 run_ext.py ex4.yaml            # results go to results/ex4/
    python3 run_ext.py ex5.yaml --rep=2    # results go to results/ex5_r2/

It uses runner/run_example.py as it is (in the course repository ../runner/, in the materials runner/ in the same
folder: workspace, course container, key through a pipe, key scan, verbose.log) and adds two things only:
  1. the folder of the example's `ext` file is mounted read-only at /course/ext in the container;
  2. before the container starts, spec.json's `code` becomes /course/ext/<script>, so the recorder runs the extra
     script instead of code.py.
The upstream code.py is still mounted read-only at /course/<chapter>/; the extra script imports it from there.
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


def _run(cmd, *a, **kw):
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
    sys.exit("run_ext.py does not support --dry (spec.json can only be changed inside the results folder)")
RE.main()
