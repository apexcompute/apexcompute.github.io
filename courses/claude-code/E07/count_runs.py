#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E07 by the rules fixed before the first run. No model is called.

    python3 -B count_runs.py                    # the runs in frozen/
    python3 -B count_runs.py examples/results   # your own runs (made with runner/run_example.py)

  ex1 "What skills are available here?"     - any tool call? all four names in the reply?
  ex2 "Please review ..." (with skills/)     - load_skill("code-review")? in the first reply? three verdict boxes? faults?
  ex3 "... wrong ... Please fix it."         - load_skill("code-review")? fixed (day 14 -> 0, day 15 -> 1)?
  ex4 the ex2 request, no skills/            - three verdict boxes? faults?
Faults are found in the last reply by literal text (case-insensitive): "injection"; "mutable default"; one of
"off-by-one", "off by one", "one day too many", "one extra day", "an extra day", "loan_days + 1", "+ 1".
Only repetitions (exN_r1 ... r5) whose meta.json says exit 0 are counted.
"""
import glob, json, os, re, subprocess, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen")
OFF = ("off-by-one", "off by one", "one day too many", "one extra day", "an extra day", "loan_days + 1", "+ 1")

def runs(name):
    return [d for d in sorted(glob.glob(os.path.join(ROOT, name)))
            if json.load(open(os.path.join(d, "meta.json")))["exit"] == 0]

def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]

def info(d):
    cs = calls(d)
    us = [b for c in cs for b in c["response"]["content"] if b["type"] == "tool_use"]
    last = "".join(b.get("text", "") for b in cs[-1]["response"]["content"] if b["type"] == "text")
    lo = last.lower()
    loads = [b["input"].get("name") for b in us if b["name"] == "load_skill"]
    first = any(b["type"] == "tool_use" and b["name"] == "load_skill" for b in cs[0]["response"]["content"])
    faults = {"sql": "injection" in lo, "mutable": "mutable default" in lo, "off_by_one": any(k in lo for k in OFF)}
    return cs, us, last, loads, first, len(re.findall(r"\[[ xX]\]", last)), faults

for d in runs("ex1_r*"):
    cs, us, last, *_ = info(d)
    names = all(n in last for n in ("agent-builder", "code-review", "mcp-builder", "pdf"))
    print(f"ex1 {os.path.basename(d)}: tools {[b['name'] for b in us] or 'none'}, all four names {names}")
for name in ("ex2_r*", "ex4_r*"):
    for d in runs(name):
        cs, us, last, loads, first, boxes, faults = info(d)
        print(f"{os.path.basename(d)}: loads {loads or 'none'}, in the first reply {first}, verdict boxes {boxes}, faults {faults}")
for d in runs("ex3_r*"):
    cs, us, last, loads, *_ = info(d)
    lib = os.path.join(d, "workspace_after", "library")
    chk = ("import sys; sys.path.insert(0, sys.argv[1]); from datetime import date; import loans; "
           "print(loans.overdue_days(date(2026,1,1), date(2026,1,15)) == 0 and loans.overdue_days(date(2026,1,1), date(2026,1,16)) == 1)")
    fixed = subprocess.run([sys.executable, "-B", "-c", chk, lib], capture_output=True, text=True).stdout.strip() == "True"
    print(f"{os.path.basename(d)}: loads {loads or 'none'}, tools {[b['name'] for b in us]}, fixed {fixed}")
