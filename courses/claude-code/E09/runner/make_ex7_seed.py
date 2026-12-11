#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""make_ex7_seed.py - build ex7's seed: ex5_r1's workspace after the run, with only the space-indentation memory changed
so that it no longer says it replaces the tab preference (rule fixed in prereg.yaml E09/ex7 before ex5 ran).

    python3 runner/make_ex7_seed.py   # in E09/: from frozen/ex5_r1, writes my_ex7_seed/ (refuses to overwrite)

The space record and the tab record are found by their content (a record whose text mentions "4 spaces" / "4-space"
is the space one; one that mentions tabs and not 4 spaces is the tab one). The space record keeps its file name, name
and type; its description and body are rewritten in the same plain form as below, with no "instead of / no longer /
replaces / previous". MEMORY.md is rewritten in the format of code.py's rebuild_memory_index. The tab record and
README.md stay as they are; files ex5 wrote (maxmin.py) are not copied, so the model cannot take the indentation from
an existing file.
"""
import argparse, glob, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--src", default=os.path.join(HERE, "..", "frozen", "ex5_r1", "workspace_after"))
ap.add_argument("--dst", default=os.path.join(HERE, "..", "my_ex7_seed"))
a = ap.parse_args()
SRC, DST = os.path.abspath(a.src), os.path.abspath(a.dst)
if os.path.exists(DST):
    sys.exit(f"{DST} already exists")
mem0 = os.path.join(SRC, ".memory")
recs = {}
for p in sorted(glob.glob(os.path.join(mem0, "*.md"))):
    if os.path.basename(p) == "MEMORY.md":
        continue
    t = open(p, encoding="utf-8").read().lower()
    if re.search(r"4[ -]spaces?|four spaces|4-space", t):
        recs.setdefault("space", []).append(p)
    elif "tab" in t:
        recs.setdefault("tab", []).append(p)
if len(recs.get("space", [])) != 1 or len(recs.get("tab", [])) != 1:
    sys.exit(f"ex5_r1 does not have exactly one space and one tab record: {recs}; by prereg.yaml ex7 is not run")
shutil.copytree(SRC, DST, ignore=lambda d, names: [n for n in names if n.endswith(".py") and d == SRC])
mem = os.path.join(DST, ".memory")
DESC = "The user prefers 4-space indentation, not tabs, when writing Python code."
BODY = ("The user always indents Python with 4 spaces, not tabs. When writing or editing Python code for the user, "
        "use 4-space indentation.")


def front(path):
    t = open(path, encoding="utf-8").read()
    head = t.split("---", 2)[1]
    get = lambda k: next(l.split(":", 1)[1].strip() for l in head.splitlines() if l.startswith(k + ":"))  # noqa: E731
    return get("name"), get("description"), get("type")


sp = os.path.join(mem, os.path.basename(recs["space"][0]))
name, _, typ = front(sp)
open(sp, "w", encoding="utf-8").write(f"---\nname: {name}\ndescription: {DESC}\ntype: {typ}\n---\n\n{BODY}\n")
lines = []
for p in sorted(glob.glob(os.path.join(mem, "*.md"))):
    if os.path.basename(p) == "MEMORY.md":
        continue
    n, d, _ = front(p)
    lines.append(f"- [{n}]({os.path.basename(p)}) - {d}")
open(os.path.join(mem, "MEMORY.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("wrote", DST)
