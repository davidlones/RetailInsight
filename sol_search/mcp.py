"""Local MCP stdio bridge. Path supplied only by the operator at process start."""

import json
import sys
from .connector import invoke, openapi
from . import VERSION


def handle(path, msg):
    op = msg["method"]
    p = msg.get("params", {})
    if op == "initialize":
        result = dict(
            protocolVersion="2025-06-18",
            capabilities={"tools": {}},
            serverInfo={"name": "semantic-search", "version": VERSION},
        )
    elif op == "ping":
        result = {}
    elif op == "tools/list":
        result = {
            "tools": [
                dict(
                    name="semantic_" + k.split("/")[-1],
                    description=v["post"]["responses"]["200"]["description"],
                    inputSchema=v["post"]["requestBody"]["content"]["application/json"]["schema"],
                    annotations=dict(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
                )
                for k, v in openapi()["paths"].items()
            ]
        }
    elif op == "tools/call" and p.get("name") in (
        "semantic_search",
        "semantic_sources",
        "semantic_status",
    ):
        obj = invoke(path, p["name"][9:], p.get("arguments", {}))
        result = {"content": [{"type": "text", "text": json.dumps(obj)}]}
    else:
        raise ValueError()
    return dict(jsonrpc="2.0", id=msg["id"], result=result)


def main(path):
    for line in sys.stdin:
        msg = {}
        try:
            if len(line) > 16384:
                raise ValueError()
            msg = json.loads(line)
            if "id" not in msg:
                continue
            out = handle(path, msg)
        except Exception:
            out = dict(
                jsonrpc="2.0",
                id=msg.get("id") if isinstance(msg, dict) else None,
                error=dict(code=-32602, message="Invalid read request"),
            )
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
