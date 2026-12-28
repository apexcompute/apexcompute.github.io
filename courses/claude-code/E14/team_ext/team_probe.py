#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""team_probe.py (E14) - runs upstream s13_agent_teams/code.py unchanged, with a "probe" around it, then runs the main
loop as upstream does. Copied from E13's team_probe.py (inboxes, commands, spawn, protocol and the person who types by
rules are the same); E14 also records claims, completions, releases to the task board, and worktrees.

    python3 team_probe.py --git                 # run it in the workspace folder; git init and one commit first
                                                # (create_worktree needs the workspace to be the root of a git repository)
    python3 team_probe.py --git --mid=3:12      # the 3rd message does not wait for quiet: it is typed 12 s after the
                                                # first teammate starts (a person cutting in while teammates work)

Why a main loop of our own: as in E13 - upstream's main loop (code.py lines 1850-1905) uses select to wait for terminal
input and for the Lead's inbox at the same time; the recorder (runner/lcc_run.py) replaces stdin with /dev/null and
answers each input() in turn, so here "wait for terminal input" is replaced by a person who types by rules:
  - the Lead's inbox has something -> as upstream, wake the Lead first (wake);
  - every live teammate sits in idle / waiting_approval and the Lead's inbox is empty, for QUIET seconds in a row ->
    type the next message (when there are none left, exit, as upstream does on q);
  - the k-th message of --mid=k:s: typed s seconds after the first teammate starts, without waiting for quiet.
The rest (after a wake: consume_lead_inbox, format_team_events, agent_loop, printing the reply) is copied from upstream
lines 1868-1905 (shareAI-lab/learn-claude-code, MIT, Copyright (c) 2024 shareAI Lab); only the functions are taken from
the upstream module.

--git: before upstream is imported, git init -b main, git add -A and one commit in the current folder (author and
committer are the course container's neutral student <student@lcc.invalid>, at a fixed time, so the commit ID is the
same every time); these GIT_* variables are also left for the agent's bash child processes, so a commit the model makes
is neutral too.

The probe only records times and prints; it changes none of upstream's decisions. Each record is one line in
/out/team.jsonl (times are time.time(), the same clock as each call's "t" in the recorder's trace.jsonl), and the
terminal gets a yellow [probe] line:
  - send / read / bash_begin / bash_end / spawn / protocol / wake / user / quiet / idle_enter / idle_leave: as in E13;
  - create / deps: which task create_task and update_task made, which dependencies were added;
  - claim: every claim_task call (owner, task_id, what it returned, whether it succeeded; via is who called it: spawn =
    when the teammate was started, idle_scan = the automatic claim in IDLE (claim_next_task), tool = the teammate's own
    claim_task tool, lead_tool = the Lead's claim_task tool);
  - complete: every complete_task call (owner, task_id, what it returned);
  - resume: in IDLE, resumable_task found an unfinished task of its own;
  - release: when a teammate thread exits, before release_teammate_assignment, whether it still owns an in-progress task
    (if so, that is the task put back on the board);
  - worktree: what create_worktree returned;
  - snapshot: each time a result is written to the Lead's inbox, and at exit, the def lines (name and parameters, such
    as total(items, tax_rate=0)) of the top-level .py files in the workspace and in each .worktrees/<name>/;
  - exit: as in E13, plus the status and owner of every task on the board at exit.
At exit it also writes /out/git_state.txt (git log, branches, the worktree list, git status and diff of the main folder
and of each worktree), then renames the workspace's .git (the main repository's folder, the file inside each worktree)
to _git and .gitignore to _gitignore: the results folder is committed to the course repository, which must not contain
nested git repositories, and the seed's .gitignore must not make it ignore .tasks/ and .worktrees/ in the results.
"""
import builtins
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

# ---- --git: make the workspace a git repository before upstream is imported (create_worktree needs WORKDIR to be the root of the repository, upstream lines 514-516) ----
NEUTRAL = {"GIT_AUTHOR_NAME": "student", "GIT_AUTHOR_EMAIL": "student@lcc.invalid",
           "GIT_COMMITTER_NAME": "student", "GIT_COMMITTER_EMAIL": "student@lcc.invalid"}
os.environ.update(NEUTRAL)        # the agent's bash child processes inherit it too: a commit the model makes has the neutral author as well
if "--git" in sys.argv[1:] and not Path(".git").exists():
    fixed = dict(os.environ, GIT_AUTHOR_DATE="2026-11-16T00:00:00+0000", GIT_COMMITTER_DATE="2026-11-16T00:00:00+0000")
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"], ["git", "commit", "-q", "-m", "seed: shop_repo"]):
        subprocess.run(cmd, check=True, env=fixed)

# upstream code.py: mounted read-only at /course/s13_agent_teams/ in the course container; set S13_CODE to run it elsewhere
S13_CODE = Path(os.environ.get("S13_CODE", "/course/s13_agent_teams/code.py"))
spec = importlib.util.spec_from_file_location("s13", S13_CODE)
s13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s13)      # runs upstream's module-level code: client, BUS, hooks

BUS = s13.BUS
PROBE_LOG = Path(os.environ.get("PROBE_LOG", "/out/team.jsonl"))
YELLOW, RESET = "\033[33m", "\033[0m"
T0 = time.time()
QUIET = 6.0           # seconds: after everyone has stopped, the person waits this long before typing the next message
MAX_WALL = 600.0      # seconds: the whole run at most this long, then exit (the outer runner has 900 s)
MID, IF_WAITING = {}, set()
for a in sys.argv[1:]:
    if a.startswith("--mid="):
        k, s = a.split("=", 1)[1].split(":")
        MID[int(k)] = float(s)
    elif a.startswith("--if-waiting="):
        IF_WAITING.add(int(a.split("=", 1)[1]))
N_INPUTS = len(json.load(open("/out/spec.json", encoding="utf-8"))["inputs"]) if os.path.exists("/out/spec.json") \
    else int(os.environ.get("N_INPUTS", "0"))
_log_lock = threading.Lock()


def who():
    return threading.current_thread().name


def _say(rec, text):
    rec["t"] = round(time.time(), 3)
    rec.setdefault("thread", who())
    with _log_lock:
        print(f"{YELLOW}[probe +{rec['t'] - T0:5.1f}s] {text}{RESET}", flush=True)
        try:
            with PROBE_LOG.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass


# ---- inboxes: written, and read ----
_send = BUS.send
def send(from_agent, to_agent, content, msg_type="message", metadata=None):
    _send(from_agent, to_agent, content, msg_type, metadata)
    if msg_type == "result":
        snapshot(f"result from {from_agent}")
    rid = (metadata or {}).get("request_id")
    _say({"ev": "send", "from": from_agent, "to": to_agent, "type": msg_type, "request_id": rid,
          "content": str(content)[:120]},
         f"{from_agent} -> {to_agent} mailbox: {msg_type}{' ' + rid if rid else ''}")
BUS.send = send

_read = BUS._read_unlocked       # read_inbox and wait_for_messages both go through it; wrapping it on the instance is enough
def read_unlocked(agent):
    msgs = _read(agent)
    if msgs:
        _say({"ev": "read", "agent": agent, "n": len(msgs), "types": [m.get("type") for m in msgs],
              "from": [m.get("from") for m in msgs], "sent_t": [m.get("ts") for m in msgs]},
             f"{agent}'s mailbox read by {who()}: {len(msgs)} message(s) {[m.get('type') for m in msgs]}")
    return msgs
BUS._read_unlocked = read_unlocked

# ---- teammate threads carry their own names, so the log can tell them apart ----
_trun = s13.TeammateRuntime.run
def trun(self):
    threading.current_thread().name = self.name
    _say({"ev": "thread_start", "agent": self.name}, f"teammate thread {self.name} starts")
    return _trun(self)
s13.TeammateRuntime.run = trun

_wfw = s13.TeammateRuntime.wait_for_work
def wfw(self):
    _say({"ev": "idle_enter", "agent": self.name}, f"{self.name} enters IDLE (waits on its mailbox)")
    r = _wfw(self)
    _say({"ev": "idle_leave", "agent": self.name, "back_to_work": r},
         f"{self.name} leaves IDLE -> {'WORK' if r else 'stop'}")
    return r
s13.TeammateRuntime.wait_for_work = wfw

# ---- who runs which command ----
_bash = s13.run_bash
def run_bash(command, cwd=None):
    _say({"ev": "bash_begin", "command": command[:200]}, f"{who()} bash begins: {command[:60]}")
    out = _bash(command, cwd)
    _say({"ev": "bash_end", "command": command[:200], "chars": len(out)}, f"{who()} bash ends ({len(out)} chars)")
    return out
s13.run_bash = run_bash

_spawn = s13.spawn_teammate_thread
def spawn(name, role, prompt, task_id=None, require_plan=False):
    r = _spawn(name, role, prompt, task_id, require_plan)
    ok = r.startswith("Teammate '")
    _say({"ev": "spawn", "agent": name, "ok": ok, "task_id": task_id, "require_plan": bool(require_plan)},
         f"spawn {name}: {'started' if ok else r[:80]}")
    return r
s13.spawn_teammate_thread = spawn

_match = s13.match_response
def match_response(response_type, request_id, approve, from_agent, to_agent):
    ok = _match(response_type, request_id, approve, from_agent, to_agent)
    st = s13.pending_requests.get(request_id)
    _say({"ev": "protocol", "type": response_type, "request_id": request_id, "matched": ok,
          "status": st.status if st else None}, f"match_response {request_id}: {'matched' if ok else 'not matched'}")
    return ok
s13.match_response = match_response


# ---- E14: the task board, claims, completions, releases, worktrees ----
def _defs(path):
    try:
        return [l[4:].rstrip().rstrip(":") for l in path.read_text(encoding="utf-8").splitlines() if l.startswith("def ")]
    except OSError:
        return None


def snapshot(why):
    root = s13.WORKDIR
    trees = {".": root}
    wt = root / ".worktrees"
    if wt.is_dir():
        trees.update({f".worktrees/{p.name}": p for p in sorted(wt.iterdir()) if p.is_dir()})
    files = {k: {f.name: _defs(f) for f in sorted(v.glob("*.py"))} for k, v in trees.items()}
    _say({"ev": "snapshot", "why": why, "files": files}, f"snapshot ({why}): {sorted(trees)}")


def _board():
    try:
        return [{"id": t.id, "subject": t.subject, "status": t.status, "owner": t.owner, "blockedBy": t.blockedBy,
                 "worktree": t.worktree} for t in s13.list_tasks()]
    except Exception as exc:          # noqa: BLE001  record only; upstream is not affected
        return f"{type(exc).__name__}: {exc}"


_ct = s13.create_task
def create_task(subject, description=""):
    t = _ct(subject, description)
    _say({"ev": "create", "task_id": t.id, "subject": t.subject}, f"create_task {t.id}: {t.subject[:50]}")
    return t
s13.create_task = create_task

_ut = s13.update_task
def update_task(task_id, addBlockedBy):
    t = _ut(task_id, addBlockedBy)
    _say({"ev": "deps", "task_id": task_id, "blockedBy": t.blockedBy}, f"update_task {task_id} blockedBy {t.blockedBy}")
    return t
s13.update_task = update_task

_VIA = {"spawn_teammate_thread": "spawn", "claim_next_task": "idle_scan", "claim": "tool", "run_claim_task": "lead_tool"}
_claim = s13.claim_task
def claim_task(task_id, owner="agent"):
    via = _VIA.get(sys._getframe(1).f_code.co_name, sys._getframe(1).f_code.co_name)
    r = _claim(task_id, owner)
    ok = r.startswith("Claimed ")
    _say({"ev": "claim", "owner": owner, "task_id": task_id, "via": via, "ok": ok, "result": r[:160]},
         f"claim_task({task_id}, {owner}) via {via}: {r[:70]}")
    return r
s13.claim_task = claim_task

_complete = s13.complete_task
def complete_task(task_id, owner="agent"):
    r = _complete(task_id, owner)
    _say({"ev": "complete", "owner": owner, "task_id": task_id, "ok": r.startswith("Completed "), "result": r[:200]},
         f"complete_task({task_id}, {owner}): {r[:70]}")
    return r
s13.complete_task = complete_task

_resumable = s13.resumable_task
def resumable_task(owner):
    t = _resumable(owner)
    if t is not None:
        _say({"ev": "resume", "owner": owner, "task_id": t.id}, f"{owner} resumes its own {t.id}")
    return t
s13.resumable_task = resumable_task

_release = s13.release_teammate_assignment
def release_teammate_assignment(owner):
    try:
        held = s13._owner_in_progress(owner)
    except Exception:                 # noqa: BLE001
        held = None
    r = _release(owner)
    after = None
    if held is not None:
        try:
            t = s13.load_task(held.id)
            after = {"status": t.status, "owner": t.owner}
        except Exception as exc:      # noqa: BLE001
            after = f"{type(exc).__name__}: {exc}"
    _say({"ev": "release", "owner": owner, "task_id": held.id if held else None, "after": after},
         f"{owner} exits; in-progress task {'returned: ' + held.id if held else 'none'}")
    return r
s13.release_teammate_assignment = release_teammate_assignment

_cw = s13.create_worktree
def create_worktree(name, task_id):
    r = _cw(name, task_id)
    _say({"ev": "worktree", "name": name, "task_id": task_id, "ok": r.startswith("Worktree '"), "result": r[:200]},
         f"create_worktree({name}, {task_id}): {r[:70]}")
    return r
s13.create_worktree = create_worktree


# ---- a person who types by rules (replaces the stdin half of upstream wait_for_cli_event) ----
_typed = [0]
_first_spawn = [None]


def _states():
    with s13.team_lock:
        return dict(s13.active_teammates)


def _type_next():
    k = _typed[0] + 1
    _typed[0] = k
    line = input("s13 >> ")
    _say({"ev": "user", "k": k, "text": line}, f"person types line {k}")
    return "user", line


def wait_for_cli_event_scripted():
    quiet_since = None
    while True:
        if BUS.peek("lead"):                       # as upstream 1853-1856: something in the inbox wakes the Lead first
            return "wake", None
        now = time.time()
        if now - T0 > MAX_WALL:
            _say({"ev": "max_wall", "seconds": MAX_WALL}, f"MAX_WALL {MAX_WALL:.0f}s reached; quitting")
            return "quit", None
        if _first_spawn[0] is None:
            sp = [json.loads(l) for l in PROBE_LOG.open(encoding="utf-8")] if PROBE_LOG.exists() else []
            sp = [r for r in sp if r["ev"] == "spawn" and r["ok"]]
            if sp:
                _first_spawn[0] = sp[0]["t"]
        k = _typed[0] + 1
        if k in MID and k <= N_INPUTS and _first_spawn[0] and now >= _first_spawn[0] + MID[k]:
            return _type_next()
        st = _states()
        quiet = all(v in ("idle", "waiting_approval") for v in st.values())
        if quiet:
            quiet_since = quiet_since or now
            if now - quiet_since >= QUIET and k not in MID:
                _say({"ev": "quiet", "seconds": round(now - quiet_since, 1), "teammates": st},
                     f"quiet {now - quiet_since:.0f}s; teammates {st or 'none'}")
                if k > N_INPUTS:
                    return "quit", None
                if k in IF_WAITING and "waiting_approval" not in st.values():
                    _say({"ev": "skip_conditional", "k": k}, f"line {k} is only for a waiting teammate; none waits, quitting")
                    return "quit", None
                return _type_next()
        else:
            quiet_since = None
        time.sleep(0.25)


def _at_exit():
    with s13.team_lock:
        st = dict(s13.active_teammates)
        reqs = {k: {"type": v.type, "status": v.status, "sender": v.sender, "target": v.target}
                for k, v in s13.pending_requests.items()}
    left = {p.stem: sum(1 for _ in p.open(encoding="utf-8")) for p in sorted(s13.MAILBOX_DIR.glob("*.jsonl"))} \
        if s13.MAILBOX_DIR.exists() else {}
    snapshot("exit")
    _say({"ev": "exit", "teammates": st, "requests": reqs, "mailbox_left": left, "board": _board()},
         f"exit; teammates still alive: {st or 'none'}; requests {[(k, v['status']) for k, v in reqs.items()]}")


def _git_state():
    root = s13.WORKDIR
    if not (root / ".git").exists():
        return
    def g(args, cwd=root):
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace")
        return (r.stdout + r.stderr).rstrip()
    out = ["$ git log --all --format='%h %an <%ae> %d %s'", g(["log", "--all", "--format=%h %an <%ae> %d %s"]),
           "$ git branch -a", g(["branch", "-a"]), "$ git worktree list", g(["worktree", "list"]),
           "$ git status --porcelain", g(["status", "--porcelain"]), "$ git diff", g(["diff"])]
    wt = root / ".worktrees"
    for p in (sorted(wt.iterdir()) if wt.is_dir() else []):
        if p.is_dir():
            out += [f"## .worktrees/{p.name}", "$ git status --porcelain", g(["status", "--porcelain"], p),
                    "$ git diff", g(["diff"], p), "$ git log -1 --format='%h %an <%ae> %s'", g(["log", "-1", "--format=%h %an <%ae> %s"], p)]
    text = "\n".join(out).replace(str(root), "/workspace") + "\n"
    Path("/out/git_state.txt").write_text(text, encoding="utf-8")
    for d in [root] + ([q for q in wt.iterdir() if q.is_dir()] if wt.is_dir() else []):
        for n in (".git", ".gitignore"):          # .gitignore too: otherwise the course repository would ignore .tasks/ and .worktrees/ in the results
            if (d / n).exists():
                (d / n).rename(d / ("_" + n[1:]))


if __name__ == "__main__":
    # ---- copied from upstream s13_agent_teams/code.py lines 1868-1905; only wait_for_cli_event is replaced by the person above ----
    print("s13: agent teams")
    print("Enter a question, press Enter to send. Type q to quit.\n")
    history = []
    had_teammates = False

    while True:
        kind, payload = wait_for_cli_event_scripted()
        if kind == "quit":
            break
        if kind == "user":
            if payload is None:
                break
            if not payload.strip():
                continue
            if payload.strip().lower() in {"q", "exit"}:
                break
            s13.trigger_hooks("UserPromptSubmit", payload)
            history.append({"role": "user", "content": payload})
        else:
            inbox = s13.consume_lead_inbox()
            if not inbox:
                continue
            history.append({
                "role": "user",
                "content": s13.format_team_events(inbox),
            })
            print(f"[wake: {len(inbox)} team event(s) -> new turn]")
            _say({"ev": "wake", "n": len(inbox), "types": [m.get("type") for m in inbox],
                  "from": [m.get("from") for m in inbox]}, f"wake Lead with {len(inbox)} team event(s)")

        s13.agent_loop(history)
        s13.print_last_assistant_message(history)

        if s13.active_teammates:
            had_teammates = True
        elif had_teammates and not BUS.peek("lead"):
            print("[all teammates shut down]")
            had_teammates = False
        print()
    _at_exit()
    _git_state()
