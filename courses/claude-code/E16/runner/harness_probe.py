#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""harness_probe.py - upstream s15_integrated_harness/code.py, not changed by one character, with a "probe" wrapped around a
few of its functions; then the REPL runs as upstream's does.

    python3 harness_probe.py                          # run in the work folder; where upstream code.py is: S15_CODE below
    python3 harness_probe.py --at=1:1:0:5             # before reading "s15 >>" for the 1st time, wait until the wall clock
                                                      # reaches second 5 of a minute (minute mod 1 == 0, i.e. any minute;
                                                      # written as in E12/cron_probe.py)
    python3 harness_probe.py --before-due=2:40:300    # before reading "s15 >>" for the 2nd time, wait until the one-shot
                                                      # scheduled job already set is 40 s from due (the due time is found
                                                      # minute by minute with upstream cron_matches); wait at most 300 s
    python3 harness_probe.py --until-idle=3:300:5:1   # before reading "s15 >>" for the 3rd time, wait until (counting from
                                                      # the start) at least 1 scheduled delivery was acknowledged, no turn is
                                                      # running, cron_queue is empty, no background task is left, every
                                                      # one-shot job was delivered, for 5 s in a row; wait at most 300 s
    python3 harness_probe.py --max-calls=40           # stop after 40 model calls (only to limit cost; a run stopped this
                                                      # way does not count as finished)

"The k-th read of s15 >>" counts from 1; the read after the example's lines run out (the recorder answers q and exits)
counts too, so the probe can wait before exiting. While waiting, the main thread sits in input() without agent_lock, like
a person sitting there not typing; upstream's scheduler thread, background threads and async_event_loop run as usual.

The probe only records times and prints; it changes none of upstream's decisions. One exception, outside upstream: drop_block.py (imported
first) makes every model call ask the API to drop thinking blocks it would refuse, because upstream rewrites the time in
the system prompt on every call (prereg.yaml, addition 4). Each record prints one yellow row in the
terminal, [probe HH:MM:SS.s thread] ..., starting with the episode that covered the mechanism (E03 permissions, E04 hooks,
E09 memory, E11 background, E12 scheduling, ...), and is written to /out/harness.jsonl (with time.time(), the same clock as
the "t" of every call in the recorder's trace.jsonl):
  - turn_begin / turn_end: upstream agent_loop starts and returns (which thread; for a turn async_event_loop started, why
    it woke);
  - cron_scheduled / cron_due / cron_taken / cron_acked / cron_restored: a scheduled job is set, comes due and is queued,
    is taken by agent_loop (on which thread, and whether this turn had already called the model), acknowledged after the
    model replies, put back after a failed call;
  - bg_start / bg_done / bg_delivered: a background task starts, finishes in its thread (upstream background_tasks is
    checked every 0.2 s), and its completion notice is put into messages (together with a tool_result, or alone at the
    start of a turn);
  - round: before each model call in upstream agent_loop (call_llm): how many messages, before and after compaction, how
    many tools in the pool, whether any MCP tools;
  - hook: each upstream trigger_hooks call (event, tool, thread, what it returned; a string from PreToolUse means it was
    stopped);
  - memory_select / memory_extract / memory_consolidate: these three steps of the s09 memory runtime (whether each calls
    the model, what was picked, how many records stored);
  - wait_begin / wait_end: the waits of --at / --before-due / --until-idle above;
  - exit: which scheduled jobs and background tasks are left when the process exits, and how many model calls in all.
Times use the container's wall clock (datetime.now(); the container's time zone is UTC).

The REPL at the end is copied from upstream s15_integrated_harness/code.py lines 3323-3346 (shareAI-lab/learn-claude-code,
MIT, Copyright (c) 2024 shareAI Lab); only the module's names are taken from the upstream module (s15.xxx), and
CLI_ACTIVE is set on the upstream module.
"""
import atexit
import builtins
import importlib.util
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drop_block   # noqa: E402,F401  (E16 only: every call asks the API to drop refused thinking blocks; see drop_block.py)

# upstream code.py: mounted read-only at /course/s15_integrated_harness/ in the course container; it looks for
# s09_memory/code.py one level up, so run_ext.py mounts s09_memory read-only under /course/ too. Elsewhere set S15_CODE.
S15_CODE = Path(os.environ.get("S15_CODE", "/course/s15_integrated_harness/code.py"))
spec = importlib.util.spec_from_file_location("s15", S15_CODE)
s15 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s15)     # upstream module-level code: client, s09 memory runtime, skills, hooks; no threads started

MEM = s15.MEMORY_RUNTIME
PROBE_LOG = Path(os.environ.get("PROBE_LOG", "/out/harness.jsonl"))
YELLOW, RESET = "\033[33m", "\033[0m"


def _opt(name):
    """--name=k:a[:b...] may be given several times; returns {k: [a, b, ...]}."""
    out = {}
    for a in sys.argv[1:]:
        if a.startswith(f"--{name}="):
            parts = a.split("=", 1)[1].split(":")
            out[int(parts[0])] = [float(x) for x in parts[1:]]
    return out


ALIGN = _opt("at")
BEFORE_DUE = _opt("before-due")
UNTIL_IDLE = _opt("until-idle")
MAX_CALLS = next((int(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--max-calls=")), 40)

_lock = threading.Lock()
_state = {"acks": 0, "turns_running": 0, "calls": 0}
_local = threading.local()        # each thread's own "this turn": which model call, who started the turn
_due_at = {}


def _thread():
    t = threading.current_thread()
    if t is threading.main_thread():
        return "main"
    return getattr(_local, "label", None) or t.name


def _now():
    d = datetime.now()
    return d.strftime("%H:%M:%S.") + f"{d.microsecond // 100000}"


def _say(rec, text, show=True):
    rec["t"] = round(time.time(), 3)
    rec["clock"] = datetime.now().isoformat(timespec="milliseconds")
    rec["thread"] = _thread()
    if show:
        print(f"{YELLOW}[probe {_now()} {rec['thread']}] {text}{RESET}", flush=True)
    try:
        with _lock, PROBE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    except OSError:
        pass


def _short(s, n=70):
    s = str(s).replace("\n", " ")
    return s if len(s) <= n else s[:n] + "…"


# ---- a turn: upstream agent_loop (the user's turn on the main thread; turns started by schedule, background or teammate events on the async_event_loop thread) ----

_agent_loop = s15.agent_loop
def agent_loop(messages, context, active_request):
    if threading.current_thread() is not threading.main_thread():
        _local.label = "async"
    _local.round = 0
    _local.turn_start = len(messages)
    with _lock:
        _state["turns_running"] += 1
    why = "user typed a line" if _thread() == "main" else _local.__dict__.get("why", "event")
    _say({"ev": "turn_begin", "why": why, "messages": len(messages)},
         f"E01 loop: agent_loop begins ({why}); messages so far: {len(messages)}")
    try:
        return _agent_loop(messages, context, active_request)
    finally:
        with _lock:
            _state["turns_running"] -= 1
        _say({"ev": "turn_end", "rounds": _local.round, "messages": len(messages)},
             f"E01 loop: agent_loop returns after {_local.round} model call(s) in the loop; messages now: {len(messages)}")
s15.agent_loop = agent_loop

# before async_event_loop starts a turn, look at why it woke (only reads the three upstream things it checks itself)
_consume_lead = s15.consume_lead_inbox
def consume_lead_inbox(route_protocol=True):
    inbox = _consume_lead(route_protocol)
    if threading.current_thread() is not threading.main_thread():
        _local.label = "async"
        with s15.cron_lock:
            cron_n = len(s15.cron_queue)
        bg = s15.has_pending_background()
        reasons = ([f"{cron_n} cron job(s) in cron_queue"] if cron_n else []) + \
                  (["a background task finished"] if bg else []) + \
                  ([f"{len(inbox)} team event(s)"] if inbox else [])
        _local.why = "nobody typed; " + ", ".join(reasons) if reasons else "nothing"
    return inbox
s15.consume_lead_inbox = consume_lead_inbox


# ---- before a model call: compaction, tool pool, system prompt (in the order of upstream agent_loop lines 3181-3188) ----

_prepare = s15.prepare_context
def prepare_context(messages, active_request):
    before, size0 = len(messages), s15.estimate_size(messages)
    out = _prepare(messages, active_request)
    _local.compact = (before, len(messages), size0, s15.estimate_size(messages))
    return out
s15.prepare_context = prepare_context

_call_llm = s15.call_llm
def call_llm(messages, context, tools, state, max_tokens):
    _local.round = getattr(_local, "round", 0) + 1
    b, a, s0, s1 = getattr(_local, "compact", (len(messages),) * 2 + (0, 0))
    names = [t["name"] for t in tools]
    mcp = [n for n in names if n.startswith("mcp__")]
    last = messages[-1] if messages else {}
    reminder = isinstance(last.get("content"), str) and last["content"].startswith("<reminder>")
    _say({"ev": "round", "round": _local.round, "messages": len(messages), "compact": [b, a, s0, s1],
          "tools": len(names), "mcp_tools": mcp, "memory_in_system": bool(context.get("memories")),
          "todo_reminder": reminder, "model": state.current_model},
         f"round {_local.round} of this turn -> call model: E08 compact {b}->{a} messages ({s0}->{s1} chars); "
         f"E15 tool pool {len(names)} tools ({len(mcp)} MCP); E09 memory in system: {'yes' if context.get('memories') else 'no'}"
         + ("; E05 todo reminder appended" if reminder else ""))
    return _call_llm(messages, context, tools, state, max_tokens)
s15.call_llm = call_llm


# ---- hooks and permissions (upstream trigger_hooks; on PreToolUse, permission_hook first, then log_hook) ----

_trigger = s15.trigger_hooks
def trigger_hooks(event, *args):
    result = _trigger(event, *args)
    tool = getattr(args[0], "name", None) if event in ("PreToolUse", "PostToolUse") and args else None
    rec = {"ev": "hook", "event": event, "tool": tool, "result": None if result is None else str(result)}
    if event == "PreToolUse":
        rec["input"] = getattr(args[0], "input", None)
        _say(rec, f"E03/E04 PreToolUse {tool}: " + ("allowed" if result is None else f"BLOCKED -> {_short(result, 90)}"))
    elif event == "PostToolUse":
        _say(rec, f"E04 PostToolUse {tool}", show=False)
    else:
        _say(rec, f"E04 {event} hooks ran", show=False)
    return result
s15.trigger_hooks = trigger_hooks


# ---- scheduled jobs (E12) ----

_schedule = s15.schedule_job
def schedule_job(cron, prompt, recurring=True, durable=True):
    job = _schedule(cron, prompt, recurring, durable)
    if isinstance(job, str):
        _say({"ev": "cron_error", "cron": cron, "error": job}, f"E12 cron: schedule_job refused '{cron}': {job}")
    else:
        _say({"ev": "cron_scheduled", "job": job.id, "cron": cron, "prompt": prompt, "recurring": job.recurring,
              "durable": job.durable, "next_due": str(_next_due(job))},
             f"E12 cron: {job.id} '{cron}' recurring={job.recurring}; next due {_next_due(job):%H:%M:%S}")
    return job
s15.schedule_job = schedule_job

_enqueue = s15._enqueue_due_job
def _enqueue_due_job(job):
    _enqueue(job)
    _due_at[job.id] = time.time()
    with _lock:
        busy = _state["turns_running"] > 0
    _say({"ev": "cron_due", "job": job.id, "turn_running": busy},
         f"E12 cron: scheduler thread put {job.id} into cron_queue; "
         + ("a turn is running right now" if busy else "no turn is running"))
s15._enqueue_due_job = _enqueue_due_job

_consume = s15.consume_cron_queue
def consume_cron_queue():
    jobs = _consume()
    if jobs:
        now = time.time()
        rnd = getattr(_local, "round", 0)
        _say({"ev": "cron_taken", "jobs": [j.id for j in jobs], "after_model_calls_in_turn": rnd,
              "waited": {j.id: round(now - _due_at.get(j.id, now), 2) for j in jobs}},
             "E12 cron: agent_loop took " + ", ".join(j.id for j in jobs) + " from cron_queue at the top of a round; "
             + (f"this turn already called the model {rnd} time(s)" if rnd else "first round of this turn")
             + " -> appends '[Scheduled] ...' as a user message")
    return jobs
s15.consume_cron_queue = consume_cron_queue

_ack = s15.acknowledge_cron_jobs
def acknowledge_cron_jobs(jobs):
    _ack(jobs)
    if jobs:
        with _lock:
            _state["acks"] += len(jobs)
        _say({"ev": "cron_acked", "jobs": [j.id for j in jobs]},
             "E12 cron: model call returned -> acknowledged " + ", ".join(j.id for j in jobs))
s15.acknowledge_cron_jobs = acknowledge_cron_jobs

_restore = s15.restore_cron_jobs
def restore_cron_jobs(jobs):
    _restore(jobs)
    if jobs:
        _say({"ev": "cron_restored", "jobs": [j.id for j in jobs]},
             "E12 cron: model call failed -> put back " + ", ".join(j.id for j in jobs))
s15.restore_cron_jobs = restore_cron_jobs


def _next_due(job, start=None):
    """From now on, minute by minute: the first whole minute for which upstream cron_matches is true (up to two days)."""
    t = (start or datetime.now()).replace(second=0, microsecond=0)
    for _ in range(2 * 24 * 60):
        if s15.cron_matches(job.cron, t) and (start or datetime.now()) <= t + timedelta(seconds=59):
            return t
        t += timedelta(minutes=1)
    return None


# ---- background tasks (E11) ----

_bg_start = s15.start_background_task
def start_background_task(block, handlers):
    bg_id = _bg_start(block, handlers)
    _say({"ev": "bg_start", "bg": bg_id, "command": block.input.get("command")},
         f"E11 background: {bg_id} started in a daemon thread; the loop gets a placeholder tool_result")
    return bg_id
s15.start_background_task = start_background_task

_where = threading.local()
_build = s15.build_user_content
def build_user_content(results):
    _where.v = "appended to the same user message as this round's tool_result(s)"
    try:
        return _build(results)
    finally:
        _where.v = None
s15.build_user_content = build_user_content

_inject_bg = s15.inject_background_notifications
def inject_background_notifications(messages):
    _where.v = "appended as its own user message at the top of a round"
    try:
        return _inject_bg(messages)
    finally:
        _where.v = None
s15.inject_background_notifications = inject_background_notifications

_collect = s15.collect_background_results
def collect_background_results():
    notes = _collect()
    if notes:
        where = getattr(_where, "v", None) or "?"
        _say({"ev": "bg_delivered", "n": len(notes), "where": where, "round": getattr(_local, "round", 0)},
             f"E11 background: {len(notes)} task_notification(s) {where}")
    return notes
s15.collect_background_results = collect_background_results


def _bg_watch():
    seen = {}
    while True:
        time.sleep(0.2)
        with s15.background_lock:
            snap = {k: v["status"] for k, v in s15.background_tasks.items()}
        for k, st in snap.items():
            if seen.get(k) != st and st in ("completed", "failed"):
                with _lock:
                    busy = _state["turns_running"] > 0
                _say({"ev": "bg_done", "bg": k, "status": st, "turn_running": busy},
                     f"E11 background: {k} {st} in its thread; " + ("a turn is running" if busy else "no turn is running"))
            seen[k] = st


# ---- memory (E09; the s09 runtime, loaded by s15 lines 84-102) ----

_select = MEM.select_relevant_memories
def select_relevant_memories(messages, max_items=5):
    n = len(MEM.list_memory_files())
    calls = bool(n and MEM.recent_user_text(messages))      # upstream select_relevant_memories lines 288-290: no records or no user text -> no model call
    picked = _select(messages, max_items)
    _say({"ev": "memory_select", "records": n, "model_call": calls, "picked": picked},
         f"E09 memory: {n} record(s) on disk -> "
         + (f"one model call picked {picked}" if calls else "no model call"))
    return picked
MEM.select_relevant_memories = select_relevant_memories

_extract = MEM.extract_memories
def extract_memories(messages):
    _say({"ev": "memory_extract_begin"}, "E09 memory: turn ended -> extract_memories (one model call)")
    stored = _extract(messages)
    _say({"ev": "memory_extract", "stored": stored}, f"E09 memory: stored {stored} new record(s)")
    return stored
MEM.extract_memories = extract_memories

_consolidate = MEM.consolidate_memories
def consolidate_memories():
    n = _consolidate()
    _say({"ev": "memory_consolidate", "result": n}, f"E09 memory: consolidate_memories -> {n}")
    return n
MEM.consolidate_memories = consolidate_memories


# ---- cost guard: stop after --max-calls model calls (the memory runtime shares upstream's client) ----

_create = s15.client.messages.create
def capped(*a, **kw):
    with _lock:
        _state["calls"] += 1
        n = _state["calls"]
    if n > MAX_CALLS:
        _say({"ev": "cap", "calls": MAX_CALLS}, f"more than {MAX_CALLS} model calls, stopping (this run does not count)")
        sys.stdout.flush()
        os._exit(3)
    return _create(*a, **kw)
s15.client.messages.create = capped


# ---- when to type the next line (the main thread waits in input(), like a person sitting there not typing) ----

def _one_shots():
    with s15.cron_lock:
        return [j for j in s15.scheduled_jobs.values() if not j.recurring]


def _idle():
    with _lock:
        running = _state["turns_running"]
    with s15.cron_lock:
        queued = len(s15.cron_queue)
    with s15.background_lock:
        bg = len(s15.background_tasks)
    return running == 0 and queued == 0 and bg == 0 and not _one_shots()


_input = builtins.input
_asked = [0]
def waiting_input(prompt=""):
    if "s15 >>" in prompt.replace("\001", "").replace("\002", ""):
        _asked[0] += 1
        k = _asked[0]
        if k in ALIGN:
            mod, rem, sec = int(ALIGN[k][0]), int(ALIGN[k][1]), ALIGN[k][2]
            _say({"ev": "wait_begin", "k": k, "mode": "at", "minute_mod": mod, "minute_rem": rem, "second": sec},
                 f"(nobody types until the wall clock is at second {sec:.0f} of a minute whose number % {mod} == {rem})")
            t0 = time.time()
            while time.time() - t0 < mod * 60 + 61:
                d = datetime.now()
                if d.minute % mod == rem and abs(d.second + d.microsecond / 1e6 - sec) <= 0.3:
                    break
                time.sleep(0.1)
            _say({"ev": "wait_end", "k": k, "waited": round(time.time() - t0, 1)}, f"(waited {time.time() - t0:.1f}s)")
        if k in BEFORE_DUE:
            lead, cap = BEFORE_DUE[k][0], BEFORE_DUE[k][1]
            t0 = time.time()
            jobs = _one_shots()
            due = min((d for d in (_next_due(j) for j in jobs) if d), default=None)
            _say({"ev": "wait_begin", "k": k, "mode": "before-due", "lead": lead, "cap": cap, "due": str(due)},
                 f"(nobody types until {lead:.0f}s before the one-shot job is due"
                 + (f" at {due:%H:%M:%S}" if due else ", but there is no one-shot job") + ")")
            if due:
                target = due.timestamp() - lead
                while time.time() < target and time.time() - t0 < cap:
                    time.sleep(0.1)
            _say({"ev": "wait_end", "k": k, "waited": round(time.time() - t0, 1),
                  "seconds_before_due": round(due.timestamp() - time.time(), 1) if due else None},
                 f"(waited {time.time() - t0:.1f}s)")
        if k in UNTIL_IDLE:
            cap, settle = UNTIL_IDLE[k][0], UNTIL_IDLE[k][1]
            need = int(UNTIL_IDLE[k][2]) if len(UNTIL_IDLE[k]) > 2 else 0
            _say({"ev": "wait_begin", "k": k, "mode": "until-idle", "cap": cap, "settle": settle, "need_acks": need},
                 f"(nobody types until >= {need} scheduled delivery(ies) acknowledged and nothing is running or pending "
                 f"for {settle:g}s, at most {cap:.0f}s)")
            t0 = time.time()
            since = None
            while time.time() - t0 < cap:
                if _state["acks"] >= need and _idle():
                    since = since or time.time()
                    if time.time() - since >= settle:
                        break
                else:
                    since = None
                time.sleep(0.2)
            ok = _state["acks"] >= need and _idle()
            _say({"ev": "wait_end", "k": k, "waited": round(time.time() - t0, 1), "reached": ok},
                 f"(waited {time.time() - t0:.1f}s" + ("" if ok else "; NOT reached, cap hit") + ")")
    return _input(prompt)
builtins.input = waiting_input


def _at_exit():
    with s15.cron_lock:
        jobs = [f"{j.id} '{j.cron}' pending={j.pending_delivery}" for j in s15.scheduled_jobs.values()]
        queue = [j.id for j in s15.cron_queue]
    with s15.background_lock:
        bg = {k: v["status"] for k, v in s15.background_tasks.items()}
    _say({"ev": "exit", "jobs": jobs, "queue": queue, "background": bg, "model_calls": _state["calls"]},
         f"process exits; cron jobs: {jobs or 'none'}; cron_queue: {queue or 'empty'}; background: {bg or 'none'}; "
         f"model calls: {_state['calls']}")
atexit.register(_at_exit)


if __name__ == "__main__":
    _say({"ev": "start", "memory_records": [r["filename"] for r in MEM.list_memory_files()],
          "skills": list(s15.SKILL_REGISTRY)},
         f"start: E09 memory records {[r['filename'] for r in MEM.list_memory_files()]}; E07 skills {list(s15.SKILL_REGISTRY)}")
    threading.Thread(target=_bg_watch, daemon=True, name="probe-bg-watch").start()
    # ---- copied from upstream s15_integrated_harness/code.py lines 3323-3346 ----
    s15.CLI_ACTIVE = True
    s15.start_runtime_services()
    print("s15: integrated harness")
    print("Enter a question, press Enter to send. Type q to quit.\n")
    history = []
    context = s15.update_context({}, [])
    session_state = {"active_user_request": "(no active user request)"}
    threading.Thread(target=s15.async_event_loop,
                     args=(history, context, session_state), daemon=True).start()
    while True:
        try:
            query = s15.CONSOLE.ask()
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in ("q", "exit"):
            break
        with s15.agent_lock:
            s15.trigger_hooks("UserPromptSubmit", query)
            turn_start = len(history)
            session_state["active_user_request"] = query
            history.append({"role": "user", "content": query})
            s15.agent_loop(history, context, query)
            context = s15.update_context(context, history)
            s15.print_turn_assistants(history, turn_start)
        print()
