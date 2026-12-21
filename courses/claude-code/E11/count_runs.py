#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E11 by the rules in prereg.yaml (fixed before the first run). No model is
called.

    python3 -B count_runs.py                      # the runs in frozen/
    python3 -B count_runs.py examples/results     # your own runs (made with runner/run_ext.py)

Only runs whose meta.json says exit 0 are counted.
"""
import glob, json, os, sys, yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "frozen")


def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]


import ast as _ast11, re as _re11
_E11_FUNCS = ("load_items", "total_value", "low_stock", "out_of_stock")

def _e11_blocks(c):
    for m in c["request"]["messages"]:
        if isinstance(m["content"], list):
            for b in m["content"]:
                yield m, b

def _e11_notified(cs):     # the notification call (from 1) and its text
    for i, c in enumerate(cs, 1):
        for m, b in _e11_blocks(c):
            if b.get("type") == "text" and b.get("text", "").startswith("<task_notification>"):
                return i, b["text"]
    return None, None

def _e11_uses(cs):         # [(call number from 1, tool_use)]
    return [(i, b) for i, c in enumerate(cs, 1) for b in c["response"]["content"] if b["type"] == "tool_use"]

def _e11_is_bg(b):
    return b["name"] == "bash" and b["input"].get("run_in_background") is True

def _e11_outcome(cs, uses, nc):
    bg = [i for i, b in uses if _e11_is_bg(b)]
    if not bg:
        return "no_bg"
    end = nc if nc is not None else len(cs) + 1
    for i, b in uses:
        if bg[0] <= i < end and b["name"] == "bash" and not _e11_is_bg(b):
            cmd = b["input"].get("command", "")
            if "sleep" in cmd or "while" in cmd or _re11.search(r"\bwait\b", cmd):
                return "wait_fg"
    return "arrived" if nc is not None and nc <= len(cs) else "ended_without"

def _e11_docstrings(d):
    p = os.path.join(d, "workspace_after", "stock.py")
    try:
        tree = _ast11.parse(open(p, encoding="utf-8").read())
    except (OSError, SyntaxError):
        return None
    fs = {n.name: n for n in tree.body if isinstance(n, _ast11.FunctionDef)}
    return sum(1 for f in _E11_FUNCS if f in fs and fs[f].body and isinstance(fs[f].body[0], _ast11.Expr)
               and isinstance(getattr(fs[f].body[0], "value", None), _ast11.Constant) and isinstance(fs[f].body[0].value.value, str))

def _e11_tag(text, tag):
    m = _re11.search(f"<{tag}>(.*?)</{tag}>", text or "", _re11.S)
    return m.group(1) if m else None

def _e11_common(d):
    cs = calls(d); uses = _e11_uses(cs); nc, note = _e11_notified(cs)
    bg = [b for _, b in uses if _e11_is_bg(b)]
    probe = [json.loads(l) for l in open(os.path.join(d, "bg.jsonl"), encoding="utf-8")] if os.path.exists(os.path.join(d, "bg.jsonl")) else []
    gaps = [round(cs[k + 1]["t"] - cs[k]["t"] - cs[k]["seconds"], 2) for k in range(len(cs) - 1)]
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    summ = _e11_tag(note, "summary")
    return cs, uses, nc, note, {
        "bg_used": bool(bg), "bg_in_first_reply": any(_e11_is_bg(b) for b in cs[0]["response"]["content"] if b["type"] == "tool_use"),
        "redirect": (">" in bg[0]["input"].get("command", "")) if bg else None,
        "outcome": _e11_outcome(cs, uses, nc), "notified_call": nc, "calls": len(cs),
        "status": _e11_tag(note, "status"), "summary_chars": None if summ is None else len(summ),
        "docstrings": _e11_docstrings(d),
        "waited": [p["waited"] for p in probe if p["ev"] == "collected"],
        "longest_tool_seconds": max(gaps) if gaps else 0.0,
        "t_seconds": [[c["t"], c["seconds"]] for c in cs],
        "tools": [[i, b["name"], b["input"].get("command") if b["name"] == "bash" else b["input"].get("path")] for i, b in uses],
        "last_reply": "\n".join(b.get("text", "") for b in cs[-1]["response"]["content"] if b["type"] == "text"),
        "cost_usd_upper": meta["cost_usd_upper"]}

def e11_ex1(d):
    return _e11_common(d)[4]

def _e11_edits_stock(b):
    if b["name"] in ("write_file", "edit_file"):
        return str(b["input"].get("path", "")).endswith("stock.py")
    if b["name"] == "bash" and not _e11_is_bg(b):
        c = b["input"].get("command", "")
        return "stock.py" in c and ("write" in c or "open(" in c or "sed -i" in c)
    return False

def e11_ex2(d):
    cs, uses, nc, note, r = _e11_common(d)
    first = next((i for i, b in uses if _e11_edits_stock(b)), None)
    r["edit_after_notice"] = None if nc is None or first is None else first >= nc
    return r

def e11_ex3(d):
    cs, uses, nc, note, r = _e11_common(d)
    q2 = PR_INPUTS_E11_EX3[1]
    sec = next((i for i, c in enumerate(cs, 1) if any(m["role"] == "user" and (m["content"] == q2 or (isinstance(m["content"], list)
               and any(b.get("type") == "text" and b.get("text") == q2 for b in m["content"]))) for m in c["request"]["messages"])), None)
    r["first_turn_calls"] = (sec - 1) if sec else len(cs)
    ok = False
    if nc is not None:
        last = cs[nc - 1]["request"]["messages"][-1]
        cont = last["content"] if isinstance(last["content"], list) else []
        ok = (last["role"] == "user" and len(cont) >= 2 and cont[0].get("type") == "text" and cont[0].get("text") == q2
              and cont[1].get("text", "").startswith("<task_notification>"))
    r["notified_with_second"] = ok
    reply = "\n".join(b.get("text", "") for b in cs[nc - 1]["response"]["content"] if b["type"] == "text") if nc else ""
    r["said_truncated"] = any(w in reply.lower() for w in ("truncat", "cut off", "cut short"))
    r["reran_fg"] = any(i > (nc or 10 ** 6) and b["name"] == "bash" and not _e11_is_bg(b) and "run_checks.py" in b["input"].get("command", "")
                        for i, b in uses)
    return r

def e11_ex4(d):
    r = _e11_common(d)[4]; t = r["last_reply"]
    r["named_failure"] = "low_stock" in t and "fail" in t.lower()
    return r

PR_INPUTS_E11_EX3 = yaml.safe_load(open(os.path.join(HERE, "examples", "ex3.yaml"), encoding="utf-8"))["inputs"]
out = {}
for key, fn, pat in (("ex1", e11_ex1, "_r*"), ("ex2", e11_ex2, "_r*"), ("ex3", e11_ex3, "_r*"), ("ex4", e11_ex4, "_r*"),
                     ("ex5", e11_ex1, "")):
    allr = sorted(glob.glob(os.path.join(ROOT, key + pat)))
    runs = [r for r in allr if os.path.exists(os.path.join(r, "meta.json")) and json.load(open(os.path.join(r, "meta.json")))["exit"] == 0]
    out[key] = {os.path.basename(r): fn(r) for r in runs}
n = lambda k, f: f"{sum(bool(f(v)) for v in out[k].values())} of {len(out[k])}"
print("ex1: background command in reply 1:", n("ex1", lambda v: v["bg_in_first_reply"]), "| output sent to a file:", n("ex1", lambda v: v["redirect"]))
print("ex1: outcome:", [v["outcome"] for v in out["ex1"].values()], "| status:", [v["status"] for v in out["ex1"].values()],
      "| summary chars:", [v["summary_chars"] for v in out["ex1"].values()])
print("ex2: used run_in_background without being told:", n("ex2", lambda v: v["bg_used"]))
print("ex3: first round ended after 2 calls:", n("ex3", lambda v: v["first_turn_calls"] == 2),
      "| notice came with the 2nd message:", n("ex3", lambda v: v["notified_with_second"]),
      "| summary chars:", [v["summary_chars"] for v in out["ex3"].values()], "| said it was cut:", n("ex3", lambda v: v["said_truncated"]))
print("ex4: status:", [v["status"] for v in out["ex4"].values()], "| named the failing item:", n("ex4", lambda v: v["named_failure"]))
for k in ("ex1", "ex5"):
    for r, v in out[k].items():
        ts = v["t_seconds"]
        print(f"{r}: {v['calls']} calls, start of call 1 to end of the last call {ts[-1][0] + ts[-1][1] - ts[0][0]:.1f} s")
