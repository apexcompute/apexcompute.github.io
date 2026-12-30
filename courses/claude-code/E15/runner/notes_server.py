#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""notes_server.py - E15: a small MCP server of our own, written with the official Python SDK (MCPServer of
mcp==2.3.0), over stdio.

    python3 notes_server.py          # not usually run by hand: mcp_probe.py starts it as a child process, one JSON-RPC
                                     # message per line on stdin / stdout

Two tools, both reading only the three notes in the notes/ folder next to this file, nothing else:
  - search(query): which notes, and which lines, contain the word (case-insensitive);
  - read_file(name): the full text of one note. The name is the same as s14's built-in read_file on purpose, to see how
    the prefix keeps the two apart.
The server itself declares both tools readOnlyHint=True ("I only read"). That is the server describing itself; whether
a call goes ahead is the host's decision.
"""
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

NOTES = Path(__file__).resolve().parent / "notes"
server = MCPServer("notes")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def search(query: str) -> str:
    """Search the team notes for a word."""
    hits = []
    for path in sorted(NOTES.glob("*.md")):
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if query.lower() in line.lower():
                hits.append(f"{path.name}:{no}: {line.strip()}")
    return "\n".join(hits) if hits else f"no note mentions '{query}'"


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def read_file(name: str) -> str:
    """Read one team note by file name."""
    path = (NOTES / name).resolve()
    if path.parent != NOTES or not path.is_file():
        return f"no note named '{name}'"
    return path.read_text(encoding="utf-8")


if __name__ == "__main__":
    server.run()      # transport="stdio" by default
