#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""run_ext.py - run an example where upstream code.py is not changed and a script of ours is wrapped around it
(E15: mcp_ext/mcp_probe.py records the tool pool each round and every JSON-RPC message to a real MCP
server, and attaches our own notes server to upstream at run time).

    python3 run_ext.py ex4.yaml            # results go to results/ex4/
    python3 run_ext.py ex1.yaml --rep=2    # results go to results/ex1_r2/

Uses runner/run_example.py as it is (../runner/ in the course repository, runner/ next to this file in the materials
package: prepares the workspace, starts the course container, passes the key through a pipe, scans for the key after
the run, writes verbose.log). It does only three more things:
  0. the image is this episode's derived image lcc-course-en-e15:v0.1-mcp (Dockerfile in this folder: FROM
     lcc-course-en:v0.1 plus mcp==2.3.0; meta.json records it too);
  1. mounts the folder of the example's ext read-only at /course/ext in the container;
  2. before the container starts, sets code in spec.json to /course/ext/<script>, so the recorder runs our script,
     not code.py. Upstream code.py is still mounted read-only at /course/<chapter>/, and our script imports it from there.
The shared runner is not changed.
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
        cmd = cmd[:-1] + ["-v", f"{ext_dir}:/course/ext:ro", cmd[-1]]
    return subprocess.run(cmd, *a, **kw)


RE.CFG["image"] = "lcc-course-en-e15:v0.1-mcp"     # the shared config.yaml is not changed, only this run
RE.subprocess = types.SimpleNamespace(run=_run, STDOUT=subprocess.STDOUT)
if "--dry" in sys.argv:
    sys.exit("run_ext.py has no --dry (spec.json is changed inside the results folder)")
RE.main()
