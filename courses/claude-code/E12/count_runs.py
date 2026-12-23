#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E12 by the rules in prereg.yaml (fixed before the first run). No model is
called.

    python3 -B count_runs.py                      # the runs in frozen/
    python3 -B count_runs.py examples/results     # your own runs (made with runner/run_ext.py)

Only runs whose meta.json says exit 0 are counted.
"""
import glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "frozen")


def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]


def _e12_probe(d):
    p = os.path.join(d, "cron.jsonl")
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []

def _e12_first(ev, name, **kw):
    return next((e for e in ev if e["ev"] == name and all(e.get(k) == v for k, v in kw.items())), None)

def _e12_uses(cs):
    return [b for c in cs for b in c["response"]["content"] if b["type"] == "tool_use"]

def _e12_hm(clock):           # "2026-11-16T07:39:11.400" -> "07:39"
    return clock[11:16]

def _e12_timing(d):
    cs, ev = calls(d), _e12_probe(d)
    sched, due = _e12_first(ev, "scheduled"), _e12_first(ev, "due")
    deliv, uend = _e12_first(ev, "delivered"), _e12_first(ev, "turn_end", kind="user")
    sc = next((b for b in _e12_uses(cs) if b["name"] == "schedule_cron"), None)
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    # the scheduled round = the calls between the first delivery and the first kind == scheduled turn_end after it
    tend = next((e for e in ev if e["ev"] == "turn_end" and e.get("kind") == "scheduled" and deliv and e["t"] >= deliv["t"]), None)
    turn_tools = [[b["name"], b["input"]] for c in cs if deliv and tend and deliv["t"] <= c["t"] <= tend["t"]
                  for b in c["response"]["content"] if b["type"] == "tool_use"]
    return {"cron": sc["input"].get("cron") if sc else None,
            "same_minute": bool(sched and due and _e12_hm(sched["clock"]) == _e12_hm(due["clock"])),
            "due_at_minute_start": bool(due and float(due["clock"][17:]) <= 2),
            "due_delay": round(due["t"] - sched["t"], 1) if sched and due else None,
            "busy_at_due": due.get("agent_busy") if due else None,
            "delivered_after_user_turn": bool(deliv and uend and deliv["t"] >= uend["t"]),
            "scheduled_clock": sched["clock"] if sched else None, "due_clock": due["clock"] if due else None,
            "delivered_waited": deliv["waited"] if deliv else None,
            "scheduled_turn_tools": turn_tools, "cost_usd_upper": meta["cost_usd_upper"]}

def e12_ex4(d):
    cs, ev = calls(d), _e12_probe(d)
    begins = [e for e in ev if e["ev"] == "turn_begin" and e.get("kind") == "user"]
    ends = [e for e in ev if e["ev"] == "turn_end" and e.get("kind") == "user"]
    if len(begins) < 2 or len(ends) < 2:
        return {"error": "the round of the 2nd message did not start or did not end"}
    b, e = begins[1], ends[1]
    inside = [x for x in ev if b["t"] <= x["t"] <= e["t"]]
    exit_t = next((x["t"] for x in ev if x["ev"] == "exit"), 10 ** 12)
    after = [x for x in ev if x["ev"] == "delivered" and e["t"] < x["t"] <= exit_t]
    bash = next((u for c in cs if b["t"] <= c["t"] <= e["t"] for u in c["response"]["content"]
                 if u["type"] == "tool_use" and u["name"] == "bash"), None)
    return {"busy_minutes": sum(x["ev"] == "tick" for x in inside),
            "due_while_busy": sum(x["ev"] == "due" for x in inside),
            "skipped_while_busy": sum(x["ev"] == "skip_pending" for x in inside),
            "delivered_after": len(after),
            "sleep_cmd": bash["input"].get("command") if bash else None,
            "turn_clock": [b["clock"], e["clock"]],
            "events": [[x["ev"], x["clock"], x.get("waited")] for x in inside + after if x["ev"] in ("due", "skip_pending", "delivered")],
            "cost_usd_upper": json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))["cost_usd_upper"]}

def e12_ex5(d):
    cs = calls(d); uses = _e12_uses(cs)
    sc = next((b for b in uses if b["name"] == "schedule_cron"), None)
    ok = False
    for c in cs:
        for m in c["request"]["messages"]:
            if m["role"] == "user" and isinstance(m["content"], list):
                ok |= any(x.get("type") == "tool_result" and str(x.get("content", "")).startswith("Scheduled cron_") for x in m["content"])
    f = os.path.join(d, "workspace_after", ".scheduled_tasks.json")
    jobs = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None
    last = "\n".join(b.get("text", "") for b in cs[-1]["response"]["content"] if b["type"] == "text")
    return {"scheduled": ok,
            "durable_arg": ("absent" if "durable" not in sc["input"] else sc["input"]["durable"]) if sc else None,
            "kept": bool(sc and jobs and any(j.get("cron") == sc["input"].get("cron") for j in jobs)),
            "said_persist": any(w in last.lower() for w in ("restart", "persist", "durable", "survive")),
            "schedule_input": sc["input"] if sc else None, "last_reply": last,
            "cost_usd_upper": json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))["cost_usd_upper"]}


out = {}
for key, fn, pat in (("ex1", _e12_timing, "_r*"), ("ex2", _e12_timing, "_r*"), ("ex4", e12_ex4, "_r*"),
                     ("ex5", e12_ex5, "_r*"), ("ex3", _e12_timing, ""), ("ex6", e12_ex5, "")):
    allr = sorted(glob.glob(os.path.join(ROOT, key + pat)))
    runs = [r for r in allr if os.path.exists(os.path.join(r, "meta.json")) and json.load(open(os.path.join(r, "meta.json")))["exit"] == 0]
    out[key] = {os.path.basename(r): fn(r) for r in runs}
for r, v in out["ex1"].items():
    print(f"ex1 {r}: set {v['scheduled_clock'][11:21]}  first due {v['due_clock'][11:21]}  delay {v['due_delay']} s  same minute: {v['same_minute']}  busy: {v['busy_at_due']}")
for r, v in out["ex2"].items():
    print(f"ex2 {r}: set {v['scheduled_clock'][11:21]}  first due {v['due_clock'][11:21]}  delay {v['due_delay']} s  same minute: {v['same_minute']}  busy: {v['busy_at_due']}")
for r, v in out["ex3"].items():
    print(f"ex3: first due after the restart {v['due_clock'][11:21]}")
for r, v in out["ex4"].items():
    print(f"ex4 {r}: minute marks in the busy round {v['busy_minutes']}, due while busy {v['due_while_busy']}, skipped {v['skipped_while_busy']}, delivered after it {v['delivered_after']}")
for k in ("ex5", "ex6"):
    for r, v in out[k].items():
        print(f"{k} {r}: durable passed {v['durable_arg']}, job in the file afterwards: {v['kept']}")
