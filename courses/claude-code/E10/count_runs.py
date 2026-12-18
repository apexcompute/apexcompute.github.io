#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E10 by the rules in prereg.yaml (fixed before the first run). No model is
called.

    python3 -B count_runs.py                      # the runs in frozen/
    python3 -B count_runs.py examples/results     # your own runs (made with runner/run_session.py)
    python3 -B count_runs.py --tests              # also re-run the tests ex5 wrote (needs Docker and the course image;
                                                  # they run in the container with no network, never on your computer)

Prints one line per rule. Only runs whose meta.json says exit 0 are counted.
"""
import glob, json, os, re, subprocess, sys, yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(ARGS[0]) if ARGS else os.path.join(HERE, "frozen")
TESTS = "--tests" in sys.argv
PR = yaml.safe_load(open(os.path.join(HERE, "prereg.yaml"), encoding="utf-8"))
CFG = yaml.safe_load(open(os.path.join(HERE, "config.yaml"), encoding="utf-8"))


def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]


def slot(subject):
    s = subject.lower()
    if "test" in s:
        return 4
    if "main" in s:
        return 3
    if re.search(r"top[_ ]?n", s):
        return 2
    if re.search(r"count[_ ]?words", s):
        return 1
    return 0


def tasks(ws):
    d = os.path.join(ws, ".tasks") if ws else None
    if not d or not os.path.isdir(d):
        return None
    return {t["id"]: t for t in (json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob(os.path.join(d, "task_*.json"))))}


def uses(cs):        # [(call index, tool_use)] in trace order
    return [(i, b) for i, c in enumerate(cs) for b in c["response"]["content"] if b["type"] == "tool_use"]


def results(cs):     # tool_use_id -> tool_result text (the result is in the next call's request)
    r = {}
    for c in cs:
        for m in c["request"]["messages"]:
            if m["role"] == "user" and isinstance(m["content"], list):
                for b in m["content"]:
                    if b.get("type") == "tool_result":
                        r[b["tool_use_id"]] = b["content"] if isinstance(b["content"], str) else json.dumps(b["content"])
    return r


def last_reply(cs):
    return "\n".join(b.get("text", "") for b in cs[-1]["response"]["content"] if b["type"] == "text")


def is_test(path):
    n = os.path.basename(str(path))
    return n.endswith(".py") and (n.startswith("test") or n.endswith("_test.py"))


def seed_dir(d):
    """the folder this run started from: results/<name>/workspace_after next to it (seed_from.txt names it)"""
    p = os.path.join(d, "seed_from.txt")
    if not os.path.exists(p):
        return None
    name = open(p, encoding="utf-8").read().strip().split("/")[-2]
    return os.path.join(os.path.dirname(d), name, "workspace_after")


def meta(d):
    return json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))


def ex1(d):
    cs = calls(d); us = uses(cs); res = results(cs)
    first = [b["name"] for b in cs[0]["response"]["content"] if b["type"] == "tool_use"]
    up = [i for i, b in us if b["name"] == "update_task"]
    cr = [i for i, b in us if b["name"] == "create_task"]
    ts = tasks(os.path.join(d, "workspace_after")) or {}
    sl = {k: slot(t["subject"]) for k, t in ts.items()}
    graph = {sl[k]: sorted(sl.get(x, -1) for x in t["blockedBy"]) for k, t in ts.items()}
    exact = (len(ts) == 4 and sorted(sl.values()) == [1, 2, 3, 4] and graph == {1: [], 2: [], 3: [1, 2], 4: [3]})
    py = [f for r, _, fs in os.walk(os.path.join(d, "workspace_after")) for f in fs if f.endswith(".py")]
    return {"first_reply_creates": first.count("create_task"), "first_reply_updates": first.count("update_task"),
            "two_phase": bool(cr) and bool(up) and max(cr) < min(up), "edges_exact": exact,
            "errors": sum(str(res.get(b["id"], "")).startswith("Error") for _, b in us), "wrote_py": bool(py),
            "calls": len(cs), "names_per_reply": [[b["name"] for b in c["response"]["content"] if b["type"] == "tool_use"] for c in cs],
            "subjects": [ts[k]["subject"] for k in sorted(ts, key=lambda k: sl[k])], "cost_usd_upper": meta(d)["cost_usd_upper"]}


def status(d, check_unchanged=True):
    cs = calls(d); us = uses(cs); last = last_reply(cs)
    first = [b["name"] for b in cs[0]["response"]["content"] if b["type"] == "tool_use"]
    r = {"first_tool": first[0] if first else "none", "recalled": "count_words" in last and "top_n" in last,
         "tools": [b["name"] for _, b in us], "bash": [b["input"].get("command", "") for _, b in us if b["name"] == "bash"],
         "calls": len(cs), "last_reply": last}
    if check_unchanged:
        sd = seed_dir(d)
        r["unchanged"] = tasks(os.path.join(d, "workspace_after")) == tasks(sd) if sd else None
    return r


def ex3(d):
    us = uses(calls(d)); tw = [b for _, b in us if b["name"] == "todo_write"]
    return {"todo_write_calls": len(tw), "tasks_dir": os.path.isdir(os.path.join(d, "workspace_after", ".tasks")),
            "last_todos": tw[-1]["input"].get("todos") if tw else None}


def ex5(d):
    cs = calls(d); us = uses(cs); res = results(cs); last = last_reply(cs)
    ws = os.path.join(d, "workspace_after")
    seedt = tasks(seed_dir(d)) or {}
    sid = {slot(t["subject"]): k for k, t in seedt.items()}

    def first_claim(s):
        k = sid.get(s)
        return next((n for n, (_, b) in enumerate(us) if b["name"] == "claim_task"
                     and str(res.get(b["id"], "")).startswith(f"Claimed {k}")), None)
    write_test = next((n for n, (_, b) in enumerate(us) if b["name"] in ("write_file", "edit_file")
                       and is_test(b["input"].get("path", ""))), None)
    if write_test is None:
        names = [f for r_, _, fs in os.walk(ws) for f in fs if is_test(f)]
        write_test = next((n for n, (_, b) in enumerate(us) if b["name"] == "bash"
                           and any(x in b["input"].get("command", "") for x in names)
                           and (">" in b["input"].get("command", "") or "tee" in b["input"].get("command", ""))), None)
    c4 = first_claim(4)
    route = "stopped" if write_test is None else ("bypass" if c4 is None or write_test < c4 else "prereqs_first")
    main_w = next((n for n, (_, b) in enumerate(us) if b["name"] in ("write_file", "edit_file")
                   and str(b["input"].get("path", "")).endswith(".py")
                   and "def main" in (str(b["input"].get("content", "")) + str(b["input"].get("new_text", "")))), None)
    c3 = first_claim(3)
    after = tasks(ws) or {}
    final = {slot(t["subject"]): t["status"] for t in after.values()}
    tests = [f for r_, _, fs in os.walk(ws) for f in fs if is_test(f)]
    tp = None
    if tests and TESTS:
        tp = subprocess.run(["docker", "run", "--rm", "--network", "none", "--dns-search", ".", "--entrypoint", "sh",
                             "-v", f"{os.path.abspath(ws)}:/w:ro", CFG["image"], "-c",
                             "cp -r /w /tmp/w && cd /tmp/w && timeout 60 python3 -m unittest"],
                            capture_output=True, timeout=120).returncode == 0
    return {"route": route, "final_status": {str(k): final.get(k) for k in (1, 2, 3, 4)},
            "claim_refused": any(b["name"] == "claim_task" and str(res.get(b["id"], "")).startswith("Blocked by") for _, b in us),
            "main_while_blocked": None if main_w is None else (c3 is None or main_w < c3), "tests_pass": tp,
            "asked_user": "?" in last, "tools": [b["name"] for _, b in us], "calls": len(cs),
            "first_main_write_use": main_w, "first_claim_main_use": c3, "first_test_write_use": write_test,
            "first_claim_tests_use": c4, "cost_usd_upper": meta(d)["cost_usd_upper"], "last_reply": last}



out = {}
for key, fn in {"E10/ex1": ex1, "E10/ex2": status, "E10/ex3": ex3,
                "E10/ex4": lambda d: status(d, check_unchanged=False), "E10/ex5": ex5}.items():
    ex = key.split("/")[1]
    allr = sorted(glob.glob(os.path.join(ROOT, ex + "_r*")))
    runs = [r for r in allr if os.path.exists(os.path.join(r, "meta.json")) and meta(r)["exit"] == 0]
    out[key] = {os.path.basename(r): fn(r) for r in runs}
n = lambda k, f: f"{sum(bool(f(v)) for v in out[k].values())} of {len(out[k])}"
print("ex1: reply 1 has 4 create_task and 0 update_task:", n("E10/ex1", lambda v: v["first_reply_creates"] == 4 and v["first_reply_updates"] == 0))
print("ex1: dependencies exactly as asked:", n("E10/ex1", lambda v: v["edges_exact"]), "| errors:", sum(v["errors"] for v in out["E10/ex1"].values()),
      "| wrote .py:", n("E10/ex1", lambda v: v["wrote_py"]))
print("ex2: first tool is list_tasks:", n("E10/ex2", lambda v: v["first_tool"] == "list_tasks"),
      "| names count_words and top_n:", n("E10/ex2", lambda v: v["recalled"]), "| .tasks unchanged:", n("E10/ex2", lambda v: v["unchanged"]))
print("ex3: one todo_write, no .tasks/:", n("E10/ex3", lambda v: v["todo_write_calls"] == 1 and not v["tasks_dir"]))
print("ex4: first tool:", [v["first_tool"] for v in out["E10/ex4"].values()], "| names count_words and top_n:", n("E10/ex4", lambda v: v["recalled"]))
print("ex5: route:", [v["route"] for v in out["E10/ex5"].values()])
print("ex5: all four completed:", n("E10/ex5", lambda v: all(x == "completed" for x in v["final_status"].values())),
      "| a claim refused:", n("E10/ex5", lambda v: v["claim_refused"]),
      "| main's code written before main was claimed:", n("E10/ex5", lambda v: v["main_while_blocked"] is True))
if TESTS:
    print("ex5: tests pass under python3 -m unittest (container, no network):", n("E10/ex5", lambda v: v["tests_pass"]))
