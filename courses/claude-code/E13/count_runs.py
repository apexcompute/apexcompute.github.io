#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E13 by the rules in prereg.yaml (fixed before the first run). No model is
called.

    python3 -B count_runs.py                      # the runs in frozen/
    python3 -B count_runs.py examples/results     # your own runs (made with runner/run_ext.py)

Only runs whose meta.json says exit 0 are counted.
"""
import glob, json, os, re as _re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "frozen")


def calls(d):
    return [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]


def _e13_who(c):
    s = c["request"].get("system", "")
    s = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False)
    if s.startswith("You are a coding agent"):
        return "lead"
    m = _re.match(r"You are '([^']+)'", s)
    return m.group(1) if m else "?"

def _e13_team(d):
    p = os.path.join(d, "team.jsonl")
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []

def _e13_uses(c):
    return [b for b in c["response"]["content"] if b["type"] == "tool_use"]

def _e13_common(d):
    cs, tm = calls(d), _e13_team(d)
    cs = sorted(cs, key=lambda c: c["t"])
    who = [_e13_who(c) for c in cs]
    lead = [c for c, w in zip(cs, who) if w == "lead"]
    user = {r["k"]: r["t"] for r in tm if r["ev"] == "user"}
    spawns = [r for r in tm if r["ev"] == "spawn" and r["ok"]]
    wakes = [r for r in tm if r["ev"] == "wake"]
    sends = [r for r in tm if r["ev"] == "send"]
    protos = [r for r in tm if r["ev"] == "protocol"]
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    exit_ = next((r for r in tm if r["ev"] == "exit"), {})
    return dict(cs=cs, tm=tm, who=who, lead=lead, user=user, spawns=spawns, wakes=wakes, sends=sends, protos=protos,
                rec={"calls": [{"who": w, "t": c["t"], "seconds": c["seconds"], "tools": [b["name"] for b in _e13_uses(c)]}
                               for c, w in zip(cs, who)],
                     "wake_types": [r["types"] for r in wakes], "cost_usd_upper": meta["cost_usd_upper"],
                     "alive_at_exit": exit_.get("teammates")})

def _e13_spawn_turn_end(g):
    """end time of the last Lead call of the spawn round (defined in the prereg comment)."""
    if not g["spawns"]:
        return None
    last_sp = g["spawns"][-1]["t"]
    stop = min([w["t"] for w in g["wakes"] if w["t"] > last_sp] + [g["user"].get(3, 1e18)])
    turn = [c for c in g["lead"] if c["t"] > last_sp and c["t"] < stop]
    return max(c["t"] + c["seconds"] for c in turn) if turn else None

def _e13_shutdown(g):
    return {"shutdown_requested": sum(1 for c in g["lead"] for b in _e13_uses(c) if b["name"] == "request_shutdown"),
            "shutdown_approved": sum(1 for p in g["protos"] if p["matched"] and p["status"] == "approved")}

def e13_ex1(d):
    g = _e13_common(d)
    t2 = g["user"].get(2, 1e18)
    first = [b["name"] for c in g["lead"] if c["t"] < t2 for b in _e13_uses(c)]
    end = _e13_spawn_turn_end(g)
    w1 = g["wakes"][0]["t"] if g["wakes"] else 1e18
    sp0 = g["spawns"][0]["t"] if g["spawns"] else 1e18
    to_lead = [s for s in g["sends"] if s["to"] == "lead"]
    pairs = {}
    for i, s in enumerate(to_lead):
        if s["type"] == "result":
            nxt = next((x for x in to_lead[i + 1:] if x["from"] == s["from"]), None)
            pairs.setdefault(s["from"], []).append(bool(nxt and nxt["type"] == "idle_notification"))
    names = sorted({w for w in g["who"] if w not in ("lead", "?")})
    spans = {n: [(c["t"], c["t"] + c["seconds"]) for c, w in zip(g["cs"], g["who"]) if w == n] for n in names}
    ov = any(a0 < b1 and b0 < a1 for i, x in enumerate(names) for y in names[i + 1:] for a0, a1 in spans[x] for b0, b1 in spans[y])
    ws = os.path.join(d, "workspace_after")
    rd = lambda f: open(os.path.join(ws, f), encoding="utf-8").read() if os.path.exists(os.path.join(ws, f)) else ""  # noqa: E731
    r = {"proposed_first": not any(n in ("create_task", "spawn_teammate") for n in first),
         "spawned": len(g["spawns"]),
         "lead_calls_while_working": None if end is None else sum(1 for c in g["lead"] if end <= c["t"] < w1),
         "polled": any(b["name"] in ("list_teammates", "get_task", "list_tasks") for c in g["lead"] if c["t"] > sp0 for b in _e13_uses(c)),
         "result_then_idle": bool(names) and all(n in pairs and all(pairs[n]) for n in names),
         "wakes": len(g["wakes"]), "events_per_wake": [w["n"] for w in g["wakes"]],
         "overlap": ov,
         "done": "def apply_discount" in rd("prices.py") and "def out_of_stock" in rd("inventory.py")}
    r.update(_e13_shutdown(g)); r.update(g["rec"])
    return r

def e13_ex2(d):
    g = _e13_common(d)
    tm = g["tm"]
    b0 = next((r for r in tm if r["ev"] == "bash_begin" and "slow_check.py" in r["command"]), None)
    r = {"relayed": False}
    if b0:
        chk = b0["thread"]
        b1 = next((r_ for r_ in tm if r_["ev"] == "bash_end" and r_["thread"] == chk and r_["t"] >= b0["t"]), None)
        t3 = g["user"].get(3, 1e18)
        msg = next((s for s in g["sends"] if s["t"] > t3 and s["from"] == "lead" and s["to"] == chk and s["type"] == "message"), None)
        r["checker"] = chk
        if msg:
            r["relayed"] = True
            r["message"] = msg["content"]
            r["during_command"] = bool(b1) and b0["t"] < msg["t"] < b1["t"]
            rd = next((x for x in tm if x["ev"] == "read" and x["agent"] == chk and "message" in x["types"] and x["t"] >= msg["t"]), None)
            idle = [x["t"] for x in tm if x["ev"] == "idle_enter" and x["agent"] == chk]
            nxt_calls = [c for c, w in zip(g["cs"], g["who"]) if w == chk and rd and c["t"] >= rd["t"] - 0.01]
            if not rd:
                r["delivered"] = "never"
            elif b1 and rd["t"] < b1["t"]:
                r["delivered"] = "interrupted"
            elif any(t <= rd["t"] for t in idle if t >= msg["t"]):
                r["delivered"] = "idle"
            else:
                r["delivered"] = "next_call" if (nxt_calls and rd["t"] <= nxt_calls[0]["t"] + 0.01) else "other"
            r["waited"] = round(rd["t"] - msg["t"], 1) if rd else None
            r["cmd_left"] = round(b1["t"] - msg["t"], 1) if b1 else None
            last = nxt_calls[0]["request"]["messages"][-1] if nxt_calls else None
            txt = (last["content"] if isinstance(last["content"], str) else
                   " ".join(b.get("text", "") for b in last["content"] if isinstance(b, dict))) if last else ""
            r["in_next_request"] = bool(last) and last["role"] == "user" and txt.startswith("[Message from lead]")
        if b1:
            r["lead_calls_during_command"] = sum(1 for c in g["lead"] if b0["t"] <= c["t"] < b1["t"])
            r["command_seconds"] = round(b1["t"] - b0["t"], 1)
    p = os.path.join(d, "workspace_after", "check.txt")
    r["title_line"] = os.path.exists(p) and open(p, encoding="utf-8").read().splitlines()[:1] == ["checks:"]
    r.update(g["rec"])
    return r

def e13_ex3(d):
    g = _e13_common(d)
    tm, cs, who = g["tm"], g["cs"], g["who"]
    sp = g["spawns"][0] if g["spawns"] else {}
    name = sp.get("agent")
    mine = [c for c, w in zip(cs, who) if w == name]
    uses = [(c["t"], b) for c in mine for b in _e13_uses(c)]
    req = next((s for s in g["sends"] if s["type"] == "plan_approval_request"), None)
    resp = next((s for s in g["sends"] if s["type"] == "plan_approval_response"), None)
    got = next((x for x in tm if x["ev"] == "read" and x["agent"] == name and "plan_approval_response" in x["types"]), None)
    blocked = sum(1 for c in mine for m in c["request"]["messages"] if m["role"] == "user" and isinstance(m["content"], list)
                  for b in m["content"] if b.get("type") == "tool_result" and str(b.get("content", "")).startswith("Blocked: plan status"))
    tgot = got["t"] if got else 1e18
    rv = next((b for c in g["lead"] for b in _e13_uses(c) if b["name"] == "review_plan"), None)
    r = {"require_plan": bool(sp.get("require_plan")),
         "first_tool": uses[0][1]["name"] if uses else None,
         "blocked": blocked,
         "change_before_approval": any(t < tgot and b["name"] in ("bash", "write_file", "edit_file") for t, b in uses),
         "silent_while_pending": None if not req else not any(
             s["from"] == name and s["type"] in ("result", "idle_notification") and req["t"] <= s["t"] < tgot for s in g["sends"]),
         "same_request_id": bool(req and resp) and req["request_id"] == resp["request_id"],
         "approve": rv["input"].get("approve") if rv else None,
         "lead_alone": 3 not in g["user"],
         "plan": next((b["input"].get("plan") for _, b in uses if b["name"] == "submit_plan"), None),
         "feedback": rv["input"].get("feedback") if rv else None}
    p = os.path.join(d, "workspace_after", "prices.py")
    r["done"] = os.path.exists(p) and "def apply_discount" in open(p, encoding="utf-8").read()
    r.update(_e13_shutdown(g)); r.update(g["rec"])
    return r

out = {}
for key, fn in (("ex1", e13_ex1), ("ex2", e13_ex2), ("ex3", e13_ex3)):
    allr = sorted(glob.glob(os.path.join(ROOT, key + "_r*")))
    runs = [r for r in allr if os.path.exists(os.path.join(r, "meta.json")) and json.load(open(os.path.join(r, "meta.json")))["exit"] == 0]
    out[key] = {os.path.basename(r): fn(r) for r in runs}
for r, v in out["ex1"].items():
    print(f"ex1 {r}: proposed first {v['proposed_first']}, Lead calls while teammates work {v['lead_calls_while_working']}, "
          f"result then idle {v['result_then_idle']}, wakes {v['wakes']} {v['events_per_wake']}")
for r, v in out["ex2"].items():
    print(f"ex2 {r}: written during the command {v.get('during_command')}, read {v.get('delivered')}, "
          f"waited {v.get('waited')} s of a {v.get('command_seconds')} s command, title line {v['title_line']}")
for r, v in out["ex3"].items():
    print(f"ex3 {r}: first tool {v['first_tool']}, changed before approval {v['change_before_approval']}, "
          f"silent while waiting {v['silent_while_pending']}, same request_id {v['same_request_id']}, "
          f"blocked {v['blocked']}, 3rd message typed {not v['lead_alone']}")
