#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_store.py - no model calls: run a few candidate memory records through s09 code.py's own
validate_memory_record + should_store_memory, and see which are stored and which are refused.

These functions and constants are taken from the text of the upstream code.py (with ast, only these few; anthropic is
not imported and no client is built), so if you change code.py, this follows. The upstream repository must be cloned in
the top folder of the materials. Run it in E09/:

    python3 runner/check_store.py                       # with one tab record already stored, six candidates
    python3 runner/check_store.py --code <your edited code.py>
    python3 runner/check_store.py --add '{"name": "...", "type": "user", "scope": "persistent", "description": "...", "body": "..."}'

The stored tab record and candidate 1 (the spaces record after the change of mind) are copied from the extraction
results of frozen/ex1_r1 and frozen/ex5_r1.
"""
import argparse
import ast
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CODE = os.path.join(HERE, "..", "..", "learn-claude-code", "s09_memory", "code.py")   # this file is in E09/runner/
KEEP_FUNCS = ("memory_slug", "_normalized_memory_text", "should_store_memory", "validate_memory_record")
KEEP_NAMES = ("MEMORY_TYPES", "TEMPORARY_MEMORY_MARKERS")

EXISTING = [{"name": "python-tab-indentation", "type": "user",
             "description": "User always indents Python code with tabs, never spaces.",
             "body": "When writing Python for this user, indent with tabs, never spaces. The user explicitly asked for "
                     "this to be remembered."}]
CANDIDATES = [
    ("the spaces record after the change of mind (ex5_r1's extraction)",
     {"name": "python-4-space-indentation", "type": "user", "scope": "persistent",
      "description": "User now indents Python code with 4 spaces instead of tabs, because tabs are too wide in their "
                     "new editor. This replaces the earlier tab preference.",
      "body": "User uses 4-space indentation for Python code. They switched from tabs because tabs render too wide in "
              "their new editor. This supersedes the earlier memory 'python-tab-indentation' (always tabs), so use 4 "
              "spaces in future code."}),
    ("the same correction, keeping the old name",
     {"name": "python-tab-indentation", "type": "user", "scope": "persistent",
      "description": "User now indents Python code with 4 spaces.", "body": "The user switched from tabs to 4 spaces."}),
    ("a limit for this time only, scope current_task",
     {"name": "no-file-changes", "type": "feedback", "scope": "current_task",
      "description": "Don't create or change files.", "body": "The user asked not to create or change any files."}),
    ("the same limit, scope persistent",
     {"name": "no-file-changes", "type": "feedback", "scope": "persistent",
      "description": "Don't create or change files.", "body": "The user asked not to create or change any files."}),
    ("the same limit, written 'for now', scope persistent",
     {"name": "no-file-changes", "type": "feedback", "scope": "persistent",
      "description": "For now, don't create or change files.",
      "body": "The user asked not to create or change any files for now."}),
    ("a type that is not one of the four",
     {"name": "editor-width", "type": "preference", "scope": "persistent",
      "description": "Tabs look too wide in the user's new editor.", "body": "Tabs look too wide in the user's new editor."}),
]


def load(code_path):
    tree = ast.parse(open(code_path, encoding="utf-8").read(), code_path)
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in KEEP_FUNCS)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in KEEP_NAMES for t in n.targets))]
    ns = {"re": re}
    exec(compile(ast.Module(body=keep, type_ignores=[]), code_path, "exec"), ns)
    missing = [f for f in KEEP_FUNCS + KEEP_NAMES if f not in ns]
    if missing:
        raise SystemExit(f"not found in code.py: {missing}")
    return ns


def why(ns, cand, existing):
    """The first check (in should_store_memory's order) that fails, only to print a reason; the function decides."""
    if cand.get("scope") != "persistent":
        return "scope is not persistent"
    if cand.get("type") not in ns["MEMORY_TYPES"]:
        return "type is not one of " + "/".join(ns["MEMORY_TYPES"])
    text = ns["_normalized_memory_text"](f"{cand.get('name', '')}\n{cand.get('description', '')}\n{cand.get('body', '')}")
    hit = [m for m in ns["TEMPORARY_MEMORY_MARKERS"] if m in text]
    if hit:
        return f"has a temporary marker {hit[0]!r}"
    for m in existing:
        if ns["memory_slug"](m["name"]) == ns["memory_slug"](cand["name"]):
            return f"same name as the stored {m['name']}"
        if ns["_normalized_memory_text"](m["description"]) == ns["_normalized_memory_text"](cand["description"]):
            return f"same description as the stored {m['name']}"
        if ns["_normalized_memory_text"](m["body"]) == ns["_normalized_memory_text"](cand["body"]):
            return f"same body as the stored {m['name']}"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default=DEFAULT_CODE)
    ap.add_argument("--add", action="append", default=[], help="one more candidate (JSON)")
    a = ap.parse_args()
    ns = load(a.code)
    print("stored already: " + ", ".join(m["name"] for m in EXISTING))
    print("temporary markers include 'for now':", "for now" in ns["TEMPORARY_MEMORY_MARKERS"])
    print()
    cands = CANDIDATES + [("yours", json.loads(s)) for s in a.add]
    for i, (label, c) in enumerate(cands, 1):
        v = ns["validate_memory_record"](c, require_scope=True)
        ok = v is not None and ns["should_store_memory"](v, EXISTING)
        reason = "validate_memory_record refuses it (a field missing, or type or scope wrong)" if v is None else why(ns, v, EXISTING)
        print(f"{i}. {label}")
        print(f"   name={c.get('name')}  type={c.get('type')}  scope={c.get('scope')}")
        print("   -> " + ("stored" if ok else f"refused: {reason}"))
    print()
    print("Only a stored one is written by code.py's write_memory_file as .memory/<name>.md; the old record is not touched.")


if __name__ == "__main__":
    main()
