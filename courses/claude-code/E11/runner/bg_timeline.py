#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""bg_timeline.py - no model is called: puts one run's trace.jsonl (when each model call starts, t, and how long it
takes, seconds) and the probe's bg.jsonl (when a background task is handed over, finishes and is collected) on one
time line, counted from the start of call 1.

    python3 bg_timeline.py results/ex1_r1               # one run
    python3 bg_timeline.py results/ex1_r*               # several runs, one block each

One line per call: start time, duration, whether this request carries a <task_notification>, the tools in the reply
(bash with [bg] is a background command; only the first 50 characters of a command are printed). The gap between two
calls is the time the harness spends running tools (or waiting for a person); gaps over 3 s get a line of their own.
"""
import json
import os
import sys


def load(d):
    calls = [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]
    p = os.path.join(d, "bg.jsonl")
    probe = [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []
    return calls, probe


def has_note(c):
    for m in c["request"]["messages"]:
        if isinstance(m["content"], list):
            for b in m["content"]:
                if b.get("type") == "text" and b.get("text", "").startswith("<task_notification>"):
                    return True
    return False


def tools(c):
    out = []
    for b in c["response"]["content"]:
        if b["type"] != "tool_use":
            continue
        if b["name"] == "bash":
            cmd = b["input"].get("command", "").replace("\n", "\\n")
            bg = " [bg]" if b["input"].get("run_in_background") is True else ""
            out.append(f"bash{bg}({cmd[:50]}{'…' if len(cmd) > 50 else ''})")
        else:
            out.append(b["name"])
    return out or ["(no tool_use: the loop ends)"]


def show(d):
    calls, probe = load(d)
    t0 = calls[0]["t"]
    ev = [(c["t"], "call", c) for c in calls] + [(p["t"], "probe", p) for p in probe if p["ev"] != "begin"]
    print(f"== {d}")
    prev_end = None
    for t, kind, x in sorted(ev, key=lambda e: (e[0], e[1] == "call")):   # at the same moment the probe line first (collect runs before the call)
        if kind == "call":
            if prev_end is not None and t - prev_end > 3:
                print(f"   {'':>7}  ... {t - prev_end:5.1f}s between calls (tools running / nobody typing)")
            note = "  + <task_notification>" if has_note(x) else ""
            print(f"  {t - t0:6.1f}s  call {x['call']} ({x['seconds']:.1f}s){note}: {', '.join(tools(x))}")
            prev_end = t + x["seconds"]
        else:
            what = {"start": "handed to the background", "finished": f"finished ({x.get('status')}, {x.get('result_chars')} chars)",
                    "collected": f"collected, {x.get('waited')}s after it finished", "pause": f"person away {x.get('seconds')}s",
                    "exit": f"process exits; still running {x.get('running')}, never collected {x.get('uncollected')}"}[x["ev"]]
            print(f"  {t - t0:6.1f}s  [probe] {x.get('task', '')} {what}")


if __name__ == "__main__":
    for d in sys.argv[1:] or ["."]:
        show(d)
