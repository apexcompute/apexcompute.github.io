#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""compact_probe.py - wrap a "probe" around the compaction pipeline of the upstream s08_context_compact/code.py
(not changed by a single character), then open the same REPL as upstream.

    python3 compact_probe.py                 # run in the workspace folder; S08_CODE below says where upstream code.py is
    python3 compact_probe.py --max-calls=20  # stop after 20 model calls (only to limit the cost; such a run counts as not finished)

What the probe does (read and print only; it changes none of upstream's decisions or numbers):
  Before every model call upstream runs COMPACTOR.prepare() once. The probe wraps prepare and each step it calls
  (tool_result_budget, snip_compact, micro_compact, fit_tool_results, compact_history) and prints one [probe] line:
  how many characters messages has before and after this step (upstream's own estimate_chars), and how many tool
  results this step replaced with "preview + path" or "one line with a path". The same goes, one record per line,
  into /out/probe.jsonl. compact_history, which also runs when the model calls the compact tool, is recorded too.

The REPL at the end is copied from upstream s08_context_compact/code.py lines 599-619 (shareAI-lab/learn-claude-code,
MIT, Copyright (c) 2024 shareAI Lab); only trigger_hooks and agent_loop are taken from the upstream module.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

# upstream code.py: mounted read-only at /course/s08_context_compact/ in the course container; elsewhere point S08_CODE at it
S08_CODE = Path(os.environ.get("S08_CODE", "/course/s08_context_compact/code.py"))
spec = importlib.util.spec_from_file_location("s08", S08_CODE)
s08 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s08)      # runs upstream's module-level code: builds the client and COMPACTOR, registers the hooks

C = s08.COMPACTOR
PROBE_LOG = Path(os.environ.get("PROBE_LOG", "/out/probe.jsonl"))
YELLOW, RESET = "\033[33m", "\033[0m"
_prep = [0]


def _chars(messages):
    return C.estimate_chars(messages)


def _marks(messages):
    """Count the tool results in messages that were already replaced: (<persisted-output> previews, [Earlier tool result saved at ...] path lines)."""
    pre = path = 0
    for m in messages:
        if m.get("role") == "user" and isinstance(m.get("content"), list):
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    c = str(b.get("content", ""))
                    pre += c.startswith("<persisted-output>\n")
                    path += c.startswith("[Earlier tool result saved at ")
    return pre, path


def _say(rec, text):
    print(f"{YELLOW}[probe] {text}{RESET}", flush=True)
    rec["prepare"] = _prep[0]
    try:
        with PROBE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _wrap(name, label):
    orig = getattr(C, name)

    def inner(messages, *a, **kw):
        n0, c0, (p0, q0) = len(messages), _chars(messages), _marks(messages)
        out = orig(messages, *a, **kw)
        n1, c1, (p1, q1) = len(out), _chars(out), _marks(out)
        rec = {"step": name, "msgs_before": n0, "msgs_after": n1, "chars_before": c0, "chars_after": c1,
               "new_previews": p1 - p0, "new_paths": q1 - q0, "new_list": out is not messages}
        extra = []
        if p1 - p0:
            extra.append(f"{p1 - p0} replaced by preview + path")
        if q1 - q0:
            extra.append(f"{q1 - q0} replaced by a path line")
        if n1 != n0:
            extra.append(f"messages {n0} → {n1}")
        _say(rec, f"  {label}: {c0:,} → {c1:,} chars" + (f" ({'; '.join(extra)})" if extra else " (no change)"))
        return out
    setattr(C, name, inner)


_orig_prepare = C.prepare


def prepare(messages, active_request):
    _prep[0] += 1
    c0 = _chars(messages)
    _say({"step": "prepare_in", "msgs": len(messages), "chars": c0},
         f"prepare #{_prep[0]}: in {len(messages)} messages, {c0:,} chars (limit {C.CONTEXT_CHAR_LIMIT:,})")
    out = _orig_prepare(messages, active_request)
    c1 = _chars(out)
    _say({"step": "prepare_out", "msgs": len(out), "chars": c1},
         f"  sent to the model: {len(out)} messages, {c1:,} chars")
    return out


_wrap("tool_result_budget", "① tool_result_budget")
_wrap("snip_compact", "② snip_compact")
_wrap("micro_compact", "③ micro_compact")
_wrap("fit_tool_results", "   fit_tool_results")
_wrap("compact_history", "④ compact_history")
C.prepare = prepare

# Cost guard: stop when model calls (the summary call included) go past --max-calls. SystemExit is not caught by upstream's except Exception.
MAX_CALLS = next((int(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--max-calls=")), None)
if MAX_CALLS:
    _create = s08.client.messages.create
    _n = [0]

    def capped(*a, **kw):
        _n[0] += 1
        if _n[0] > MAX_CALLS:
            print(f"{YELLOW}[probe] more than {MAX_CALLS} model calls, stopping (this run does not count as finished){RESET}", flush=True)
            raise SystemExit(3)
        return _create(*a, **kw)
    s08.client.messages.create = capped


if __name__ == "__main__":
    # ---- copied from upstream s08_context_compact/code.py lines 599-619 ----
    print("s08: Context Compact - archive, reduce, then summarize")
    print("Enter a question, press Enter to send. Type q to quit.\n")
    history = []
    while True:
        try:
            # \001/\002 tell Readline the ANSI escapes have zero display width.
            query = input("\001\033[36m\002s08 >> \001\033[0m\002")
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in ("q", "exit"):
            break
        s08.trigger_hooks("UserPromptSubmit", query)
        history.append({"role": "user", "content": query})
        s08.agent_loop(history, query)
        for block in history[-1]["content"]:
            if getattr(block, "type", None) == "text":
                print(block.text)
        print()
