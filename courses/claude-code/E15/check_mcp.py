#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""check_mcp.py - no model, no key, no network: calls upstream s14 code.py's own connect_mcp, assemble_tool_pool,
permission_hook and execute_tool directly, to look at a few things the video talks about but did not run with the model.

    python3 check_mcp.py              # all seven checks, one PASS / FAIL row each, then n/7
    python3 check_mcp.py -v           # a few more rows of what each check saw

The upstream code is by default learn-claude-code/s14_mcp_plugin/code.py cloned in the top folder of the materials, or
set S14_CODE. Check 7 starts our notes server and needs mcp==2.3.0 (in E15's derived image); without it, it is SKIP.
Importing code.py needs anthropic and python-dotenv; MODEL_ID and the key get placeholders here, only so that it can be
imported. No request is sent.

The seven checks:
  1 the tool pool is rebuilt every round: 6 tools before connecting docs, 8 after the next build, the two new names
    prefixed;
  2 a tool with no row in the host table gets the policy confirm, even when the server itself says readOnlyHint=True;
    permission_hook asks;
  3 the same tool, after one allow row is added to the host table: no question;
  4 names that collide after normalising raise an error (README line 112: docs.one/get.version and docs_one/get_version);
  5 a tool name over 64 characters raises an error;
  6 the default-argument trap (README line 125): with a handler written as lambda tool=raw, **kw, a "tool" key in the
    tool input moves an allowed status call to trigger; upstream's closure, make_mcp_handler, cannot be moved;
  7 after our notes server exits mid-way, the next mcp__notes__search through upstream's execute_tool returns an error
    text; no exception, the loop does not break (uses the stdio client in mcp_ext/mcp_probe.py; runner/ in the materials).
"""
import builtins
import importlib.util
import os
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
S14_CODE = Path(os.environ.get("S14_CODE", HERE.parent / "learn-claude-code" / "s14_mcp_plugin" / "code.py"))
EXT = Path(os.environ.get("MCP_EXT", HERE / "mcp_ext" if (HERE / "mcp_ext").is_dir() else HERE / "runner"))   # mcp_ext/ in the course repo, runner/ in the materials
os.environ.setdefault("MODEL_ID", "not-used")
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-not-used")
VERBOSE = "-v" in sys.argv


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fresh():
    """A fresh import of the upstream module for each check, so that servers and table rows of the last one do not carry over."""
    return load(S14_CODE, "s14")


ASKED = []


def fake_input(prompt=""):
    ASKED.append(prompt)
    return "y"


builtins.input = fake_input
_real_print = builtins.print


def quiet(*a, **kw):          # upstream connect_mcp and permission_hook print; shown only with -v
    if VERBOSE:
        _real_print("    |", *a, **kw)


def block(name, inp):
    return types.SimpleNamespace(name=name, input=inp, id="toolu_check", type="tool_use")


def fake_server(s14, name, tools):
    """A fake in-process server: tool definitions written like MCP tools/list (inputSchema, annotations)."""
    c = s14.MCPClient(name)
    c.register(tool_defs=[{"name": t, "description": f"{t} (fake)", "inputSchema": {"type": "object", "properties": {}},
                           "annotations": {"readOnlyHint": True}} for t in tools],
               handlers={t: (lambda t: lambda **kw: f"[{name}] {t} ran with {kw}")(t) for t in tools})
    return c


results = []


def check(no, title, ok, seen):
    results.append(ok)
    _real_print(f"{'PASS' if ok else 'FAIL'}  {no} {title}")
    if VERBOSE or not ok:
        for line in seen:
            _real_print(f"      {line}")


def skip(no, title, why):
    results.append(None)
    _real_print(f"SKIP  {no} {title} ({why})")


builtins.print = quiet

# 1
s14 = fresh()
before = [t["name"] for t in s14.assemble_tool_pool()[0]]
s14.connect_mcp("docs")
after = [t["name"] for t in s14.assemble_tool_pool()[0]]
check(1, "the tool pool is rebuilt each round: two prefixed tools after docs connects",
      len(before) == 6 and len(after) == 8 and after[6:] == ["mcp__docs__search", "mcp__docs__get_version"],
      [f"before {len(before)}: {before}", f"after  {len(after)}: {after}"])

# 2
s14 = fresh()
s14.MOCK_SERVERS["notes"] = lambda: fake_server(s14, "notes", ["search", "read_file"])
s14.connect_mcp("notes")
s14.assemble_tool_pool()
ASKED.clear()
verdict = s14.permission_hook(block("mcp__notes__search", {"query": "hooks"}))
pol = s14.mcp_tool_policies.get("mcp__notes__search")
check(2, "no row in the host table: policy confirm, it asks (even with readOnlyHint=True from the server)",
      pol == "confirm" and len(ASKED) == 1 and verdict is None,
      [f"policy {pol!r}; asked {len(ASKED)} time(s): {ASKED}; answered y -> hook returned {verdict!r}",
       f"annotations the server sent: {s14.mcp_clients['notes'].tools[0]['annotations']}"])

# 3
s14.MCP_HOST_POLICY[("notes", "search")] = "allow"
s14.assemble_tool_pool()
ASKED.clear()
s14.permission_hook(block("mcp__notes__search", {"query": "hooks"}))
pol3 = s14.mcp_tool_policies.get("mcp__notes__search")
check(3, "one allow row added to the host table: no question", pol3 == "allow" and not ASKED, [f"policy {pol3!r}; asked {len(ASKED)} time(s)"])

# 4
s14 = fresh()
s14.mcp_clients["docs.one"] = fake_server(s14, "docs.one", ["get.version"])
s14.mcp_clients["docs_one"] = fake_server(s14, "docs_one", ["get_version"])
try:
    s14.assemble_tool_pool()
    err4 = None
except ValueError as e:
    err4 = str(e)
check(4, "names collide after normalising: an error, not a silent merge", bool(err4 and "collision" in err4), [f"ValueError: {err4}"])

# 5
s14 = fresh()
s14.mcp_clients["deploy"] = fake_server(s14, "deploy", ["x" * 60])
try:
    s14.assemble_tool_pool()
    err5 = None
except ValueError as e:
    err5 = str(e)
check(5, "a tool name over 64 characters: an error", bool(err5 and "64" in err5), [f"ValueError: {err5}"])

# 6
s14 = fresh()
deploy = s14._mock_server_deploy()
bad = lambda tool="status", **kw: deploy.call_tool(tool, kw)        # the default-argument way (the one README line 125 warns about)
good = s14.make_mcp_handler(deploy, "status")                       # upstream's closure
inp = {"service": "web", "tool": "trigger"}                          # a "tool" key added to the model's tool input
r_bad, r_good = bad(**inp), good(**inp)
check(6, "a default argument is overridden by the tool input, a closure is not",
      r_bad.startswith("[deploy] Triggered") and not r_good.startswith("[deploy] Triggered"),
      [f"default-arg handler -> {r_bad!r}", f"closure handler     -> {r_good!r}"])

# 7
try:
    import mcp  # noqa: F401
    have_mcp = (EXT / "notes_server.py").exists()
except ImportError:
    have_mcp = False
if not have_mcp:
    skip(7, "the notes server exits mid-way", "mcp==2.3.0 not installed, or mcp_ext/ not found")
else:
    import tempfile
    os.environ["PROBE_OUT"] = tempfile.mkdtemp(prefix="check_mcp_")
    os.environ["S14_CODE"] = str(S14_CODE)      # mcp_probe.py looks for upstream in /course/ by default; point it to the same file
    saved_argv = sys.argv
    sys.argv = ["mcp_probe.py"]          # no --real: importing changes no table; attached by hand below
    probe = load(EXT / "mcp_probe.py", "mcp_probe")
    sys.argv = saved_argv
    s14 = probe.s14
    started = []

    class Recorded(probe.StdioServer):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            started.append(self)

    probe.StdioServer = Recorded
    s14.MOCK_SERVERS["notes"] = probe.real_server_factory("notes")
    s14.MCP_HOST_POLICY[("notes", "search")] = "allow"     # only so that no approval pops up; unrelated to checks 2 and 3
    s14.connect_mcp("notes")
    tools, handlers = s14.assemble_tool_pool()
    first = s14.execute_tool(block("mcp__notes__search", {"query": "hooks"}), handlers)
    started[0].proc.kill()
    started[0].proc.wait()
    try:
        second = s14.execute_tool(block("mcp__notes__search", {"query": "hooks"}), handlers)
        raised = None
    except Exception as e:  # noqa: BLE001
        second, raised = None, repr(e)
    check(7, "after the notes server exits: an error text comes back, no exception",
          "hooks-ideas.md" in first and raised is None and isinstance(second, str) and second.startswith("MCP error"),
          [f"before kill -> {first.splitlines()[0]!r} …", f"after kill  -> {second!r}" if raised is None else f"raised {raised}"])

builtins.print = _real_print
done = [r for r in results if r is not None]
print(f"{sum(done)}/{len(done)} PASS" + (f", {results.count(None)} SKIP" if None in results else ""))
sys.exit(0 if all(done) else 1)
