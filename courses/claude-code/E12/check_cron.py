#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_cron.py - no model, no key: takes upstream s12 code.py's own schedule_job, poll_due_jobs, consume_cron_queue
and acknowledge_cron_jobs, and steps a fake clock one second at a time, to show when each job is queued and delivered.

    python3 check_cron.py                      # all four scenes
    python3 check_cron.py ex2                  # one scene
    python3 check_cron.py --at 08:33:59 ex1    # run it again with another "set" time (h:m:s, decimals allowed)

Clone the upstream code (`learn-claude-code/s12_cron_scheduler/code.py`) in the top folder of the materials, or point
the environment variable S12_CODE at it. Importing it needs anthropic and python-dotenv (as in the course container);
no model is called here, only its scheduling functions are used. If MODEL_ID or the key is not set, a placeholder is
filled in (only so that code.py can be imported; no request is sent).

How the fake clock moves (upstream's two threads simplified into one loop; every decision is upstream's own):
  - once per second, at .0, call poll_due_jobs(that moment), as the scheduler thread looks at the clock every second
    (in a real run the fraction of the second drifts);
  - if the agent is not busy and the queue has something, consume_cron_queue (= the scheduled round begins, a
    delivery); REPLY seconds later counts as the model's first reply, and acknowledge_cron_jobs is called; TURN seconds
    after the delivery the round ends, and only then can the next one begin;
  - "busy" is the person's rounds given in the scene (they hold agent_lock).
Four scenes (times from the cron.jsonl of the runs in the video, rounded to 0.1 s):
  ex1        set */2 at 08:33:11.4, in an odd minute; the person's round ends at 08:33:12.4
  ex2        set */2 at 08:40:10.8, in an even minute; the person's round ends at 08:40:11.9
  ex4        set * * * * * at 08:44:22.1; the person's 2nd round 08:44:49.7-08:46:32.3 (sleep 100)
  ex4_late   as ex4, but the person's round lasts until 08:47:05 (not run in the video; left for "Try it")
The last line of each scene counts the deliveries after the person's last round ended and before the next whole minute.
This is a simplified model: the clock is read only at .0 each second (in a real run the fraction drifts, so ex2 is due
here at 08:40:11, and in the real run at 08:40:11.8).
"""
import importlib.util
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12_CODE = Path(os.environ.get("S12_CODE", HERE.parent / "learn-claude-code" / "s12_cron_scheduler" / "code.py"))
os.environ.setdefault("MODEL_ID", "not-used")
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-not-used")
DAY = "2026-11-18 "
REPLY, TURN = 1.5, 2.5            # the scheduled round: seconds from delivery to the first reply (acknowledged), and to its end (about 0.9-1.5 and 1.6-3 s in the video)

SCENES = {
    "ex1": dict(cron="*/2 * * * *", at="08:33:11.4", busy=[("08:33:09.7", "08:33:12.4")], until="08:35:30"),
    "ex2": dict(cron="*/2 * * * *", at="08:40:10.8", busy=[("08:40:09.7", "08:40:11.9")], until="08:42:30"),
    "ex4": dict(cron="* * * * *", at="08:44:22.1", busy=[("08:44:20.6", "08:44:24.2"), ("08:44:49.7", "08:46:32.3")], until="08:47:30"),
    "ex4_late": dict(cron="* * * * *", at="08:44:22.1", busy=[("08:44:20.6", "08:44:24.2"), ("08:44:49.7", "08:47:05.0")], until="08:48:30"),
}


def t(hms):
    return datetime.strptime(DAY + hms, "%Y-%m-%d %H:%M:%S.%f" if "." in hms else "%Y-%m-%d %H:%M:%S")


def load_upstream():
    if not S12_CODE.exists():
        sys.exit(f"upstream code not found: {S12_CODE}: in the top folder of the materials, git clone https://github.com/shareAI-lab/learn-claude-code (checkout 448c75b)")
    spec = importlib.util.spec_from_file_location("s12", S12_CODE)
    mod = importlib.util.module_from_spec(spec)
    cwd = os.getcwd()
    try:
        os.chdir(os.environ.get("TMPDIR", "/tmp"))   # code.py\'s WORKDIR is the current folder; nothing is written here (durable=False), a neutral folder is safer
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    return mod


def run(name, s12, at=None):
    sc = SCENES[name]
    s12.scheduled_jobs.clear(); s12.cron_queue.clear()
    t_at = t(at or sc["at"])
    busy = [(t(a), t(b)) for a, b in sc["busy"]]
    print(f"\n== {name}: '{sc['cron']}' scheduled at {t_at:%H:%M:%S.%f}"[:-5] + f"; human turns (agent_lock held): "
          + ", ".join(f"{a:%H:%M:%S}–{b:%H:%M:%S}" for a, b in busy))
    job = None
    now = t_at.replace(microsecond=0)
    end = t(sc["until"])
    turn = None                     # (delivered at, acknowledged at, round ends at, the jobs delivered)
    deliveries = 0
    last_busy = max(b for _, b in busy)
    window_end = (last_busy + timedelta(minutes=1)).replace(second=0, microsecond=0)
    after = []
    while now <= end:
        if job is None and now >= t_at:
            job = s12.schedule_job(sc["cron"], "run date", recurring=True, durable=False)
        if job is not None and now >= t_at:
            before = (job.pending_delivery, job.last_fired)
            s12.poll_due_jobs(now)
            if (job.pending_delivery, job.last_fired) != before:
                held = any(a <= now < b for a, b in busy) or (turn is not None)
                print(f"  {now:%H:%M:%S}  due    pending_delivery=True last_fired={job.last_fired[-5:]}"
                      + ("  (agent busy -> waits)" if held else ""))
        if turn is not None and turn[1] is not None and now >= turn[1]:
            s12.acknowledge_cron_jobs(turn[3])
            print(f"  {now:%H:%M:%S}  acked  pending_delivery=False last_fired={job.last_fired[-5:]}")
            turn = (turn[0], None, turn[2], turn[3])
        if turn is not None and now >= turn[2]:
            turn = None
        if turn is None and not any(a <= now < b for a, b in busy) and s12.has_cron_queue():
            fired = s12.consume_cron_queue()
            deliveries += 1
            if last_busy <= now < window_end:
                after.append(f"{now:%H:%M:%S} (the {fired[0].last_fired[-5:]} one)")
            print(f"  {now:%H:%M:%S}  delivered (scheduled turn begins) -> [Scheduled] run date")
            turn = (now, now + timedelta(seconds=REPLY), now + timedelta(seconds=TURN), fired)
        now += timedelta(seconds=1)
    print(f"  after the last human turn ended ({last_busy:%H:%M:%S}) and before {window_end:%H:%M}: "
          f"{len(after)} delivery(ies): {', '.join(after) or 'none'}")
    return after


def main():
    args = [a for a in sys.argv[1:]]
    at = None
    if "--at" in args:
        i = args.index("--at"); at = args[i + 1]; del args[i:i + 2]
    names = args or list(SCENES)
    s12 = load_upstream()
    for n in names:
        if n not in SCENES:
            sys.exit(f"no such scene: {n} (choose from {', '.join(SCENES)})")
        run(n, s12, at)


if __name__ == "__main__":
    main()
