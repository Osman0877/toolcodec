"""Minimal dependency-free stdio MCP server for examples and integration tests."""

from __future__ import annotations

import json
import sys

TOOLS = [
    {
        "name": "ping",
        "title": "Health Ping",
        "description": "Return a deterministic health check response for server connectivity.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Optional echo text.",
                }
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "add_numbers",
        "title": "Add Two Numbers",
        "description": "Compute the sum of two floating-point numbers.",
        "annotations": {"readOnlyHint": True, "idempotentHint": True},
        "inputSchema": {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "First operand."},
                "b": {"type": "number", "description": "Second operand."},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    },
]


def main() -> int:
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            req = json.loads(text)
        except json.JSONDecodeError:
            continue

        method = req.get("method")
        req_id = req.get("id")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "sample-mcp-server", "version": "0.1.0"},
                },
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            params = req.get("params") or {}
            cursor = params.get("cursor")
            if cursor is None:
                result = {"tools": TOOLS[:1], "nextCursor": "page-2"}
            else:
                result = {"tools": TOOLS[1:]}
            resp = {"jsonrpc": "2.0", "id": req_id, "result": result}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        elif req_id is not None:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
