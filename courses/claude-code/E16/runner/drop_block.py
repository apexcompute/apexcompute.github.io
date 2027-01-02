# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""drop_block.py - E16 only: on every model call, ask the API to drop thinking blocks it would otherwise refuse.

Why: upstream s15 code.py line 858 writes "Current time: <now, to the second>" into the system prompt of every call.
A thinking block's signature is bound to the system prompt it was made with, so the next main call is refused with 400
("The block is bound to a different conversation"), and every later one too (prereg.yaml, addition 3).
What: Messages.create (already the recorder's create from runner/lcc_run.py) is wrapped once more, so every request gets
  thinking = {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}
  header    anthropic-beta: thinking-binding-controls-2026-08-01
The model's default for this course (claude-sonnet-5-5) is adaptive thinking already, so only block_binding is new.
The recorder still writes the request as sent (thinking included) to /out/trace.jsonl; each reply then carries
input_transformations, where every dropped block is an entry of type thinking_dropped. Upstream code is not changed;
the shared runner is not changed. Imported by harness_probe.py before upstream code.py is loaded.
"""
from anthropic.resources.messages import Messages

BETA = "thinking-binding-controls-2026-08-01"
_inner = Messages.create


def create(self, *a, **kw):
    th = dict(kw.get("thinking") or {"type": "adaptive"})
    th["block_binding"] = {"prefix_mismatch_behavior": "drop_block"}
    kw["thinking"] = th
    h = dict(kw.get("extra_headers") or {})
    old = h.get("anthropic-beta")
    h["anthropic-beta"] = BETA if not old else (old if BETA in old else f"{old},{BETA}")
    kw["extra_headers"] = h
    return _inner(self, *a, **kw)


Messages.create = create
