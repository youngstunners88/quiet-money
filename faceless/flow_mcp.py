"""quiet-flow: a small MCP server (stdio) that gives any agent Google Flow stills driven by a script (faceless/flow_cloud.py): free on a machine
with a signed-in browser (backend local, the default), or a paid TinyFish cloud browser (backend tinyfish, opt-in).

    python -m faceless.flow_mcp          # MCP (JSON-RPC 2.0, one message per line) on stdin/stdout; logs go to stderr

Tools (nothing here posts or publishes; Flow Image mode is 0 credits; the local backend costs $0, the TinyFish one is capped in studio.toml [flow_cloud];
state/PAUSE stops both):
  flow_status   backend, whether the local browser is signed in (or the TinyFish key yes/no, never the key, and spend vs cap), paused or not
  flow_plan     start a background job that makes the missing stills of a tools/flow_stills_plan.py plan into production/cache/flow/<day>/<job>/
  flow_stills   start a background job for one-off stills (thumbnails, covers, tests) into production/cache/flow-adhoc/<name>/<key>.jpg
  flow_job      progress of a job (saved, missing, errors, done); a still takes about 30 s, so an MCP call never waits for a batch
"""

from __future__ import annotations

import json
import re
import sys
import traceback

from faceless import flow_cloud
from faceless.config import STUDIO

PROTOCOL = "2024-11-05"
SERVER = {"name": "quiet-flow", "version": "0.1.0"}
SAFE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


def t_status(_a: dict) -> dict:
    return flow_cloud.status()


def t_plan(a: dict) -> dict:
    plan = (STUDIO / a["plan"]).resolve()
    if not plan.is_relative_to(STUDIO / "channel" / "flow") or not plan.is_file():
        raise ValueError("plan must be a file under channel/flow/ (tools/flow_stills_plan.py writes channel/flow/stills/plan-<name>.json)")
    argv = ["plan", str(plan)]
    if a.get("keys"):
        argv += ["--keys", ",".join(str(k) for k in a["keys"])]
    if a.get("limit"):
        argv += ["--limit", str(int(a["limit"]))]
    return flow_cloud.start_job(argv)


def t_stills(a: dict) -> dict:
    name = str(a.get("name", ""))
    if not SAFE.match(name):
        raise ValueError("name: lowercase letters, digits and dashes")
    rows = [(str(r["key"]), str(r["prompt"])) for r in a["prompts"]]
    if not rows or any(not SAFE.match(k) for k, _ in rows):
        raise ValueError("each key: lowercase letters, digits and dashes")
    rows_file = flow_cloud.JOBS / f"rows-{name}.json"
    rows_file.parent.mkdir(parents=True, exist_ok=True)
    rows_file.write_text(json.dumps([{"key": k, "prompt": p} for k, p in rows]))
    return flow_cloud.start_job(["stills", name, str(rows_file)])


def t_job(a: dict) -> dict:
    return flow_cloud.job_status(str(a["job"]))


def _schema(props: dict, required: list | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


TOOLS = {
    "flow_status": (t_status, "Can Flow stills run now: backend (local = free, tinyfish = paid), whether the local browser is signed in, spend vs cap for tinyfish, paused.", _schema({})),
    "flow_plan": (t_plan, "Start a background job that makes the missing stills of a Flow stills plan (tools/flow_stills_plan.py) in Google Flow Image mode (0 credits) "
                          "through the cloud browser; files land where the render uses them. Resumes; capped. Returns a job id for flow_job.",
                  _schema({"plan": {"type": "string", "description": "channel/flow/stills/plan-<name>.json"},
                           "keys": {"type": "array", "items": {"type": "string"}, "description": "Only these keys, s<slot>b<NN>"},
                           "limit": {"type": "integer", "description": "At most this many stills this call"}}, ["plan"])),
    "flow_stills": (t_stills, "Start a background job for one-off stills (9:16) in Google Flow through the cloud browser, e.g. thumbnail backgrounds. No text in prompts: titles are typeset in code. Returns a job id for flow_job.",
                    _schema({"name": {"type": "string", "description": "Folder name under production/cache/flow-adhoc/"},
                             "prompts": {"type": "array", "items": {"type": "object", "properties": {"key": {"type": "string"}, "prompt": {"type": "string"}},
                                                                    "required": ["key", "prompt"]}}}, ["name", "prompts"])),
    "flow_job": (t_job, "Progress of a Flow job started by flow_plan or flow_stills: state (running, done, failed), saved, missing, errors.",
                 _schema({"job": {"type": "string"}}, ["job"])),
}


def call(name: str, args: dict) -> dict:
    if name not in TOOLS:
        return {"content": [{"type": "text", "text": f"unknown tool {name!r}"}], "isError": True}
    try:
        out = TOOLS[name][0](args or {})
        return {"content": [{"type": "text", "text": json.dumps(out, indent=1, default=str)}], "isError": False}
    except Exception as e:  # noqa: BLE001 - the agent gets the reason, never a traceback with paths or keys
        print(traceback.format_exc(), file=sys.stderr)
        return {"content": [{"type": "text", "text": f"{type(e).__name__}: {str(e)[:300]}"}], "isError": True}


def handle(msg: dict) -> dict | None:
    mid, method, params = msg.get("id"), msg.get("method", ""), msg.get("params") or {}
    if mid is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion") or PROTOCOL, "capabilities": {"tools": {}}, "serverInfo": SERVER}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_f, d, s) in TOOLS.items()]}
    elif method == "tools/call":
        result = call(params.get("name", ""), params.get("arguments") or {})
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(stdin=None, stdout=None) -> None:
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            reply = handle(msg) if isinstance(msg, dict) else {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


if __name__ == "__main__":
    serve()
