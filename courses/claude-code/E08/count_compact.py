#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""count_compact.py - no model calls: read the runs in frozen/ (or your own runs in examples/results/), one line per run.

    python3 count_compact.py                     # every run in frozen/
    python3 count_compact.py examples/results    # your own runs

Each line: the exit code, model calls (the ones that write summaries included), how many times each step changed
something (probe.jsonl records whose character count changed), how many times [auto compact] was printed, how many
times the model called the compact tool, how many times it read a saved copy back from .task_outputs/, and, when the
API refused a request, at which call and the start of the error. For the handbook runs (ex1*) two more: did any request
that was sent carry both full handbooks at once, and does the last answer name R007, R118 and R231.
The rules are the ones fixed before the first run in the video: a "main-loop request" is a call whose request has tools.
"""
import glob, json, os, re, sys

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def one(d):
    calls = [json.loads(l) for l in open(os.path.join(d, "trace.jsonl"), encoding="utf-8")]
    loop = [c for c in calls if c["request"].get("tools")]
    pp = os.path.join(d, "probe.jsonl")
    probe = [json.loads(l) for l in open(pp, encoding="utf-8")] if os.path.exists(pp) else []
    acted = {}
    for r in probe:
        if r.get("chars_before") is not None and r["chars_after"] != r["chars_before"]:
            acted[r["step"]] = acted.get(r["step"], 0) + 1
    term = [ANSI.sub("", l).strip() for l in open(os.path.join(d, "terminal.log"), encoding="utf-8")]
    err = next((l[l.index("BadRequestError"):][:120] for l in term if "BadRequestError" in l), None)
    uses = [b for c in loop for b in c["response"]["content"] if b["type"] == "tool_use"]
    back = sum(b["name"] == "read_file" and ".task_outputs/" in str(b["input"].get("path", "")) for b in uses)
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    row = {"exit": meta["exit"], "calls": len(calls), "acted": acted,
           "auto_compact": sum(l == "[auto compact]" for l in term),
           "compact_tool": sum(b["name"] == "compact" for b in uses), "read_back": back,
           "refused_at_call": len(calls) + 1 if err else None, "error": err}
    if os.path.basename(d).startswith("ex1"):
        both = False
        for c in loop:
            seen = set()
            for m in c["request"]["messages"]:
                if m["role"] == "user" and isinstance(m["content"], list):
                    for b in m["content"]:
                        t = b.get("content") if b.get("type") == "tool_result" and isinstance(b.get("content"), str) else ""
                        for v in ("v1", "v2"):
                            if len(t) >= 26000 and t.startswith(f"# Warehouse Handbook {v}"):
                                seen.add(v)
            both = both or seen == {"v1", "v2"}
        last = "\n".join(b.get("text", "") for b in loop[-1]["response"]["content"] if b["type"] == "text")
        row.update(both_full_ever=both, all_three=None if err else all(x in last for x in ("R007", "R118", "R231")))
    return row


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen")
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        if os.path.exists(os.path.join(d, "trace.jsonl")):
            print(os.path.basename(d), json.dumps(one(d), ensure_ascii=False))


if __name__ == "__main__":
    main()
