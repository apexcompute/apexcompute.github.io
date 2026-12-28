#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_claim.py - no model: tries claiming, release to the task board and worktrees with upstream
s13_agent_teams/code.py's own functions (our check, my check).

    python3 check_claim.py            # in the course container upstream code.py is at /course/s13_agent_teams/; set S13_CODE elsewhere

Upstream code.py is unchanged and only imported (importing it builds an Anthropic client; a fake key is given here, it
runs without network and never calls a model). In a temporary folder it tries six groups:
  1. The same task, 8 threads calling claim_task at once (upstream lines 281-308), 50 rounds: how many claims succeed
     in each round.
  2. The same task, 4 processes calling claim_task at once, 20 rounds: does the file lock inside task_store_lock
     (lines 70-89) hold across processes?
  3. A counter-example (ours, not upstream code): read the task, see that nobody owns it, wait a moment, then write the
     owner, with no lock in between. 8 threads, 50 rounds: how many "think they claimed it" in each round.
  4. What else claim_task refuses: a task that already has an owner, one that is completed, one whose dependencies are
     not done, and a claimer that still has an unfinished task.
  5. When a teammate thread exits (release_teammate_assignment, lines 473-486), where its unfinished task goes; whether
     an idle teammate's scan (lines 1125-1154) sees it again; how the work version changes on claim and release
     (lines 92-110).
  6. Worktrees (lines 341-618, in a temporary git repository): create, bind, the tools' folder after a claim; creating
     one after the task has an owner; whether a change inside the worktree changes the main folder; removal while the
     task is in progress; removal after it is done but with uncommitted changes; claiming with a broken binding (it does
     not quietly fall back to the main folder).
Each line prints "case -> what upstream returns"; at the end, how many matched what was expected.
"""
import importlib.util
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ.setdefault("ANTHROPIC_API_KEY", "sk-not-used")
os.environ.setdefault("MODEL_ID", "not-used")
for k, v in {"GIT_AUTHOR_NAME": "student", "GIT_AUTHOR_EMAIL": "student@lcc.invalid", "GIT_COMMITTER_NAME": "student",
             "GIT_COMMITTER_EMAIL": "student@lcc.invalid", "GIT_AUTHOR_DATE": "2026-11-16T00:00:00+0000",
             "GIT_COMMITTER_DATE": "2026-11-16T00:00:00+0000"}.items():
    os.environ[k] = v                                   # the neutral author of the course container; a fixed time, so the commit IDs are the same every time
S13_CODE = Path(os.environ.get("S13_CODE", "/course/s13_agent_teams/code.py"))
ROOT = Path(tempfile.gettempdir()) / "s13_claim"            # the course container is new every time; a fixed name keeps the paths in the output the same
ROOT.mkdir()
os.chdir(ROOT)                                          # upstream makes .tasks/ and .worktrees/ in the current folder (WORKDIR = Path.cwd())
spec = importlib.util.spec_from_file_location("s13", S13_CODE)
s13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s13)

ok = []


def show(case, got, expect):
    hit = bool(expect(got))
    ok.append(hit)
    print(f"{'✓' if hit else '✗'} {case}\n    → {got!r}")


def quiet(fn, *a, **kw):
    """upstream claim_task / complete_task print a [claim] / [complete] line on success; with many threads those lines
    run together, so print is replaced by a silent one in the upstream module only (sys.stdout is left alone:
    redirect_stdout is process-wide and threads would overwrite each other)."""
    return fn(*a, **kw)


s13.print = lambda *a, **kw: None


def reset_owner_state():
    """mark the tasks left by earlier groups completed and clear the in-process assignments, so each later group sees only its own tasks."""
    for t in s13.list_tasks():
        if t.status != "completed":
            t.status, t.owner = "completed", t.owner or "x"
            s13.save_task(t)
    s13.teammate_assignments.clear()
    s13.assignment_versions.clear()


# ---------------------------------------------------------------- 1
print("== 1. The same task, 8 threads call claim_task at once (a new task each round, 50 rounds)")
N_THREADS, ROUNDS = 8, 50
winners_per_round, sample = [], None
for rnd in range(ROUNDS):
    task = s13.create_task(f"round {rnd}")
    barrier = threading.Barrier(N_THREADS)
    out = [None] * N_THREADS

    def go(i):
        barrier.wait()
        out[i] = quiet(s13.claim_task, task.id, owner=f"r{rnd}mate{i}")   # new names each round: last round's winner still holds an unfinished task

    ts = [threading.Thread(target=go, args=(i,)) for i in range(N_THREADS)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    winners_per_round.append(sum(r.startswith("Claimed ") for r in out))
    sample = sample or out
print("  what each of the 8 threads got back in one round:")
for r in sorted(set(x.split(" (")[0] for x in sample)):
    print("   ", r[:90])
show(f"successful claims per round, over {ROUNDS} rounds", sorted(set(winners_per_round)), lambda g: g == [1])
final = s13.load_task(task.id)
show("the last round's task: status and owner", (final.status, final.owner), lambda g: g[0] == "in_progress" and g[1].startswith(f"r{ROUNDS - 1}mate"))


# ---------------------------------------------------------------- 2
def _proc_claim(task_id, owner, barrier, q):
    barrier.wait()
    q.put(quiet(s13.claim_task, task_id, owner=owner))


print("\n== 2. The same task, 4 processes call claim_task at once (20 rounds; the processes share only the .tasks/ folder)")
ctx = mp.get_context("fork")
N_PROC, PROUNDS = 4, 20
pw = []
for rnd in range(PROUNDS):
    task = s13.create_task(f"process round {rnd}")
    barrier, q = ctx.Barrier(N_PROC), ctx.Queue()
    ps = [ctx.Process(target=_proc_claim, args=(task.id, f"r{rnd}proc{i}", barrier, q)) for i in range(N_PROC)]
    [p.start() for p in ps]
    [p.join() for p in ps]
    res = [q.get() for _ in range(N_PROC)]
    pw.append(sum(r.startswith("Claimed ") for r in res))
show(f"successful claims per round, over {PROUNDS} rounds", sorted(set(pw)), lambda g: g == [1])


# ---------------------------------------------------------------- 3
print("\n== 3. Counter-example (ours, not upstream code): read, see no owner, wait 10 ms, then write the owner, no lock in between (8 threads, 50 rounds)")


def naive_claim(task_id, owner):
    t = s13.load_task(task_id)                  # a look: pending, no owner
    if t.status != "pending" or t.owner:
        return "taken"
    time.sleep(0.01)                            # a short gap between seeing and acting (between a model scanning the board and calling a tool, it is seconds)
    t.owner, t.status = owner, "in_progress"
    s13.save_task(t)                            # the write itself is an atomic replace (lines 205-217), but there is no lock between "look" and "write"
    return "claimed"


naive = []
for rnd in range(ROUNDS):
    task = s13.create_task(f"naive {rnd}")
    barrier = threading.Barrier(N_THREADS)
    out = [None] * N_THREADS

    def go2(i):
        barrier.wait()
        out[i] = naive_claim(task.id, f"mate{i}")

    ts = [threading.Thread(target=go2, args=(i,)) for i in range(N_THREADS)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    naive.append(sum(r == "claimed" for r in out))
last_owner = s13.load_task(task.id).owner
print(f"  'thinks it claimed it' per round: at least {min(naive)}, at most {max(naive)}; rounds with more than 1, out of 50: {sum(n > 1 for n in naive)}")
print(f"  the file keeps only one owner from the last round: {last_owner} (the others' writes were overwritten later, and they do not know it)")
show("counter-example: any round where more than one thread thinks it claimed the task", sum(n > 1 for n in naive) > 0, lambda g: g is True)


# ---------------------------------------------------------------- 4
print("\n== 4. What else claim_task refuses")
reset_owner_state()
a = s13.create_task("A: add apply_discount")
b = s13.create_task("B: add out_of_stock")
c = s13.create_task("C: write tests")
s13.update_task(c.id, [a.id, b.id])
quiet(s13.claim_task, a.id, owner="alice")
show("A already belongs to alice; bob claims A", quiet(s13.claim_task, a.id, owner="bob"), lambda g: "is in_progress" in g or "already owned" in g)
show("alice has not finished A and claims B", quiet(s13.claim_task, b.id, owner="alice"), lambda g: "must finish" in g or "must complete" in g)
show("C depends on A and B, not done yet; bob claims C", quiet(s13.claim_task, c.id, owner="bob"), lambda g: g.startswith("Blocked by"))
show("what an idle teammate's scan of the board (scan_unclaimed_tasks) sees", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: g == ["B: add out_of_stock"])
quiet(s13.claim_task, b.id, owner="bob")
quiet(s13.complete_task, a.id, owner="alice")
show("A done, B not yet: what the scan sees", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: g == [])
got = quiet(s13.complete_task, b.id, owner="bob")
show("B done (what complete_task returns)", got, lambda g: "Unblocked: C: write tests" in g)
show("what the scan sees now", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: g == ["C: write tests"])
show("bob's round has not ended (its work folder lease is still held); bob claims C", quiet(s13.claim_task, c.id, owner="bob"), lambda g: "must finish the current work turn" in g)
s13.release_completed_assignment("alice")                  # upstream calls this in work() when a round ends with no tool_use (line 1321)
show("after alice's round ends and it is back in IDLE: claim_next_task('alice')", getattr(quiet(s13.claim_next_task, "alice"), "subject", None),
     lambda g: g == "C: write tests")
show("C is done; someone claims C again", (quiet(s13.complete_task, c.id, owner="alice"), quiet(s13.claim_task, c.id, owner="carol"))[1],
     lambda g: "is completed" in g)


# ---------------------------------------------------------------- 5
print("\n== 5. When a teammate thread exits, where its unfinished task goes")
reset_owner_state()
d = s13.create_task("D: run slow_check.py")
s13.assignment_versions["checker"] = 0
quiet(s13.claim_task, d.id, owner="checker")
v_claim = s13.assignment_versions["checker"]
show("after checker claims D: D's status and owner; checker's work version", (s13.load_task(d.id).status, s13.load_task(d.id).owner, v_claim),
     lambda g: g == ("in_progress", "checker", 1))
show("what the scan sees now", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: "D: run slow_check.py" not in g)
s13.release_teammate_assignment("checker")              # upstream calls this in TeammateRuntime.run's finally (lines 1375-1377), on shutdown and on errors
dd = s13.load_task(d.id)
show("after the checker thread exits: D's status and owner; checker's work version; is its assignment still there",
     (dd.status, dd.owner, s13.assignment_versions["checker"], "checker" in s13.teammate_assignments),
     lambda g: g == ("pending", None, 2, False))
show("what the scan sees now", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: "D: run slow_check.py" in g)
got = quiet(s13.claim_next_task, "runner")
show("another idle teammate, runner, finds it and claims it (claim_next_task)", (getattr(got, "subject", None), getattr(got, "owner", None)),
     lambda g: g == ("D: run slow_check.py", "runner"))


# ---------------------------------------------------------------- 6
print("\n== 6. Worktrees (the temporary folder gets git init and one commit first)")
reset_owner_state()
Path("prices.py").write_text('def total(items):\n    return round(sum(i["qty"] * i["price"] for i in items), 2)\n', encoding="utf-8")
Path(".gitignore").write_text(".tasks/\n.worktrees/\n.mailboxes/\n", encoding="utf-8")
for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"], ["git", "commit", "-q", "-m", "seed"]):
    subprocess.run(cmd, check=True)
e = s13.create_task("E: add format_price")
f = s13.create_task("F: add tax_rate")
show("create worktree fmt for E (create_worktree)", quiet(s13.create_worktree, "fmt", e.id), lambda g: g.startswith("Worktree 'fmt' created"))
show("E's worktree field", s13.load_task(e.id).worktree, lambda g: g == "fmt")
quiet(s13.claim_task, f.id, owner="alice")
show("F is already claimed by alice; create a worktree for F", quiet(s13.create_worktree, "tax", f.id), lambda g: "must be pending and unowned" in g)
quiet(s13.claim_task, e.id, owner="bob")
rel = lambda p: str(Path(p).resolve().relative_to(ROOT.resolve())) or "."  # noqa: E731
show("after bob claims E: the folder its tools use (assignment_cwd)", rel(s13.assignment_cwd("bob")), lambda g: g == ".worktrees/fmt")
show("after alice claims F: the folder its tools use", rel(s13.assignment_cwd("alice")) or ".", lambda g: g == ".")
s13.run_write("prices.py", Path(".worktrees/fmt/prices.py").read_text(encoding="utf-8") +
              '\n\ndef format_price(amount):\n    return f"¥{amount:.2f}"\n', cwd=s13.assignment_cwd("bob"))
main_defs = [l for l in Path("prices.py").read_text(encoding="utf-8").splitlines() if l.startswith("def ")]
wt_defs = [l for l in Path(".worktrees/fmt/prices.py").read_text(encoding="utf-8").splitlines() if l.startswith("def ")]
show("bob changed prices.py with write_file: the defs in the worktree / in the main folder", (wt_defs, main_defs),
     lambda g: len(g[0]) == 2 and len(g[1]) == 1)
show("E still in progress: the host removes worktree fmt (remove_worktree)", s13.remove_worktree("fmt"), lambda g: "bound to active task" in g)
show("bob completes E (complete_task)", quiet(s13.complete_task, e.id, owner="bob"), lambda g: g.startswith("Completed"))
s13.release_completed_assignment("bob")
show("E is done, but the worktree has uncommitted changes: the host removes it", s13.remove_worktree("fmt"), lambda g: "uncommitted change" in g)
st = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
br = subprocess.run(["git", "branch", "--format=%(refname:short)"], capture_output=True, text=True).stdout.split()
show("the main folder's git status / branches", (st or "(clean)", br), lambda g: g[0] == "(clean)" and g[1] == ["main", "wt/fmt"])
g_ = s13.create_task("G: bound to a worktree that is gone")
g_.worktree = "gone"
s13.save_task(g_)
show("G's bound worktree does not exist; carol claims G", quiet(s13.claim_task, g_.id, owner="carol"), lambda g: g.startswith("Cannot claim") and "not registered" in g)
show("does the scan see G", [t.subject for t in s13.scan_unclaimed_tasks()], lambda g: g_.subject not in g)

print(f"\n{sum(ok)}/{len(ok)} as expected")
sys.exit(0 if all(ok) else 1)
