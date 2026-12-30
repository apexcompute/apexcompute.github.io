> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/claude-code/E15/).

# E15 How does someone else's tool get into the agent? (s14 MCP Plugin)

> This is the E15 folder of the materials for my study log of learn-claude-code. It follows the video.
> The `replay.py` and `check_mcp.py` commands below were run in this layout. The "run it yourself" commands use the
> same scripts as the video; the paths in `frozen/*/spec.json` are the ones used when the video was recorded.
> Each script starts with a copyright line. For the licence, see `LICENSE` and `NOTICE.md` one folder up.

## What is in this folder

| File or folder | What it does |
|---|---|
| `examples/ex1.yaml` | The two sentences of upstream README "Try It Out", word for word, with only upstream's two mock servers (docs, deploy); approvals always n |
| `examples/ex2.yaml` | Our own notes server attached (both its tools say they only read; upstream's host policy has no row for notes). Sentence 1 uses only notes; sentence 2 also connects docs. Approvals: y when asked (the bet in the video) |
| `examples/ex3.yaml` | The same as sentence 1 of ex2, with one more row of host configuration, `("notes", "search"): "allow"` (added to upstream's table at run time; the source file is not changed). The server does not change |
| `examples/ex4.yaml` | The same as sentence 1 of ex2, approval answered n: what happens after a refusal |
| `runner/notes_server.py`, `runner/notes/` | Our notes server: the official MCP Python SDK (`MCPServer` of `mcp==2.3.0`) over stdin / stdout. Two tools, `search` and `read_file`, reading only the three notes in `notes/` next to it |
| `runner/mcp_probe.py` | Our wrapper: upstream `s14_mcp_plugin/code.py` is imported, not changed by one character; the wrapper only records and prints (yellow `[probe HH:MM:SS.s]` rows, written to `mcp.jsonl`): the tool pool of each round, and every message to and from the notes server. With `--real=notes` it adds notes to upstream's `MOCK_SERVERS` and to the names `connect_mcp` accepts, at run time, and attaches our server (through a minimal stdio client of under a hundred lines: initialize, initialized, tools/list, and tools/call when a tool is used; no capability or version negotiation, no timeout, no reconnect). `--host-allow=notes:search` adds one row to the host policy. The REPL at the end is copied from upstream (about 20 lines) |
| `runner/run_ext.py` | Runs an example with the wrapper; uses this episode's derived image |
| `runner/Dockerfile.e15` | The derived image: `FROM lcc-course-en:v0.1`, plus `mcp==2.3.0` |
| `runner/` (the rest) | The recorder, the same as in E01: `Dockerfile`, `lcc_run.py`, `verbose_fmt.py`, `replay.py`, `run_example.py` |
| `check_mcp.py` | No model, no key, no network: calls upstream's own `connect_mcp`, `assemble_tool_pool`, `permission_hook` and `execute_tool` directly. Seven checks: the pool is rebuilt each round; no row in the table means a question; one allow row means no question; a name collision raises an error; a name over 64 characters raises an error; the default-argument trap; the notes server exiting mid-way |
| `config.yaml` | Model `claude-sonnet-5-5`, effort `medium`, the image, the upstream commit, where your key file is |
| `frozen/` | The 8 runs in the video: `ex1`, `ex3` (once each) and the pre-registered `ex2_r1`–`r3`, `ex4_r1`–`r3`. Each folder has `verbose.log` (the terminal in the video), `trace.jsonl` (every request and reply in full), `mcp.jsonl` (the tool pools and every JSON-RPC message, as the wrapper recorded them), `meta.json` (tokens, time) and `workspace_after/` (the work folder after the run; empty in these examples) |

The upstream code (`s14_mcp_plugin/code.py`) is not in these materials. In the top folder of the materials, run
`git clone https://github.com/shareAI-lab/learn-claude-code`, then `git -C learn-claude-code checkout 448c75b`.
This is the version used in the video. It is under the MIT licence.

## Free: no API key, no cost

```bash
cd E15
python3 -B runner/replay.py frozen/ex2_r1          # the bet in the video: rows 42-56, notes search stops and asks; the call goes out only after y
docker build -t lcc-course-en:v0.1 runner/
docker build -t lcc-course-en-e15:v0.1-mcp -f runner/Dockerfile.e15 runner/
docker run --rm --network none --entrypoint python3 \
  -v "$PWD:/b/E15:ro" \
  -v "$PWD/../learn-claude-code/s14_mcp_plugin:/b/learn-claude-code/s14_mcp_plugin:ro" \
  lcc-course-en-e15:v0.1-mcp -B /b/E15/check_mcp.py -v
```

The last command runs in the course container, with no network and no key. (`lcc-course-en:v0.1` works too, but check
7 needs the `mcp` package and becomes SKIP. With `anthropic` and `python-dotenv` installed, `python3 -B check_mcp.py`
also works on your own machine.)

The last line should be `7/7 PASS`. In it:
- check 2: `policy 'confirm'; asked 1 time(s)`, and below it `annotations the server sent: {'readOnlyHint': True}`;
- check 3: `policy 'allow'; asked 0 time(s)`;
- check 6: the default-argument handler returns `[deploy] Triggered: web` (status was allowed, but a deployment was
  triggered); upstream's closure returns `MCP error: TypeError: …`;
- check 7: after the server is killed, `MCP error: BrokenPipeError: [Errno 32] Broken pipe`, and no exception.

## Run it yourself (needs your own Anthropic API key, you pay for what you use)

```bash
cd E15
docker build -t lcc-course-en:v0.1 runner/
docker build -t lcc-course-en-e15:v0.1-mcp -f runner/Dockerfile.e15 runner/
echo "ANTHROPIC_API_KEY=your-key" > ../.env         # in the top folder of the materials; never commit it or send it to anyone
python3 runner/run_ext.py examples/ex2.yaml         # results go to examples/results/ex2/
python3 runner/run_ext.py examples/ex4.yaml --rep=1
```

You need Python 3 with PyYAML, and Docker. The key only goes into the container through a pipe. These examples are
short: about 1 to 2 US cents a run (the 8 runs in the video add up to an upper estimate of about 0.12 dollars). The
model's replies change from run to run; the numbers in the video come from `frozen/`:

- ex1: the first call sends 6 tools, and the model calls only `connect_mcp`; after docs connects, 8 tools, and
  `mcp__docs__search` and `mcp__docs__get_version` run without a question; after deploy connects, 10 tools,
  `mcp__deploy__status` runs without a question, and trigger stays in the list, never called.
- ex2: after initialize, initialized and tools/list, the pool goes from 6 to 8; calling `mcp__notes__search` prints
  `[permission] External tool mcp__notes__search(...)` and `Allow? [y/N]`, and `tools/call` goes out only after y;
  sentence 2 connects docs, and `mcp__docs__search` does not ask. The same in all 3 pre-registered runs (one question
  and one call each).
- ex3: the probe's policy for `mcp__notes__search` becomes `allow`, and there is no question.
- ex4: answered n, the `tool_result` is `Permission denied by user` and the loop goes on; in all 3 pre-registered runs
  the model calls no more tools after the refusal, and offers the person two options (approve and it searches again,
  or name a file and it reads it). That is the model talking, not a safety guarantee; the notes are not in its work
  folder either.

## Try it

1. The question at the end of the video: a server marks a tool that deletes things as `readOnlyHint: true`. What
   happens in this code? How would you write your host table? First read `s14_mcp_plugin/code.py` lines 205-210,
   363-365 and 423-428.
2. If the notes server exits mid-way, what does the next call do, and does the loop break? Guess first, then run
   `check_mcp.py -v` and look at check 7. (This is our client, with the process killed by the script; not every MCP
   client behaves this way.)
3. Free: read check 6 of `check_mcp.py`. Why can a `tool` key in the tool input move an allowed call to another tool
   when the handler uses a default argument? Compare with upstream README line 125.
4. With a key: add a tool to `runner/notes_server.py` that writes a file (say, a note into a temporary folder), leave
   it out of the host table, run `ex2.yaml` once, and see whether it asks. This is one exploratory run, not part of
   the experiment in the video.

## Check your answers

1. It still asks. Upstream looks up the host table with only the server's name and the tool's original name (lines
   363-365), and anything not found is `confirm`. It never reads `annotations`, and they don't go into the tool
   definition sent to the model either. So a server marking a delete tool read-only does not get it through
   automatically here. The real risk is on the host's side: if you write allow rows in bulk by trusting the server's
   labels, the false label takes effect. Keep dangerous tools at confirm at least; for real use you also need a deny
   list, the least permission that works, and the server kept away from important files. One confirmation is not
   safety. Also, the table is looked up by the tool's name, and the server chooses that name: if a server called its
   delete tool `search`, an allow row for `search` would let it through.
2. It doesn't break. Our handler writes to a process that has exited, and Python raises `BrokenPipeError`; upstream
   `MCPClient.call_tool` turns the exception into a `MCP error: …` text, and `execute_tool` hands that back as the tool
   result. The model sees that sentence on its next call. Our client has no reconnect, so the next call fails the same
   way.
3. In `lambda tool="status", **kw: …`, `tool` is an ordinary keyword parameter, and `handler(**block.input)` lets a key
   of the same name in the tool input replace the default. `make_mcp_handler` binds the client and the tool in a
   closure, so the tool input can only go into `kwargs` and cannot move the call (the extra `tool` key reaches the
   mock server's lambda, which doesn't accept it: a `TypeError`).
4. No fixed answer; look in `examples/results/<name>/verbose.log` for `[permission] External tool mcp__notes__<your tool>`.
