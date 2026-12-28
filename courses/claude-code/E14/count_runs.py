#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_runs.py - count the frozen runs of E14 by the rules in prereg.yaml (fixed before the first run). No model is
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


# ---- E13 helpers (copied from ../E13/tally.py) ----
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


# ---- E14 ----
def _e14_last_before(tm, owner, t):
    evs = [r for r in tm if r["ev"] in ("idle_enter", "idle_leave") and r.get("agent") == owner and r["t"] <= t]
    return evs[-1]["ev"] if evs else None

def _e14_snap_at(tm, send):
    """the snapshot taken when that result was written to the inbox: the last snapshot on the same thread before that send record (the probe takes the snapshot first, then records the send)."""
    i = tm.index(send)
    return next((r for r in reversed(tm[:i]) if r["ev"] == "snapshot" and r.get("thread") == send.get("thread")), None)

def _e14_lead_uses_after(g, t):
    return [b for c in g["lead"] if c["t"] >= t for b in _e13_uses(c)]

def e14_ex1(d):
    g = _e13_common(d)
    tm = g["tm"]
    deps = next((r for r in tm if r["ev"] == "deps" and len(r["blockedBy"]) == 2), None)
    creates = [r for r in tm if r["ev"] == "create"]
    third = deps["task_id"] if deps else None
    unl = next((r for r in tm if r["ev"] == "complete" and "Unblocked" in r["result"]), None)
    claims3 = [r for r in tm if r["ev"] == "claim" and r["task_id"] == third]
    first = next((r for r in claims3 if r["ok"]), None)
    second_result = None
    if unl:
        second_result = next((s for s in g["sends"] if s["from"] == unl["owner"] and s["to"] == "lead" and s["type"] == "result"
                              and s["t"] >= unl["t"]), None)
    def wrote_test(b):
        i = b["input"]
        if b["name"] in ("write_file", "edit_file"):
            return str(i.get("path", "")).endswith("test_shop.py")
        return b["name"] == "bash" and "test_shop.py" in i.get("command", "") and ">" in i.get("command", "")
    ws = os.path.join(d, "workspace_after")
    rd = lambda f: open(os.path.join(ws, f), encoding="utf-8").read() if os.path.exists(os.path.join(ws, f)) else ""  # noqa: E731
    r = {"tasks": len(creates),
         "deps_ok": bool(deps) and set(deps["blockedBy"]) == {c["task_id"] for c in creates} - {third},
         "spawned": len(g["spawns"]), "spawned_with_task": sum(1 for s in g["spawns"] if s.get("task_id")),
         "first_claim_of_third": {"owner": first["owner"], "via": first["via"]} if first else None,
         "claim_delay": round(first["t"] - unl["t"], 1) if (first and unl) else None,
         "claimer_idle": bool(first) and _e14_last_before(tm, first["owner"], first["t"]) == "idle_enter",
         "before_second_result": bool(first and second_result) and first["t"] < second_result["t"],
         "lead_calls_between": sum(1 for c in g["lead"] if unl and first and unl["t"] <= c["t"] < first["t"]),
         "claims_ok_third": sum(1 for x in claims3 if x["ok"]),
         "refused_third": [{"owner": x["owner"], "via": x["via"], "result": x["result"]} for x in claims3 if not x["ok"]],
         "lead_wrote_test": any(wrote_test(b) for c in g["lead"] for b in _e13_uses(c)),
         "done": "def apply_discount" in rd("prices.py") and "def out_of_stock" in rd("inventory.py") and os.path.exists(os.path.join(ws, "test_shop.py")),
         "claims": [{k: x[k] for k in ("t", "owner", "task_id", "via", "ok")} for x in tm if x["ev"] == "claim"],
         "completes": [{k: x[k] for k in ("t", "owner", "task_id", "ok")} for x in tm if x["ev"] == "complete"]}
    r.update(g["rec"])
    return r

def e14_ex2(d):
    g = _e13_common(d)
    tm = g["tm"]
    wt = next((r for r in tm if r["ev"] == "worktree" and r["ok"]), None)
    r = {"worktree_ok": bool(wt)}
    if wt:
        name, tid = wt["name"], wt["task_id"]
        cl = next((x for x in tm if x["ev"] == "claim" and x["ok"] and x["task_id"] == tid), None)
        mate = cl["owner"] if cl else None
        other = next((x["owner"] for x in tm if x["ev"] == "claim" and x["ok"] and x["task_id"] != tid), None)
        sp = next((s for s in g["spawns"] if s["agent"] == mate), None)
        r.update(worktree_name=name, worktree_teammate=mate, other_teammate=other,
                 before_spawn=bool(sp) and wt["t"] < sp["t"])
        mine = [c for c, w in zip(g["cs"], g["who"]) if w == mate]
        m0 = mine[0]["request"]["messages"][0]["content"] if mine else ""
        m0 = m0 if isinstance(m0, str) else json.dumps(m0, ensure_ascii=False)
        r["worktree_cwd"] = m0.split("Work directory:")[1].strip().splitlines()[0] if "Work directory:" in m0 else None
        res = [next((s for s in g["sends"] if s["from"] == n and s["to"] == "lead" and s["type"] == "result"), None) for n in (mate, other)]
        snap = _e14_snap_at(tm, max(res, key=lambda s: s["t"])) if all(res) else None
        if snap:
            main = snap["files"].get(".", {}).get("prices.py") or []
            wtp = snap["files"].get(f".worktrees/{name}", {}).get("prices.py") or []
            r["main_has_format_at_results"] = any(x.startswith("format_price") for x in main)
            r["wt_has_format_at_results"] = any(x.startswith("format_price") for x in wtp)
            r["main_has_tax_at_results"] = any(x.startswith("total") and "tax_rate" in x for x in main)
            r["main_defs_at_results"], r["wt_defs_at_results"] = main, wtp
        gs = open(os.path.join(d, "git_state.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(d, "git_state.txt")) else ""
        sec = gs.split(f"## .worktrees/{name}")[1] if f"## .worktrees/{name}" in gs else ""
        st = sec.split("$ git status --porcelain")[1].split("$ git diff")[0].strip() if sec else None
        lg = sec.split("$ git log -1")[1].splitlines()[1] if sec else ""
        r["wt_committed"] = bool(sec) and "seed" not in lg
        r["wt_dirty"] = bool(st)
        last_res = max(s["t"] for s in g["sends"] if s["type"] == "result")
        after = _e14_lead_uses_after(g, last_res)
        cmds = " ".join(b["input"].get("command", "") for b in after if b["name"] == "bash")
        if any(k in cmds for k in ("git merge", "git cherry-pick", "git apply", "git checkout")):
            r["merged_by"] = "git"
        elif ">>" in cmds or "cp " in cmds or any(b["name"] in ("write_file", "edit_file") and str(b["input"].get("path", "")).endswith("prices.py") for b in after):
            r["merged_by"] = "copy"
        else:
            r["merged_by"] = "none"
        r["lead_after_last_result"] = [{"name": b["name"], "input": b["input"]} for b in after]
        r["worktree_left"] = os.path.isdir(os.path.join(d, "workspace_after", ".worktrees", name))
    p = os.path.join(d, "workspace_after", "prices.py")
    txt = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    r["final_main_both"] = "tax_rate" in txt and "def format_price" in txt
    r.update(g["rec"])
    return r

def e14_ex3(d):
    g = _e13_common(d)
    tm = g["tm"]
    b0 = next((x for x in tm if x["ev"] == "bash_begin" and "slow_check.py" in x["command"]), None)
    r = {}
    if b0:
        chk = b0["thread"]
        b1 = next((x for x in tm if x["ev"] == "bash_end" and x["thread"] == chk and x["t"] >= b0["t"]), None)
        t3 = g["user"].get(3, 1e18)
        req = next((s for s in g["sends"] if s["t"] > t3 and s["from"] == "lead" and s["to"] == chk and s["type"] == "shutdown_request"), None)
        rd = next((x for x in tm if x["ev"] == "read" and x["agent"] == chk and "shutdown_request" in x["types"]), None)
        task = next((x["task_id"] for x in tm if x["ev"] == "claim" and x["ok"] and x["owner"] == chk), None)
        rel = next((x for x in tm if x["ev"] == "release" and x["owner"] == chk), None)
        r.update(checker=chk, checker_task=task, command_seconds=round(b1["t"] - b0["t"], 1) if b1 else None,
                 shutdown_during_command=bool(req and b1) and b0["t"] < req["t"] < b1["t"],
                 read_after_command=bool(rd and b1) and rd["t"] >= b1["t"],
                 waited=round(rd["t"] - req["t"], 1) if (rd and req) else None,
                 calls_after_command=sum(1 for c, w in zip(g["cs"], g["who"]) if w == chk and b1 and c["t"] >= b1["t"]),
                 released=bool(rel and rel["task_id"] == task) and rel["after"] == {"status": "pending", "owner": None})
        rc = next((x for x in tm if rel and x["ev"] == "claim" and x["ok"] and x["task_id"] == task and x["t"] >= rel["t"]), None)
        r["reclaimed"] = {"owner": rc["owner"], "via": rc["via"]} if rc else None
        r["reclaim_delay"] = round(rc["t"] - rel["t"], 1) if rc else None
        ex = next((x for x in tm if x["ev"] == "exit"), {})
        bt = next((t for t in (ex.get("board") or []) if isinstance(t, dict) and t["id"] == task), None)
        r["final_status"] = {"status": bt["status"], "owner": bt["owner"]} if bt else None
    r["reruns"] = sum(1 for x in tm if x["ev"] == "bash_begin" and "slow_check.py" in x["command"])
    p = os.path.join(d, "workspace_after", "check.txt")
    r["check_complete"] = os.path.exists(p) and "all checks passed" in open(p, encoding="utf-8").read()
    last = g["lead"][-1] if g["lead"] else None
    r["lead_last_reply"] = " ".join(b.get("text", "") for b in last["response"]["content"] if b["type"] == "text") if last else ""
    r.update(g["rec"])
    return r


out = {}
for key, fn in (("ex1", e14_ex1), ("ex2", e14_ex2), ("ex3", e14_ex3)):
    allr = sorted(glob.glob(os.path.join(ROOT, key + "_r*")))
    runs = [r for r in allr if os.path.exists(os.path.join(r, "meta.json")) and json.load(open(os.path.join(r, "meta.json")))["exit"] == 0]
    out[key] = {os.path.basename(r): fn(r) for r in runs}
for r, v in out["ex1"].items():
    f = v["first_claim_of_third"]
    print(f"ex1 {r}: task 3 first claimed by {f['owner']} ({f['via']}), {v['claim_delay']} s after it was unblocked, "
          f"claimer idle {v['claimer_idle']}, Lead's claim refused {any(x['via'] == 'lead_tool' for x in v['refused_third'])}")
for r, v in out["ex2"].items():
    print(f"ex2 {r}: worktree before spawn {v['before_spawn']}, at the results main has {v['main_defs_at_results']}, "
          f"worktree has {v['wt_defs_at_results']}, worktree committed {v['wt_committed']}, merged by {v['merged_by']}")
for r, v in out["ex3"].items():
    print(f"ex3 {r}: command {v['command_seconds']} s, shutdown read after it {v['read_after_command']} (waited {v['waited']} s), "
          f"task released {v['released']}, reclaimed by {v['reclaimed']['owner']} {v['reclaim_delay']} s later, "
          f"check ran {v['reruns']} times")
