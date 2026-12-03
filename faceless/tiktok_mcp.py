"""quiet-tiktok: a small MCP server (stdio) that lets any agent, a cloud Claude Code session included, post a passed Quiet Money posting pack to
TikTok without the owner's phone (faceless/tiktok_cloud.py: TikTok's Content Posting API through Composio, or Upload-Post as a paid opt-in).

    python -m faceless.tiktok_mcp        # MCP (JSON-RPC 2.0, one message per line) on stdin/stdout; logs go to stderr

Tools (every post passes the same gate as the phone lane: state/PAUSE, the caption lint, five hashtags at most, AI label ON, the brand disclosure,
the account check (quiet.money28), never twice, today's cap; no key or token ever appears in a reply):
  tiktok_status   route, connected account, whether public posting is possible yet, today's count vs cap, pause, which hosts this network reaches
  tiktok_check    dry run for one pack: caption lint, hashtags, disclosure, video specs; posts nothing
  tiktok_post     post one pack (public; private_test=true makes a SELF_ONLY test that does not count as the pack's post)
  tiktok_result   finish a post whose processing outlasted tiktok_post
"""

from __future__ import annotations

import json
import re
import sys
import traceback

from faceless import config, tiktok_cloud

PROTOCOL = "2024-11-05"
SERVER = {"name": "quiet-tiktok", "version": "0.1.0"}
REF = re.compile(r"^(?:[a-z0-9][a-z0-9-]{8,80}|distribution/queue/\d{4}-\d{2}-\d{2}/slot\d{1,2}-[a-z]{2,20})/?$")


def _ref(a: dict) -> str:
    ref = str(a.get("pack") or a.get("job") or "")
    if not REF.match(ref):
        raise ValueError("give job (an engine job id) or pack (distribution/queue/<day>/slot<N>-<pillar>)")
    return ref


def t_status(_a: dict) -> dict:
    return tiktok_cloud.status()


def t_check(a: dict) -> dict:
    return tiktok_cloud.check(_ref(a), private_test=bool(a.get("private_test")))


def t_post(a: dict) -> dict:
    return tiktok_cloud.post(_ref(a), private_test=bool(a.get("private_test")))


def t_result(a: dict) -> dict:
    return tiktok_cloud.result(_ref(a), wait=30)


def _schema(props: dict, required: list | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


PACK = {"job": {"type": "string", "description": "Engine job id, e.g. 2026-12-02-s6-math-redirecting-everyday-spending-to"},
        "pack": {"type": "string", "description": "Pack folder, e.g. distribution/queue/2026-12-03/slot2-math"}}
TOOLS = {
    "tiktok_status": (t_status, "Can TikTok posting run from here: route, connected account vs quiet.money28, whether public posting is allowed yet "
                                "(an unaudited TikTok app is private-only), posted today vs cap, paused, and which posting hosts this network reaches.", _schema({})),
    "tiktok_check": (t_check, "Dry run for one passed pack: caption lint (ttpolicy, also the script), hashtags cut to five, link-in-bio only, AI label, "
                              "brand disclosure, already posted, cap, and the video file against TikTok's specs. Posts nothing.",
                     _schema({**PACK, "private_test": {"type": "boolean", "description": "Check as a private test post (cap not applied)"}})),
    "tiktok_post": (t_post, "Post one passed pack to TikTok with the AI-generated label on, after every check in tiktok_check and the account check. "
                            "Public by default; private_test=true posts SELF_ONLY and does not mark the pack as posted. Logged in the phone lane's receipts.",
                    _schema({**PACK, "private_test": {"type": "boolean"}})),
    "tiktok_result": (t_result, "Outcome of the last send of a pack (processing, posted with its URL, private, failed). Finishes the receipt.", _schema(PACK)),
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
    config.load_keys()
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
