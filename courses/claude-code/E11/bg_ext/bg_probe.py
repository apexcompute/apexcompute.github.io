#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""bg_probe.py - runs upstream s11_background_tasks/code.py unchanged, with a "probe" around its BackgroundManager, then
opens the same REPL as upstream.

    python3 bg_probe.py                          # run it in the workspace folder; where upstream code.py is: S11_CODE below
    python3 bg_probe.py --pause-before-input=40  # from the 2nd message on, wait 40 s before each "s11 >>" answer
                                                 # (a person who steps away for a while and comes back)

The probe only records times and prints; it changes none of upstream's decisions:
  - start: the main thread hands a command to the background (upstream BackgroundManager.start);
  - begin / finished: the background thread starts running it, and finishes and puts the task in the queue waiting
    to be collected (wraps upstream _run; at finished it records upstream's own completed / failed and the length
    of the result);
  - collected: which tasks the main loop collects before it calls the model (wraps upstream collect; upstream also
    prints [background] collected ...);
  - exit: which tasks are still running when the process exits (upstream's atexit then stops their process groups).
Times are time.time(), the same clock as each call's "t" in the recorder's trace.jsonl. One line per event goes to
/out/bg.jsonl, and the terminal gets a yellow [probe] line.

The REPL at the end is copied from upstream s11_background_tasks/code.py lines 526-547 (shareAI-lab/learn-claude-code,
MIT, Copyright (c) 2024 shareAI Lab); only trigger_hooks and agent_loop are taken from the upstream module.
"""
import atexit
import builtins
import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

# upstream code.py: mounted read-only at /course/s11_background_tasks/ in the course container; set S11_CODE to run it elsewhere
S11_CODE = Path(os.environ.get("S11_CODE", "/course/s11_background_tasks/code.py"))
spec = importlib.util.spec_from_file_location("s11", S11_CODE)
s11 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s11)      # runs upstream's module-level code: builds the client, BACKGROUND, registers the hooks and the atexit cleanup

BG = s11.BACKGROUND
PROBE_LOG = Path(os.environ.get("PROBE_LOG", "/out/bg.jsonl"))
YELLOW, RESET = "\033[33m", "\033[0m"
T0 = time.time()
PAUSE = 0.0
for a in sys.argv[1:]:
    if a.startswith("--pause-before-input="):
        PAUSE = float(a.split("=", 1)[1])
_finished_at = {}


def _say(rec, text):
    rec["t"] = round(time.time(), 3)
    print(f"{YELLOW}[probe +{rec['t'] - T0:5.1f}s] {text}{RESET}", flush=True)
    try:
        with PROBE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


_start = BG.start
def start(block):
    task_id = _start(block)
    _say({"ev": "start", "task": task_id, "command": block.input.get("command")},
         f"{task_id} handed to a background thread; the main loop goes on")
    return task_id
BG.start = start

_run = BG._run       # start() uses target=self._run, which looks up the instance attribute first, so wrapping the instance is enough
def run(task_id, command):
    _say({"ev": "begin", "task": task_id}, f"{task_id} thread begins: {command[:60]}")
    _run(task_id, command)
    with BG._lock:
        status = (BG.tasks.get(task_id) or {}).get("status")
        chars = len(BG.results.get(task_id, ""))
    _finished_at[task_id] = time.time()
    _say({"ev": "finished", "task": task_id, "status": status, "result_chars": chars},
         f"{task_id} finished ({status}, {chars} chars); waiting to be collected before the next model call")
BG._run = run

_collect = BG.collect
def collect():
    notes = _collect()
    for n in notes:
        tid = re.search(r"<task_id>(.*?)</task_id>", n).group(1)
        waited = time.time() - _finished_at.get(tid, time.time())
        _say({"ev": "collected", "task": tid, "waited": round(waited, 2), "chars": len(n)},
             f"collected {tid}, {waited:.1f}s after it finished")
    return notes
BG.collect = collect


def _at_exit():
    with BG._lock:
        running = [k for k, v in BG.tasks.items() if v.get("status") == "running"]
        ready = list(BG._ready)
    _say({"ev": "exit", "running": running, "uncollected": ready},
         f"process exits; still running: {running or 'none'}; finished but never collected: {ready or 'none'}")
atexit.register(_at_exit)   # registered after upstream's cleanup, so it runs first: record, then upstream stops the process groups

_input = builtins.input
_asked = [0]
def paused_input(prompt=""):
    if "s11 >>" in prompt:
        _asked[0] += 1
        if PAUSE and _asked[0] >= 2:
            _say({"ev": "pause", "seconds": PAUSE}, f"(the person is away for {PAUSE:.0f}s before typing again)")
            time.sleep(PAUSE)
    return _input(prompt)
builtins.input = paused_input


if __name__ == "__main__":
    # ---- copied from upstream s11_background_tasks/code.py lines 526-547 ----
    print("s11: Background Tasks - explicit background Bash execution")
    print("Enter a question, press Enter to send. Type q to quit.\n")

    history = []
    while True:
        try:
            # \001/\002 tell Readline the ANSI escapes have zero display width.
            query = input("\001\033[36m\002s11 >> \001\033[0m\002")
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in ("q", "exit"):
            break
        s11.trigger_hooks("UserPromptSubmit", query)
        history.append({"role": "user", "content": query})
        s11.agent_loop(history)
        for block in history[-1]["content"]:
            if getattr(block, "type", None) == "text":
                print(block.text)
        print()
