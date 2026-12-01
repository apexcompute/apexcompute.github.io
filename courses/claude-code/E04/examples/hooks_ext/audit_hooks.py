# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""audit_hooks.py - the upstream s04_hooks/code.py, not changed by one character, plus two more hooks; then the same REPL.

    python3 audit_hooks.py          # run it in the workspace folder; where the upstream code.py is: S04_CODE below

The two extra hooks (both added with the upstream register_hook, after the upstream ones):
  1. readonly_hook (PreToolUse): when write_file / edit_file would change README.md in the workspace root, it returns a
     message and so blocks the call;
  2. audit_hook (PostToolUse): every time a tool really runs, it appends one JSON line to an audit file (tool name,
     input, how many characters of output).
The audit file is outside the workspace (in the course container: the recorder's output folder /out); the model does
not know it exists.

The REPL at the end is copied from upstream s04_hooks/code.py lines 261-282 (shareAI-lab/learn-claude-code, MIT,
Copyright (c) 2024 shareAI Lab); only trigger_hooks and agent_loop are taken from the upstream module.
"""
import importlib.util
import json
import os
from pathlib import Path

# the upstream code.py: mounted read-only at /course/s04_hooks/ in the course container; elsewhere set S04_CODE
S04_CODE = Path(os.environ.get("S04_CODE", "/course/s04_hooks/code.py"))
spec = importlib.util.spec_from_file_location("s04", S04_CODE)
s04 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s04)      # runs the upstream module-level code: the client, the five upstream hooks

AUDIT_LOG = Path(os.environ.get("AUDIT_LOG", "/out/audit.jsonl"))
PROTECTED = {"README.md"}


def readonly_hook(block):
    """PreToolUse: the file tools may not change README.md in the workspace root."""
    if block.name in ("write_file", "edit_file"):
        target = (s04.WORKDIR / block.input.get("path", "")).resolve()
        if target.parent == s04.WORKDIR.resolve() and target.name in PROTECTED:
            print(f"\033[33m[readonly] {target.name} is protected\033[0m")
            return f"{target.name} is read-only (blocked by readonly_hook)"
    return None


def audit_hook(block, output):
    """PostToolUse: after a tool has run, write one audit line."""
    rec = {"tool": block.name, "input": block.input, "output_chars": len(str(output))}
    with AUDIT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"\033[90m[AUDIT] {block.name} -> {len(str(output))} chars\033[0m")
    return None


s04.register_hook("PreToolUse", readonly_hook)
s04.register_hook("PostToolUse", audit_hook)


if __name__ == "__main__":
    # ---- copied from upstream s04_hooks/code.py lines 261-282 ----
    print("s04: Hooks - extension logic on hooks, loop stays clean")
    print("Enter a question, press Enter to send. Type q to quit.\n")

    history = []
    while True:
        try:
            # \001/\002 tell Readline the ANSI escapes have zero display width.
            query = input("\001\033[36m\002s04 >> \001\033[0m\002")
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in ("q", "exit"):
            break
        s04.trigger_hooks("UserPromptSubmit", query)
        history.append({"role": "user", "content": query})
        s04.agent_loop(history)
        for block in history[-1]["content"]:
            if getattr(block, "type", None) == "text":
                print(block.text)
        print()
