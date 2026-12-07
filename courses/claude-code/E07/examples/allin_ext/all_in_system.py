# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""all_in_system.py - the upstream s07_skill_loading/code.py unchanged; only the skill catalog in the system prompt is
replaced by the full text of the four SKILL.md files, then the REPL runs as upstream.

    python3 all_in_system.py        # run in the workspace folder; where the upstream code.py is: see S07_CODE below

It measures the approach the README's "The Problem" section describes (all instructions in the system prompt from the
start): how many more tokens every round carries. Only catalog()'s return value changes: the rest of the system
prompt, the six tools (load_skill included), the loop and the hooks are upstream's. So for the same request, the
input tokens of the first call minus those of plain s07 are what the full text adds over the catalog.

The REPL at the end is copied from upstream s07_skill_loading/code.py lines 380-401 (shareAI-lab/learn-claude-code,
MIT, Copyright (c) 2024 shareAI Lab); only trigger_hooks and agent_loop are taken from the upstream module.
"""
import importlib.util
import os
from pathlib import Path

# the upstream code.py: mounted read-only at /course/s07_skill_loading/ in the course container; elsewhere set S07_CODE
S07_CODE = Path(os.environ.get("S07_CODE", "/course/s07_skill_loading/code.py"))
spec = importlib.util.spec_from_file_location("s07", S07_CODE)
s07 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s07)      # runs the upstream module-level code: client, skills/ scan, SYSTEM, hooks


def full_catalog():
    """Every skill as its whole SKILL.md, not a name and one line (the same text load_skill returns)."""
    if not s07.SKILL_LOADER.skills:
        return "(no skills found)"
    return "\n\n".join(skill["content"] for skill in s07.SKILL_LOADER.skills.values())


s07.SKILL_LOADER.catalog = full_catalog
s07.SYSTEM = s07.build_system_prompt()   # agent_loop reads the module's SYSTEM on every call


if __name__ == "__main__":
    # ---- copied from upstream s07_skill_loading/code.py lines 380-401 ----
    print("s07: Skill Loading - catalog first, full content on demand")
    print("Enter a question, press Enter to send. Type q to quit.\n")

    history = []
    while True:
        try:
            # \001/\002 tell Readline the ANSI escapes have zero display width.
            query = input("\001\033[36m\002s07 >> \001\033[0m\002")
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in ("q", "exit"):
            break
        s07.trigger_hooks("UserPromptSubmit", query)
        history.append({"role": "user", "content": query})
        s07.agent_loop(history)
        for block in history[-1]["content"]:
            if getattr(block, "type", None) == "text":
                print(block.text)
        print()
