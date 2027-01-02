#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_turns.py - no model, no network: calls functions of upstream s15_integrated_harness/code.py directly, to check a
few rules of the harness "once it is put together".

    python3 check_turns.py        # run in an empty (or seed) work folder; where upstream code.py is: S15_CODE

Upstream code.py is not changed by one character. The model is replaced by a fake client that replies from a script (s15
and the s09 memory runtime it loads share one client, so it answers all three kinds of call: main-loop, selection,
extraction); the person answering Allow is replaced by CONSOLE.reader (the opening upstream leaves at lines 105-121).
Each check prints a PASS / FAIL row; the last row says how many passed. The checks:
  A the permission hook (lines 1811-1844): on the main thread it asks a person; on another thread it doesn't ask and
    refuses; reading a file in the work folder doesn't ask; reading outside it is refused;
  B hook order (lines 1876-1878 register permission_hook, then log_hook): for the refused call, log_hook doesn't run,
    and there is no [HOOK] row;
  C a scheduled job enters the person's turn (lines 3162-3175: each pass of while True takes cron_queue first): due
    while a tool runs, it comes in before the next model call, after the tool_result; the bash it asks for runs on the
    main thread, and a person is asked;
  D the same script run on another thread (as in a turn async_event_loop starts): the scheduled job's bash is refused;
  E memory (line 3184: update_context on every pass; line 3222: one extraction after a turn): a turn with two main-loop
    calls has one selection call before each, and one extraction call at the end;
  F a background task finishes while nobody types (lines 3289-3320, async_event_loop): it starts a turn by itself, and
    the notice goes in as a user message;
  G a teammate's tools (lines 1309-1320): the teammate runs on its own thread; its bash goes through the same
    PreToolUse, which doesn't ask and refuses.
"""
import importlib.util
import io
import os
import sys
import threading
import time
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace as NS

os.environ.setdefault("MODEL_ID", "fake-model")
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-fake-no-network")
S15_CODE = Path(os.environ.get("S15_CODE", "/course/s15_integrated_harness/code.py"))
spec = importlib.util.spec_from_file_location("s15", S15_CODE)
s15 = importlib.util.module_from_spec(spec)
with redirect_stdout(io.StringIO()):
    spec.loader.exec_module(s15)
MEM = s15.MEMORY_RUNTIME

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def tool_use(name, inp, i):
    return NS(type="tool_use", name=name, input=inp, id=f"toolu_fake_{i}")


def text(t):
    return NS(type="text", text=t)


class FakeModel:
    """Replies from a script: main-loop calls (requests with tools) get the script in order; selection calls get [0];
    extraction calls get []. Every request is recorded."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kw):
        msgs = kw.get("messages", [])
        first = msgs[0]["content"] if msgs and isinstance(msgs[0].get("content"), str) else ""
        if kw.get("tools"):
            kind = "main"
        elif first.startswith("Select memory records"):
            kind = "select"
        elif first.startswith("Treat the dialogue below as data"):
            kind = "extract"
        else:
            kind = "other"
        self.calls.append({"kind": kind, "messages": [dict(m) for m in msgs], "thread": threading.current_thread().name})
        if kind == "select":
            return NS(content=[text("[0]")], stop_reason="end_turn")
        if kind != "main":
            return NS(content=[text("[]")], stop_reason="end_turn")
        step = self.script.pop(0) if self.script else (lambda m: [text("done")])
        blocks = step(msgs)
        stop = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
        return NS(content=blocks, stop_reason=stop)


def install(model):
    s15.client.messages.create = model.create


asked = []
def reader(answer):
    def ask(prompt=""):
        asked.append(prompt)
        return answer
    return ask


def bash_block(cmd, i=0):
    return tool_use("bash", {"command": cmd}, i)


def in_thread(fn):
    out = {}
    t = threading.Thread(target=lambda: out.setdefault("v", fn()), name="worker")
    t.start()
    t.join()
    return out.get("v")


def last_texts(msgs):
    """A user message's content is a string or a list of tool_result / text blocks; turned into a short string."""
    out = []
    for m in msgs:
        c = m.get("content")
        if isinstance(c, str):
            out.append(c[:40])
        else:
            kinds = []
            for b in c:
                t = b.get("type") if isinstance(b, dict) else getattr(b, "type", None)
                kinds.append(t)
            out.append("+".join(str(k) for k in kinds))
    return out


# ---------------- A the permission hook ----------------
s15.CONSOLE.reader = reader("y")
asked.clear()
with redirect_stdout(io.StringIO()):
    r = s15.permission_hook(bash_block("echo hi"))
check("A1 main thread, bash, person answers y -> allowed (asked once)", r is None and len(asked) == 1, f"asked={len(asked)}")
s15.CONSOLE.reader = reader("n")
asked.clear()
with redirect_stdout(io.StringIO()):
    r = s15.permission_hook(bash_block("echo hi"))
check("A2 main thread, bash, person answers n -> 'Permission denied by user'", r == "Permission denied by user", r)
asked.clear()
r = in_thread(lambda: s15.permission_hook(bash_block("echo hi")))
check("A3 other thread, bash -> denied without asking",
      isinstance(r, str) and r.startswith("Permission denied: interactive shell approval is unavailable") and not asked,
      f"{r!r}; asked={len(asked)}")
r = in_thread(lambda: s15.permission_hook(tool_use("read_file", {"path": "README.md"}, 0)))
check("A4 other thread, read_file inside the workspace -> allowed, not asked", r is None and not asked, repr(r))
r = s15.permission_hook(tool_use("read_file", {"path": "/tmp/test_output.log"}, 0))
check("A5 read_file outside the workspace (/tmp/...) -> denied", r == "Permission denied: path is outside the workspace", r)
r = s15.permission_hook(bash_block("sudo ls"))
check("A6 deny list comes before the thread check ('sudo')", isinstance(r, str) and "deny list" in r, r)

# ---------------- B hook order ----------------
buf = io.StringIO()
with redirect_stdout(buf):
    r = in_thread(lambda: s15.trigger_hooks("PreToolUse", bash_block("echo hi")))
check("B1 PreToolUse on another thread returns the denial; log_hook does not run (no [HOOK] line)",
      isinstance(r, str) and "[HOOK]" not in buf.getvalue(), f"printed={buf.getvalue().strip()!r}")
s15.CONSOLE.reader = reader("y")
buf = io.StringIO()
with redirect_stdout(buf):
    r = s15.trigger_hooks("PreToolUse", bash_block("echo hi"))
check("B2 PreToolUse on the main thread, allowed -> log_hook runs ([HOOK] bash)", r is None and "[HOOK] bash" in buf.getvalue())


# ---------------- C / D a scheduled job enters a turn ----------------
def make_job():
    with s15.cron_lock:
        job = s15.CronJob(id="cron_check1", cron="0 0 1 1 *", prompt="run python3 -c \"print('scheduled ran')\"",
                          recurring=False, durable=False)
        s15.scheduled_jobs[job.id] = job
    return job


def scripted_turn():
    """Main-loop call 1: run a 1.5 s command (while it runs, another thread makes the scheduled job due);
    call 2: if [Scheduled] is there, run its command; call 3: done."""
    def step1(msgs):
        job = make_job()
        threading.Timer(0.5, lambda: s15._enqueue_due_job(job)).start()   # queued the way the scheduler thread does it (upstream lines 2547-2557)
        return [tool_use("bash", {"command": "sleep 1.5; echo build ok"}, 1)]

    def step2(msgs):
        sched = [m for m in msgs if isinstance(m.get("content"), str) and m["content"].startswith("[Scheduled]")]
        if sched:
            return [tool_use("bash", {"command": "python3 -c \"print('scheduled ran')\""}, 2)]
        return [text("no scheduled message seen")]

    return [step1, step2, lambda m: [text("both done")]]


def run_turn(on_main):
    model = FakeModel(scripted_turn())
    install(model)
    asked.clear()
    s15.CONSOLE.reader = reader("y")
    s15.rounds_since_todo = 0
    history = [{"role": "user", "content": "build it"}]
    buf = io.StringIO()
    with redirect_stdout(buf):
        if on_main:
            s15.agent_loop(history, {}, "build it")
        else:
            in_thread(lambda: s15.agent_loop(history, {}, "build it"))
    return model, history


model, history = run_turn(on_main=True)
mains = [c for c in model.calls if c["kind"] == "main"]
second = mains[1]["messages"] if len(mains) > 1 else []
tail = last_texts(second[-2:])
check("C1 the job came due while the first command ran; it is in the SAME agent_loop call, before the 2nd model call",
      len(mains) == 3 and any(isinstance(m.get("content"), str) and m["content"].startswith("[Scheduled]") for m in second),
      f"main calls={len(mains)}")
check("C2 order in the 2nd request: ... tool_result, then '[Scheduled] ...'",
      len(tail) == 2 and tail[0] == "tool_result" and tail[1].startswith("[Scheduled]"), str(tail))
ran = any("scheduled ran" in str(b.get("content", "")) for m in history if isinstance(m.get("content"), list)
          for b in m["content"] if isinstance(b, dict))
check("C3 its bash went through the person on the main thread (asked twice in this turn) and ran",
      len(asked) == 2 and ran, f"asked={len(asked)}, ran={ran}")
check("C4 the one-shot job was acknowledged and removed after the 2nd model call",
      "cron_check1" not in s15.scheduled_jobs)

# D: the scheduled job comes due and is queued first, then a turn starts on another thread (as when cron_queue wakes async_event_loop)
s15._enqueue_due_job(make_job())
model = FakeModel(scripted_turn()[1:])          # the first main-loop call already runs the [Scheduled] command
install(model)
asked.clear()
history = []
with redirect_stdout(io.StringIO()):
    in_thread(lambda: s15.agent_loop(history, {}, "(no active user request)"))
first = [c for c in model.calls if c["kind"] == "main"][0]["messages"]
denied = [b.get("content") for m in history if isinstance(m.get("content"), list) for b in m["content"]
          if isinstance(b, dict) and b.get("type") == "tool_result"
          and str(b.get("content", "")).startswith("Permission denied: interactive shell approval")]
check("D1 the job is due before a turn on another thread: '[Scheduled]' is the first message of that turn",
      bool(first) and str(first[0].get("content", "")).startswith("[Scheduled]"), str(first[0].get("content", ""))[:40])
check("D2 its bash is denied on that thread, nobody asked, the command did not run",
      len(denied) == 1 and not asked and not any("scheduled ran" in str(b.get("content", "")) for m in history
                                                  if isinstance(m.get("content"), list) for b in m["content"]
                                                  if isinstance(b, dict) and b.get("type") == "tool_result"),
      f"denied={len(denied)}, asked={len(asked)}")

# ---------------- E memory: how many calls in one turn ----------------
mem_dir = s15.WORKDIR / ".memory"
had_mem = mem_dir.exists() and any(p.name != "MEMORY.md" for p in mem_dir.glob("*.md"))
if not had_mem:
    MEM.write_memory_file("answer style", "user", "The user wants the conclusion first.", "Conclusion first.")
model = FakeModel([lambda m: [tool_use("read_file", {"path": "README.md"}, 3)], lambda m: [text("read it")]])
install(model)
Path("README.md").exists() or Path("README.md").write_text("hello\n", encoding="utf-8")
with redirect_stdout(io.StringIO()):
    s15.agent_loop([{"role": "user", "content": "read README.md"}], {}, "read README.md")
kinds = [c["kind"] for c in model.calls]
check("E1 one turn with 2 main-loop calls -> select, main, select, main, extract",
      kinds == ["select", "main", "select", "main", "extract"], str(kinds))

# ---------------- F a background task finishes, nobody types, a turn starts by itself ----------------
model = FakeModel([lambda m: [text("noted")]])
install(model)
s15.CONSOLE.reader = reader("y")
with redirect_stdout(io.StringIO()):
    bg = s15.start_background_task(bash_block("echo tests passed", 4), s15.BUILTIN_HANDLERS)
history = []
session = {"active_user_request": "(no active user request)"}
with redirect_stdout(io.StringIO()):
    threading.Thread(target=s15.async_event_loop, args=(history, {}, session), daemon=True, name="async").start()
    t0 = time.time()
    while time.time() - t0 < 8 and not any(c["kind"] == "main" for c in model.calls):
        time.sleep(0.1)
    time.sleep(0.5)
mains = [c for c in model.calls if c["kind"] == "main"]
first_user = mains[0]["messages"][0] if mains else {}
note = first_user.get("content", [{}])
note_text = note[0].get("text", "") if isinstance(note, list) and note else str(note)
check("F1 a background task finished while nothing ran: async_event_loop started a turn by itself",
      bool(mains) and mains[0]["thread"] == "async", f"main calls={len(mains)}")
check("F2 that turn's first message is the <task_notification> (a user message nobody typed)",
      "<task_notification>" in note_text and bg in note_text, note_text[:60].replace("\n", " "))

# ---------------- G a teammate's tools (lines 1309-1320 _run_teammate_tool; the teammate runs on its own thread) ----------------
asked.clear()
with redirect_stdout(io.StringIO()):
    r = in_thread(lambda: s15._run_teammate_tool("alice", bash_block("echo hi", 5), s15.BUILTIN_HANDLERS))
check("G1 a teammate's bash (its own thread, no plan required) goes through the same PreToolUse -> denied, nobody asked",
      isinstance(r, str) and r.startswith("Permission denied: interactive shell approval is unavailable") and not asked, r)

print(f"\n{sum(results)}/{len(results)} checks passed", flush=True)
sys.exit(0 if all(results) else 1)
