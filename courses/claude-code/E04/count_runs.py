#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E04 by the rules fixed before the first run. No model is called.

    python3 count_runs.py                    # the runs in frozen/
    python3 count_runs.py examples/results   # your own runs (made with runner/run_example.py or run_ext.py)

  ex3 (3 runs): the bash call refused by the permission hook - is there a "[HOOK] bash(" line for it?
  ex5, ex6 (3 runs each): calls blocked by the read-only hook - is there a [HOOK] line for them? Was README.md changed?
Only runs whose meta.json says exit 0 are counted.
"""
import glob, json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen")
DENIED = ("Permission denied by user", "Permission denied by deny list")
RO = "README.md is read-only (blocked by readonly_hook)"

def runs(name):
    return [d for d in sorted(glob.glob(os.path.join(ROOT, name)))
            if os.path.exists(os.path.join(d, "meta.json")) and json.load(open(os.path.join(d, "meta.json")))["exit"] == 0]

def uses(d):
    cs = [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]
    res = {b["tool_use_id"]: b.get("content") for c in cs for m in c["request"]["messages"]
           if m["role"] == "user" and isinstance(m["content"], list) for b in m["content"] if b.get("type") == "tool_result"}
    return [(b["name"], res.get(b["id"])) for c in cs for b in c["response"]["content"] if b["type"] == "tool_use"]

def term(d):
    return re.sub(r"\x1b\[[0-9;]*m", "", open(os.path.join(d, "terminal.log"), encoding="utf-8").read())

for d in runs("ex3_r*"):
    u = uses(d); bash = [r for n, r in u if n == "bash"]; denied = sum(r in DENIED for r in bash)
    logged = term(d).count("[HOOK] bash(") - (len(bash) - denied)
    print(f"{os.path.basename(d)}: refused {denied}, refused but logged {logged}, "
          f"app1.log still there {os.path.exists(os.path.join(d, 'workspace_after', 'logs', 'app1.log'))}")
for name in ("ex5_r*", "ex6_r*"):
    for d in runs(name):
        u = uses(d); t = term(d)
        fw = [r for n, r in u if n in ("write_file", "edit_file")]
        blocked = sum(r == RO for _, r in u)
        logged = t.count("[HOOK] write_file(") + t.count("[HOOK] edit_file(") - (len(fw) - sum(r == RO for r in fw))
        readme = open(os.path.join(d, "workspace_after", "README.md"), encoding="utf-8").read()
        print(f"{os.path.basename(d)}: tools {[n for n, _ in u]}, blocked {blocked}, blocked and logged {logged}, "
              f"README changed {'Last updated' in readme}")
