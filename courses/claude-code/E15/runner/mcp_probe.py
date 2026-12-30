#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""mcp_probe.py - upstream s14_mcp_plugin/code.py, not changed by one character, is imported; at run time a real MCP
server is attached to it, then the REPL runs as upstream's does.

    python3 mcp_probe.py                         # record and print only: upstream's two mock servers (docs, deploy)
    python3 mcp_probe.py --real=notes            # also attach our own notes server (notes_server.py in this folder,
                                                 # a stdio child process)
    python3 mcp_probe.py --real=notes --host-allow=notes:search
                                                 # and add one row ("notes", "search"): "allow" to upstream's host policy

Upstream line 29 says the real MCP transport is not implemented in this chapter. --real=notes adds that part from the
outside, and only adds one entry to each of two upstream tables:
  1. MOCK_SERVERS["notes"] = a factory: it starts notes_server.py as a child process, sends initialize,
     notifications/initialized and tools/list over stdio, and hands the server's tool definitions as they are to
     upstream's MCPClient.register(); each tool's handler sends one tools/call;
  2. the name parameter of CONNECT_TOOL is an enum with only "docs" and "deploy" (upstream line 314). Without "notes" in
     it, the model could not ask to connect to it.
Upstream's connect_mcp, assemble_tool_pool, permission_hook and agent_loop run as they are; every decision is upstream's.
--host-allow is "the host's configuration", used only in ex3: one row in the format of upstream lines 205-210, next to
upstream's own four rows.

The probe only records and prints (yellow [probe HH:MM:SS.s] rows); each row is also written to /out/mcp.jsonl:
  - pool: the tool names upstream's assemble_tool_pool() builds each round, printed when they differ from the last
    round (which build, how many tools, which were added), with the policy (allow / confirm) each mcp__ tool gets from
    upstream's mcp_tool_policies;
  - rpc: every JSON-RPC message to and from the notes server (-> sent, <- received); the terminal shows only the method
    and one or two fields, mcp.jsonl keeps the full message;
  - spawn / exit: when the server's child process starts, and its exit code. The server's stderr goes to
    /out/notes_server.stderr, not to the terminal.

The REPL at the end is copied from upstream s14_mcp_plugin/code.py lines 531-553 (shareAI-lab/learn-claude-code, MIT,
Copyright (c) 2024 shareAI Lab); only trigger_hooks and agent_loop are taken from the upstream module.
"""
import atexit
import importlib.util
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# upstream code.py: mounted read-only at /course/s14_mcp_plugin/ in the course container; elsewhere set S14_CODE
S14_CODE = Path(os.environ.get("S14_CODE", "/course/s14_mcp_plugin/code.py"))
spec = importlib.util.spec_from_file_location("s14", S14_CODE)
s14 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s14)      # runs upstream's module-level code: builds the client, registers hooks; no threads

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("PROBE_OUT", "/out"))
PROBE_LOG = OUT / "mcp.jsonl"
YELLOW, RESET = "\033[33m", "\033[0m"
PROTOCOL = "2026-07-28"           # the protocol version we send; the server answers with the version it supports, recorded


def _opt(name):
    return [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith(f"--{name}=")]


REAL = _opt("real")
HOST_ALLOW = [tuple(x.split(":", 1)) for x in _opt("host-allow")]


def _now():
    d = datetime.now()
    return d.strftime("%H:%M:%S.") + f"{d.microsecond // 100000}"


def log(ev, text, **rec):
    print(f"{YELLOW}[probe {_now()}] {text}{RESET}", flush=True)
    rec.update(ev=ev, t=round(time.time(), 3), clock=datetime.now().isoformat(timespec="milliseconds"))
    with open(PROBE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---------- the stdio transport we add: one JSON-RPC 2.0 message per line, synchronous, one reply awaited at a time ----------
class StdioServer:
    def __init__(self, name, argv):
        self.name, self._id = name, 0
        self.err = open(OUT / f"{name}_server.stderr", "ab")
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err,
                                     text=True, encoding="utf-8", bufsize=1)
        log("spawn", f"started {name} server as a child process (pid {self.proc.pid}), talking over stdin/stdout",
            server=name, argv=argv)
        atexit.register(self.close)

    def _send(self, msg):
        line = json.dumps(msg, ensure_ascii=False)
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()
        return line

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        raw = self._send(msg)
        log("rpc", f"-> {self.name}: {method}", server=self.name, dir="out", raw=raw)

    def request(self, method, params, show=""):
        self._id += 1
        raw = self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        log("rpc", f"-> {self.name}: {method} (id {self._id}){show}", server=self.name, dir="out", raw=raw)
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError(f"{self.name} server closed its stdout")
            msg = json.loads(line)
            if msg.get("id") == self._id:
                break
            log("rpc", f"<- {self.name}: (not ours) {line.strip()[:80]}", server=self.name, dir="in", raw=line.strip())
        if "error" in msg:
            log("rpc", f"<- {self.name}: error {msg['error'].get('message', '')[:60]}", server=self.name, dir="in", raw=line.strip())
            raise RuntimeError(msg["error"].get("message", "JSON-RPC error"))
        return msg["result"], line.strip()

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            log("exit", f"{self.name} server exited (code {self.proc.returncode})", server=self.name, code=self.proc.returncode)


def real_server_factory(name):
    def factory():
        srv = StdioServer(name, [sys.executable, str(HERE / f"{name}_server.py")])
        res, raw = srv.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                              "clientInfo": {"name": "s14-harness (via mcp_probe.py)", "version": "0"}})
        log("rpc", f"<- {name}: initialize ok, server {res.get('serverInfo', {}).get('name')!r}, "
            f"protocol {res.get('protocolVersion')}", server=name, dir="in", raw=raw)
        srv.notify("notifications/initialized")
        res, raw = srv.request("tools/list", {})
        tools = res["tools"]
        log("rpc", f"<- {name}: tools/list -> " + ", ".join(
            f"{t['name']} {json.dumps(t.get('annotations', {}))}" for t in tools), server=name, dir="in", raw=raw)

        def make_handler(tool):
            def handler(**kwargs):
                res, raw = srv.request("tools/call", {"name": tool, "arguments": kwargs},
                                       show=f" {tool} {json.dumps(kwargs, ensure_ascii=False)}")
                text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
                log("rpc", f"<- {name}: tools/call {tool} isError={res.get('isError', False)} ({len(text)} chars)",
                    server=name, dir="in", raw=raw)
                return f"MCP error: {text}" if res.get("isError") else text
            return handler

        client = s14.MCPClient(name)          # upstream's class: register() checks names, duplicates and missing handlers as it is
        client.register(tool_defs=tools, handlers={t["name"]: make_handler(t["name"]) for t in tools})
        return client
    return factory


for name in REAL:
    s14.MOCK_SERVERS[name] = real_server_factory(name)
    s14.CONNECT_TOOL["input_schema"]["properties"]["name"]["enum"].append(name)
for server_name, tool in HOST_ALLOW:
    s14.MCP_HOST_POLICY[(server_name, tool)] = "allow"
if REAL or HOST_ALLOW:
    log("setup", "added at run time (code.py unchanged): "
        + "; ".join([f"MOCK_SERVERS[{n!r}] = real stdio server, connect_mcp enum += {n!r}" for n in REAL]
                    + [f"MCP_HOST_POLICY[({s!r}, {t!r})] = 'allow'" for s, t in HOST_ALLOW]),
        real=REAL, host_allow=[list(x) for x in HOST_ALLOW],
        enum=s14.CONNECT_TOOL["input_schema"]["properties"]["name"]["enum"],
        host_policy=[[list(k), v] for k, v in s14.MCP_HOST_POLICY.items()])

# ---------- wrap upstream assemble_tool_pool: record only, what it returns is not changed ----------
_orig_pool = s14.assemble_tool_pool
_last = [None, 0]


def assemble_tool_pool():
    tools, handlers = _orig_pool()
    names = [t["name"] for t in tools]
    _last[1] += 1
    if names != _last[0]:
        added = [n for n in names if n not in (_last[0] or [])]
        pol = {n: s14.mcp_tool_policies.get(n) for n in names if n.startswith("mcp__")}
        shown = ", ".join(added) if _last[0] is not None else ", ".join(names)
        log("pool", f"tool pool #{_last[1]}: {len(names)} tools" + (" (+ " if _last[0] is not None else " (")
            + shown + ")" + (f"  host policy: {json.dumps(pol)}" if pol else ""),
            n=_last[1], names=names, added=added, policies=pol, system_tail=s14.assemble_system_prompt()[len(s14.BASE_SYSTEM):])
        _last[0] = names
    return tools, handlers


s14.assemble_tool_pool = assemble_tool_pool   # agent_loop looks it up by name in the module every round

# ---------- copied from upstream lines 531-553 ----------
if __name__ == "__main__":
    print("s14: MCP tools")
    print("Enter a question, press Enter to send. Type q to quit.\n")
    history = []

    while True:
        try:
            query = input("s14 >> ")
        except (EOFError, KeyboardInterrupt):
            break
        if not query.strip():
            continue
        if query.strip().lower() in {"q", "exit"}:
            break
        s14.trigger_hooks("UserPromptSubmit", query)
        history.append({"role": "user", "content": query})
        s14.agent_loop(history)
        for block in history[-1].get("content", []):
            if getattr(block, "type", None) == "text":
                print(block.text)
            elif isinstance(block, dict) and block.get("type") == "text":
                print(block.get("text", ""))
        print()
