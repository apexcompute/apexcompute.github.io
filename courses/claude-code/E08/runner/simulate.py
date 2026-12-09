#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""simulate.py - no model calls: feed a few made-up message lists to upstream COMPACTOR.prepare() and see how much each step changes.

    S08_CODE=<upstream>/s08_context_compact/code.py python3 simulate.py <seed folder seeds/> [scenario ...] [--keep-recent=N]

Scenarios (all of them when none is given):
  two_big    one reply reads two big files (handbook v1.md + v2.md); the model has not seen either result yet
  one_by_one one file per round: 6 station logs, the model answers one sentence each round
  huge_one   one read of a log of about 240,000 characters
  many_small a small conversation of 60 messages (one very short bash result per round)
  long_text  the model wrote many long paragraphs itself (the tool results are all short)
Upstream code.py is not changed by a single character; only the one call that writes the summary goes to a fake client
(it returns a fixed sentence), so no key and no network are needed.
Assistant messages are plain dicts here; in a real run upstream stores SDK objects, which estimate_chars counts with str(),
so real counts are a little higher than these.
"""
import os, sys, tempfile, types
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
KEEP = next((int(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--keep-recent=")), None)
SEEDS = Path(args[0]).resolve() if args else Path(__file__).resolve().parent.parent / "seeds"
WANT = args[1:]
if os.environ.get("S08_CODE"):
    os.environ["S08_CODE"] = str(Path(os.environ["S08_CODE"]).resolve())   # make it absolute: we change directory below
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-simulation-not-a-key")   # the upstream module needs a value to build its client; no request is sent
os.environ.setdefault("MODEL_ID", "simulation")
WORK = Path(tempfile.mkdtemp(prefix="s08sim_"))
os.chdir(WORK)                                    # upstream's .transcripts/ and .task_outputs/ land in this temporary folder
os.environ.setdefault("PROBE_LOG", str(WORK / "probe.jsonl"))
sys.argv = sys.argv[:1]                           # the upstream module and the probe do not read these arguments
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact_probe as P                         # noqa: E402  importing it puts the probe on

if KEEP is not None:                              # for the exercise: change "the most recent seen results stay" (upstream constant KEEP_RECENT_RESULTS = 3)
    P.C.KEEP_RECENT_RESULTS = KEEP
    print(f"(KEEP_RECENT_RESULTS set to {KEEP}, in this simulation only)")
P.C.client = types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **kw: types.SimpleNamespace(
    content=[types.SimpleNamespace(type="text", text="(simulated summary)")])))
_id = [0]


def use(name, **inp):
    _id[0] += 1
    return {"type": "tool_use", "id": f"toolu_sim{_id[0]:03d}", "name": name, "input": inp}


def results(uses, outputs):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": u["id"], "content": o}
                                        for u, o in zip(uses, outputs)]}


def read(rel):
    return (SEEDS / rel).read_text(encoding="utf-8")


def step(msgs, req):
    msgs[:] = P.C.prepare(msgs, req)


def two_big():
    req = "Read handbook/v1.md and handbook/v2.md, then list what changed."
    m = [{"role": "user", "content": req}]
    us = [use("read_file", path="handbook/v1.md"), use("read_file", path="handbook/v2.md")]
    m += [{"role": "assistant", "content": us}, results(us, [read("handbook_project/handbook/v1.md"),
                                                            read("handbook_project/handbook/v2.md")])]
    step(m, req)


def one_by_one():
    req = "Read chapters/ch1.md ... ch6.md one at a time; after each, say in one sentence what it covers."
    m = [{"role": "user", "content": req}]
    for n in range(1, 7):
        step(m, req)                              # before call n
        u = use("read_file", path=f"chapters/ch{n}.md")
        text = {"type": "text", "text": f"ch{n - 1}.md is a monthly station log." if n > 1 else "Reading ch1."}
        m += [{"role": "assistant", "content": [text, u]}, results([u], [read(f"chapters_project/chapters/ch{n}.md")])]
    step(m, req)


def huge_one():
    req = "Read logs/server.log and count the ERROR lines."
    m = [{"role": "user", "content": req}]
    u = use("read_file", path="logs/server.log")
    m += [{"role": "assistant", "content": [u]}, results([u], [read("logs_project/logs/server.log")])]
    step(m, req)


def many_small():
    req = "Check each of the 30 small files one by one."
    m = [{"role": "user", "content": req}]
    for n in range(1, 31):
        u = use("bash", command=f"wc -l f{n}.txt")
        m += [{"role": "assistant", "content": [u]}, results([u], [f"{n} f{n}.txt"])]
        if len(m) >= 49:
            step(m, req)


def long_text():
    req = "Explain each module in detail."
    m = [{"role": "user", "content": req}]
    for n in range(1, 13):
        u = use("bash", command=f"wc -l m{n}.py")
        m += [{"role": "assistant", "content": [{"type": "text", "text": "x" * 4500}, u]},
              results([u], [f"{n * 10} m{n}.py"])]
    step(m, req)


for name in ("two_big", "one_by_one", "huge_one", "many_small", "long_text"):
    if WANT and name not in WANT:
        continue
    print(f"\n===== scenario {name} =====", flush=True)
    globals()[name]()
print("\n(the probe records are in probe.jsonl in a temporary folder)")
