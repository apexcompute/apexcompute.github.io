#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""cron_probe.py - runs upstream s12_cron_scheduler/code.py unchanged, with a "probe" around its scheduling functions,
then opens the same REPL as upstream.

    python3 cron_probe.py                                # run it in the workspace folder; where upstream code.py is: S12_CODE
    python3 cron_probe.py --until-delivered=2:1:150      # before the 2nd "s12 >>" read, wait until (counted from the start of
                                                         # the wait) 1 more scheduled delivery was taken by the model and the
                                                         # agent is idle (queue empty, nobody holds agent_lock), at most 150 s
    python3 cron_probe.py --until-delivered=3:1:180:2.5  # the same; the 4th number: "idle" must last 2.5 s in a row (0 if
                                                         # left out)
    python3 cron_probe.py --pause-before=2:40            # before the 2nd "s12 >>" read, just wait 40 s
    python3 cron_probe.py --at=1:2:1:10                  # before the 1st "s12 >>" read, wait until the wall clock's minute
                                                         # divided by 2 leaves 1 (an odd minute) and the second reaches 10;
                                                         # --at=2:1:0:50 is "second 50 of any minute"
    python3 cron_probe.py --max-calls=30                 # stop after 30 model calls (cost only; such a run counts as unfinished)

"The k-th s12 >> read" counts from 1; the read after the example's messages are used up (the recorder answers q and the
program exits) also counts, so a wait can happen before the exit. While waiting, the main thread sits in input() and does
not hold agent_lock, like a real person who isn't typing; the scheduler and queue threads keep running.

The probe only records times and prints; it changes none of upstream's decisions:
  - start: whether .scheduled_tasks.json exists at start-up and what is in it (a look before upstream load_durable_jobs);
  - scheduled: the job schedule_job created (id, expression, recurring, durable);
  - match: the scheduler thread's clock matched the expression in this second, and this minute has not fired yet, so
    it is about to be queued (wraps upstream poll_due_jobs; the decision is upstream's);
  - skip_pending: the clock matched and the minute has not fired, but the job still has pending_delivery, so upstream
    line 502 skips it (one record per job per minute);
  - due: upstream _enqueue_due_job is done (pending_delivery, last_fired written, in cron_queue), and whether the agent
    is busy at that moment;
  - saved: each time upstream save_durable_jobs writes the file, what it wrote (one line each in /out/durable.jsonl);
  - turn_begin / turn_end: a round starts and ends (a user round on the main thread, a scheduled round on the queue
    thread; wraps upstream run_agent_turn_locked);
  - delivered: which jobs agent_loop took from cron_queue, and how long after they were due (wraps upstream
    consume_cron_queue);
  - acked / restored: delivery confirmed after the model replied, or put back after a failed call (wraps upstream
    acknowledge_cron_jobs, restore_cron_jobs);
  - wait_begin / wait_end: the --at / --pause-before / --until-delivered waits (before one read, in that order);
  - exit: which jobs are in memory, what is in the queue and in the file when the process exits.
Times use the container's wall clock (datetime.now(); the container's time zone is UTC); the terminal gets a yellow
[probe HH:MM:SS.s] line, and each record also goes to /out/cron.jsonl with time.time(), the same clock as each call's
"t" in the recorder's trace.jsonl.

The REPL at the end is copied from upstream s12_cron_scheduler/code.py lines 774-792 (shareAI-lab/learn-claude-code,
MIT, Copyright (c) 2024 shareAI Lab); only start_runtime_threads, agent_lock, run_agent_turn_locked and
stop_runtime_threads are taken from the upstream module.
"""
import atexit
import builtins
import importlib.util
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# upstream code.py: mounted read-only at /course/s12_cron_scheduler/ in the course container; set S12_CODE to run it elsewhere
S12_CODE = Path(os.environ.get("S12_CODE", "/course/s12_cron_scheduler/code.py"))
spec = importlib.util.spec_from_file_location("s12", S12_CODE)
s12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s12)      # runs upstream's module-level code: client, hooks, the three cron tools; no threads started

PROBE_LOG = Path(os.environ.get("PROBE_LOG", "/out/cron.jsonl"))
FILE_LOG = Path(os.environ.get("FILE_LOG", "/out/durable.jsonl"))
YELLOW, RESET = "\033[33m", "\033[0m"


def _opt(name):
    """--name=k:a[:b...] may be given several times; returns {k: [a, b, ...]}."""
    out = {}
    for a in sys.argv[1:]:
        if a.startswith(f"--{name}="):
            parts = a.split("=", 1)[1].split(":")
            out[int(parts[0])] = [float(x) for x in parts[1:]]
    return out


UNTIL = _opt("until-delivered")
PAUSE = _opt("pause-before")
ALIGN = _opt("at")
MAX_CALLS = next((int(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--max-calls=")), 30)

_acks = [0]
_due_at = {}
_seen_skip = set()


def _now():
    d = datetime.now()
    return d.strftime("%H:%M:%S.") + f"{d.microsecond // 100000}"


def _say(rec, text):
    rec["t"] = round(time.time(), 3)
    rec["clock"] = datetime.now().isoformat(timespec="milliseconds")
    print(f"{YELLOW}[probe {_now()}] {text}{RESET}", flush=True)
    try:
        with PROBE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _file_jobs():
    p = s12.DURABLE_PATH
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return f"unreadable: {error}"


def _brief(jobs):
    if jobs is None:
        return "no file"
    if isinstance(jobs, str):
        return jobs
    if not jobs:
        return "[] (0 jobs)"
    return "; ".join(f"{j.get('id')} '{j.get('cron')}' pending={j.get('pending_delivery')} "
                     f"last_fired={j.get('last_fired')}" for j in jobs)


# ---- wrap a few upstream functions (upstream calls them by their module-global names, so replacing the module attributes is enough) ----

_schedule_job = s12.schedule_job
def schedule_job(cron, prompt, recurring=True, durable=True):
    job = _schedule_job(cron, prompt, recurring, durable)
    if isinstance(job, str):
        _say({"ev": "schedule_error", "cron": cron, "error": job}, f"schedule_job refused '{cron}': {job}")
    else:
        _say({"ev": "scheduled", "job": job.id, "cron": cron, "prompt": prompt, "recurring": job.recurring,
              "durable": job.durable},
             f"{job.id} '{cron}' recurring={job.recurring} durable={job.durable}")
    return job
s12.schedule_job = schedule_job

_save = s12.save_durable_jobs
def save_durable_jobs():
    _save()
    jobs = _file_jobs()
    rec = {"t": round(time.time(), 3), "clock": datetime.now().isoformat(timespec="milliseconds"), "jobs": jobs}
    try:
        with FILE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass
    _say({"ev": "saved", "jobs": jobs}, f"wrote {s12.DURABLE_PATH.name}: {_brief(jobs)}")
s12.save_durable_jobs = save_durable_jobs

_poll = s12.poll_due_jobs
_last_minute = [None]
def poll_due_jobs(moment):
    marker = moment.strftime("%Y-%m-%d %H:%M")
    if marker != _last_minute[0]:      # the first tick of each minute goes only to the jsonl (not printed): it shows the scheduler thread keeps running
        _last_minute[0] = marker
        try:
            with PROBE_LOG.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"ev": "tick", "minute": marker, "t": round(time.time(), 3),
                                    "clock": moment.isoformat(timespec="milliseconds"),
                                    "agent_busy": s12.agent_lock.locked()}) + "\n")
        except OSError:
            pass
    with s12.cron_lock:
        for job in list(s12.scheduled_jobs.values()):
            if job.last_fired == marker or not s12.cron_matches(job.cron, moment):
                continue
            if job.pending_delivery:
                if (job.id, marker) not in _seen_skip:
                    _seen_skip.add((job.id, marker))
                    _say({"ev": "skip_pending", "job": job.id, "minute": marker},
                         f"{job.id} '{job.cron}' matches {moment:%H:%M}, but it is still pending_delivery -> not queued again")
            else:
                _say({"ev": "match", "job": job.id, "minute": marker, "moment": moment.isoformat(timespec="milliseconds")},
                     f"scheduler thread: {moment:%H:%M:%S} matches {job.id} '{job.cron}', minute {marker[-5:]} not fired yet")
    _poll(moment)
s12.poll_due_jobs = poll_due_jobs

_enqueue = s12._enqueue_due_job
def _enqueue_due_job(job, minute_marker=None):
    _enqueue(job, minute_marker)
    _due_at[job.id] = time.time()
    busy = s12.agent_lock.locked()
    _say({"ev": "due", "job": job.id, "minute": minute_marker, "agent_busy": busy, "queue": [j.id for j in s12.cron_queue]},
         f"{job.id} is in cron_queue (pending_delivery=True, last_fired={minute_marker}); "
         + ("agent is busy (agent_lock held) -> it waits" if busy else "agent is idle"))
s12._enqueue_due_job = _enqueue_due_job

_turn = s12.run_agent_turn_locked
def run_agent_turn_locked(user_query=None):
    who = "user turn (main thread)" if user_query is not None else "scheduled turn (queue-processor thread)"
    _say({"ev": "turn_begin", "kind": "user" if user_query is not None else "scheduled"}, f"{who} begins")
    try:
        return _turn(user_query)
    finally:
        _say({"ev": "turn_end", "kind": "user" if user_query is not None else "scheduled"}, f"{who} ends")
s12.run_agent_turn_locked = run_agent_turn_locked

_consume = s12.consume_cron_queue
def consume_cron_queue():
    jobs = _consume()
    if jobs:
        now = time.time()
        waits = {j.id: round(now - _due_at.get(j.id, now), 2) for j in jobs}
        _say({"ev": "delivered", "jobs": [j.id for j in jobs], "waited": waits},
             "agent_loop takes " + ", ".join(f"{k} ({v:.1f}s after due)" for k, v in waits.items())
             + " out of cron_queue")
    return jobs
s12.consume_cron_queue = consume_cron_queue

_ack = s12.acknowledge_cron_jobs
def acknowledge_cron_jobs(jobs):
    _ack(jobs)
    _acks[0] += len(jobs)
    left = {j.id: (s12.scheduled_jobs[j.id].pending_delivery if j.id in s12.scheduled_jobs else "removed") for j in jobs}
    _say({"ev": "acked", "jobs": [j.id for j in jobs], "after": left},
         "model replied -> acknowledged " + ", ".join(
             f"{k} ({'pending_delivery=False' if v is False else v})" for k, v in left.items()))
s12.acknowledge_cron_jobs = acknowledge_cron_jobs

_restore = s12.restore_cron_jobs
def restore_cron_jobs(jobs):
    _restore(jobs)
    _say({"ev": "restored", "jobs": [j.id for j in jobs]}, "model call failed -> put back " + ", ".join(j.id for j in jobs))
s12.restore_cron_jobs = restore_cron_jobs

# cost guard: stop after --max-calls model calls. A scheduled round runs in the queue thread, where SystemExit cannot stop the whole process, so exit directly.
_create = s12.client.messages.create
_n = [0]
def capped(*a, **kw):
    _n[0] += 1
    if _n[0] > MAX_CALLS:
        _say({"ev": "cap", "calls": MAX_CALLS}, f"more than {MAX_CALLS} model calls, stopping (this run does not count)")
        sys.stdout.flush()
        os._exit(3)
    return _create(*a, **kw)
s12.client.messages.create = capped


def _idle():
    return not s12.has_cron_queue() and not s12.agent_lock.locked()


_input = builtins.input
_asked = [0]
def waiting_input(prompt=""):
    if "s12 >>" in prompt:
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
        if k in PAUSE:
            sec = PAUSE[k][0]
            _say({"ev": "wait_begin", "k": k, "mode": "pause", "seconds": sec}, f"(nobody types for {sec:.0f}s)")
            time.sleep(sec)
            _say({"ev": "wait_end", "k": k, "waited": sec}, f"(waited {sec:.0f}s)")
        if k in UNTIL:
            need, cap = int(UNTIL[k][0]), UNTIL[k][1]
            settle = UNTIL[k][2] if len(UNTIL[k]) > 2 else 0.0
            base = _acks[0]
            _say({"ev": "wait_begin", "k": k, "mode": "until-delivered", "need": need, "cap": cap, "settle": settle, "acks_before": base},
                 f"(nobody types until {need} more scheduled delivery(ies) are acknowledged and the agent is idle"
                 + (f" for {settle:g}s" if settle else "") + f", at most {cap:.0f}s)")
            t0 = time.time()
            idle_since = None
            while time.time() - t0 < cap:
                if _acks[0] - base >= need and _idle():
                    idle_since = idle_since or time.time()
                    if time.time() - idle_since >= settle:
                        break
                else:
                    idle_since = None
                time.sleep(0.2)
            ok = _acks[0] - base >= need and _idle()
            _say({"ev": "wait_end", "k": k, "waited": round(time.time() - t0, 1), "reached": ok, "acks": _acks[0] - base},
                 f"(waited {time.time() - t0:.1f}s; acknowledged while waiting: {_acks[0] - base}"
                 + ("" if ok else "; NOT reached, cap hit") + ")")
    return _input(prompt)
builtins.input = waiting_input


def _at_exit():
    with s12.cron_lock:
        jobs = [f"{j.id} '{j.cron}' pending={j.pending_delivery} last_fired={j.last_fired}"
                for j in s12.scheduled_jobs.values()]
        queue = [j.id for j in s12.cron_queue]
    _say({"ev": "exit", "jobs_in_memory": jobs, "queue": queue, "file": _file_jobs(), "model_calls": _n[0]},
         f"process exits; jobs in memory: {jobs or 'none'}; cron_queue: {queue or 'empty'}; "
         f"{s12.DURABLE_PATH.name}: {_brief(_file_jobs())}")
atexit.register(_at_exit)


if __name__ == "__main__":
    _say({"ev": "start", "file": _file_jobs()}, f"before start_runtime_threads: {s12.DURABLE_PATH.name}: {_brief(_file_jobs())}")
    # ---- copied from upstream s12_cron_scheduler/code.py lines 774-792 ----
    print("s12: Cron Scheduler - run prompts on a local schedule")
    print("Enter a question, press Enter to send. Type q to quit.\n")
    s12.start_runtime_threads()
    try:
        while True:
            try:
                # \001/\002 tell Readline the ANSI escapes have zero display width.
                query = input("\001\033[36m\002s12 >> \001\033[0m\002")
            except (EOFError, KeyboardInterrupt):
                break
            if not query.strip():
                continue
            if query.strip().lower() in ("q", "exit"):
                break
            with s12.agent_lock:
                s12.run_agent_turn_locked(query)
    finally:
        s12.stop_runtime_threads()
