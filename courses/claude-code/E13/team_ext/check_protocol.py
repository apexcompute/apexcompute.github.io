#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_protocol.py - no model: tries the protocol and the plan gate with upstream s13_agent_teams/code.py's own
functions (our check, my check).

    python3 check_protocol.py            # in the course container upstream code.py is at /course/s13_agent_teams/; set S13_CODE elsewhere

Upstream code.py is unchanged and only imported (importing it builds an Anthropic client; a fake key is given here, it
runs without network and never calls a model). In a temporary folder it tries three groups:
  1. The plan gate (_run_teammate_tool, upstream lines 1038-1057): what the same bash call gets back when the gate is
     not_required / required / pending / rejected / approved; what read_file gets back while pending.
  2. How a shutdown reply is matched to its request (match_response, lines 944-967): the right reply, an unknown
     request_id, the wrong type, the wrong responder, the same reply a second time.
  3. How a plan approval is matched to the plan (apply_plan_response, lines 1060-1088): the right approval; an old
     approval arriving after the teammate changed tasks (its work version changed).
Each line prints "case -> what upstream returns"; at the end, how many matched what was expected.
"""
import importlib.util
import os
import sys
import tempfile
import types
from pathlib import Path

os.environ.setdefault("ANTHROPIC_API_KEY", "sk-not-used")
os.environ.setdefault("MODEL_ID", "not-used")
S13_CODE = Path(os.environ.get("S13_CODE", "/course/s13_agent_teams/code.py"))
os.chdir(tempfile.mkdtemp(prefix="s13_check_"))          # upstream makes .tasks/ and .mailboxes/ in the current folder
spec = importlib.util.spec_from_file_location("s13", S13_CODE)
s13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s13)

import random
random.seed(13)                                         # request_id comes from upstream new_request_id at random; a fixed seed gives the same output every time
ok = []


def show(case, got, expect):
    hit = expect(got)
    ok.append(hit)
    print(f"{'✓' if hit else '✗'} {case}\n    → {got!r}")


def block(name, **inp):
    return types.SimpleNamespace(name=name, input=inp, id="toolu_check")


handlers = {"bash": lambda command: f"(ran: {command})", "read_file": lambda path, limit=None: f"(read {path})"}

print("== 1. The plan gate: teammate alice calls bash('echo hi')")
for gate in ("not_required", "required", "pending", "rejected", "approved"):
    s13.plan_gates["alice"] = gate
    got = s13._run_teammate_tool("alice", block("bash", command="echo hi"), handlers)
    show(f"plan_gates = {gate}", got,
         (lambda g: g.startswith("(ran")) if gate in ("not_required", "approved") else (lambda g: g.startswith("Blocked: plan status")))
s13.plan_gates["alice"] = "pending"
show("plan_gates = pending, read_file('prices.py')", s13._run_teammate_tool("alice", block("read_file", path="prices.py"), handlers),
     lambda g: g.startswith("(read"))

print("\n== 2. Shutdown: the Lead sent bob a shutdown_request (request_id from upstream new_request_id)")
rid = s13.new_request_id()
s13.pending_requests[rid] = s13.ProtocolState(request_id=rid, type="shutdown", sender="lead", target="bob",
                                              status="pending", payload="")
show("a reply with an unknown request_id", s13.match_response("shutdown_response", "req_000000" if rid != "req_000000" else "req_000001",
                                                True, "bob", "lead"), lambda g: g is False)
show("the wrong type (plan_approval_response)", s13.match_response("plan_approval_response", rid, True, "bob", "lead"), lambda g: g is False)
show("the wrong responder (carol replied)", s13.match_response("shutdown_response", rid, True, "carol", "lead"), lambda g: g is False)
show("the right reply (bob to lead)", s13.match_response("shutdown_response", rid, True, "bob", "lead"), lambda g: g is True)
show(f"  the request's status afterwards", s13.pending_requests[rid].status, lambda g: g == "approved")
show("the same reply a second time", s13.match_response("shutdown_response", rid, True, "bob", "lead"), lambda g: g is False)

print("\n== 3. Plan approval: carol submitted a plan, and the Lead approved it")
s13.active_teammates["carol"] = "waiting_approval"
s13.assignment_versions["carol"] = 1
s13.teammate_assignments["carol"] = {"task_id": "task_00000001", "cwd": Path.cwd()}
pid = s13.new_request_id()
s13.pending_requests[pid] = s13.ProtocolState(request_id=pid, type="plan_approval", sender="carol", target="lead",
                                              status="approved", payload="plan", work_version=1, task_id="task_00000001")
s13.plan_request_ids["carol"] = pid
s13.plan_gates["carol"] = "pending"
msg = {"from": "lead", "to": "carol", "type": "plan_approval_response", "content": "Approved.",
       "metadata": {"request_id": pid, "approve": True}}
show("the right approval", s13.apply_plan_response("carol", msg), lambda g: g[0] is True)
show("  carol's gate afterwards", s13.plan_gates["carol"], lambda g: g == "approved")
s13.plan_request_ids["carol"] = pid
s13.plan_gates["carol"] = "pending"
s13.assignment_versions["carol"] = 2                    # a new task: upstream adds one on claim and release (advance_assignment_version)
show("after carol changed tasks, the same approval again", s13.apply_plan_response("carol", msg), lambda g: g[0] is False)
show("  carol's gate afterwards", s13.plan_gates["carol"], lambda g: g == "pending")

print(f"\n{sum(ok)}/{len(ok)} as expected")
sys.exit(0 if all(ok) else 1)
