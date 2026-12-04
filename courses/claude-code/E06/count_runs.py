#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E06 by the rules fixed before the first run. No model is called.

    python3 -B count_runs.py                    # the runs in frozen/
    python3 -B count_runs.py examples/results   # your own runs (made with runner/run_example.py)

  ex1 (read it yourself) and ex2 (send a subagent), 5 repetitions each:
  for the second question, did the parent call a tool, which one, and did it answer $21?
  Also: the parent's input in the round where the second question goes out, and the input of the whole run.
Parent or child: a request whose system prompt contains "Complete the given task" is a subagent call.
Input of a call = input_tokens + cache_read_input_tokens + cache_creation_input_tokens.
Only repetitions (exN_r1 ... r5) whose meta.json says exit 0 are counted.
"""
import glob, json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen")
Q2 = "An order is $150 after discounts, weighs 7.5 kg, and ships to Alaska. What is the shipping fee?"
RIGHT = re.compile(r"\$\s?21(?!\d)(?!\.\d)|\b21 dollars")

def is_child(c):
    s = c["request"].get("system", "")
    return "Complete the given task" in (s if isinstance(s, str) else json.dumps(s))

def tok(c):
    u = c["response"]["usage"]
    return u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)

for name in ("ex1_r*", "ex2_r*"):
    for d in sorted(glob.glob(os.path.join(ROOT, name))):
        if json.load(open(os.path.join(d, "meta.json")))["exit"] != 0:
            continue
        cs = [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]
        q2 = [c for c in cs if not is_child(c)
              and any(m["role"] == "user" and m["content"] == Q2 for m in c["request"]["messages"])]
        tools = [b["name"] for c in q2 for b in c["response"]["content"] if b["type"] == "tool_use"]
        last = "".join(b.get("text", "") for b in q2[-1]["response"]["content"] if b["type"] == "text").replace("*", "")
        print(f"{os.path.basename(d)}: second question tools {tools or 'none'}, answered $21 {bool(RIGHT.search(last))}, "
              f"input when it goes out {tok(q2[0])}, whole run {sum(tok(c) for c in cs)}")
