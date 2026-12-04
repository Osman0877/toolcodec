"""Minimal JSON-RPC 2.0 over stdio MCP client for live tool introspection."""

from __future__ import annotations

import json
import os
import queue
import shlex
import subprocess
import threading
import time
from typing import Any, Sequence

from .loaders import load_tools_from_payload
from .models import ToolDefinition

MCP_PROTOCOL_VERSION = "2025-03-26"


class MCPClientError(RuntimeError):
    """Raised when spawning or communicating with a stdio MCP server fails."""


def _reader_thread(
    stream: Any,
    out_queue: queue.Queue[dict[str, Any] | None],
) -> None:
    """Read newline-delimited JSON-RPC or Content-Length framed messages."""
    try:
        while True:
            raw_line = stream.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line:
                continue

            # Support LSP-style Content-Length framing if a server emits it
            if line.lower().startswith("content-length:"):
                try:
                    length = int(line.split(":", 1)[1].strip())
                except ValueError:
                    continue
                # Consume blank header separator line(s)
                while True:
                    hdr = stream.readline()
                    if not hdr or hdr.strip() == b"":
                        break
                body = stream.read(length)
                if not body:
                    break
                try:
                    msg = json.loads(body.decode("utf-8", errors="replace"))
                    if isinstance(msg, dict):
                        out_queue.put(msg)
                except json.JSONDecodeError:
                    continue
                continue

            try:
                msg = json.loads(line)
                if isinstance(msg, dict):
                    out_queue.put(msg)
            except json.JSONDecodeError:
                # Ignore stray non-JSON stdout logs safely
                continue
    finally:
        out_queue.put(None)


def _send_message(proc: subprocess.Popen[bytes], payload: dict[str, Any]) -> None:
    if proc.stdin is None:
        raise MCPClientError("Server process stdin is not available.")
    raw = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
    try:
        proc.stdin.write(raw)
        proc.stdin.flush()
    except OSError as exc:
        raise MCPClientError(f"Failed writing to MCP server stdin: {exc}") from exc


def _wait_for_response(
    out_queue: queue.Queue[dict[str, Any] | None],
    request_id: int,
    timeout: float,
    stderr_lines: list[str],
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stderr_hint = "\n".join(stderr_lines[-10:]).strip()
            extra = f" | stderr: {stderr_hint}" if stderr_hint else ""
            raise MCPClientError(
                f"Timed out waiting for JSON-RPC response id={request_id} after {timeout}s{extra}"
            )
        try:
            msg = out_queue.get(timeout=min(remaining, 0.25))
        except queue.Empty:
            continue

        if msg is None:
            stderr_hint = "\n".join(stderr_lines[-10:]).strip()
            extra = f" | stderr: {stderr_hint}" if stderr_hint else ""
            raise MCPClientError(
                f"MCP server closed stdout before replying to id={request_id}{extra}"
            )

        if msg.get("id") == request_id:
            if "error" in msg:
                raise MCPClientError(f"MCP server returned JSON-RPC error: {msg['error']}")
            return msg


def _split_command(command: str) -> list[str]:
    if os.name == "nt":
        raw_parts = shlex.split(command, posix=False)
        cleaned: list[str] = []
        for part in raw_parts:
            if len(part) >= 2 and part[0] == part[-1] and part[0] in ('"', "'"):
                cleaned.append(part[1:-1])
            else:
                cleaned.append(part)
        return cleaned
    return shlex.split(command, posix=True)


def inspect_stdio_mcp_server(
    command: str | Sequence[str],
    *,
    env: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> list[ToolDefinition]:
    """Spawn a stdio MCP server, perform handshake, call tools/list, and return tools."""
    if isinstance(command, str):
        cmd_parts = _split_command(command)
    else:
        cmd_parts = [str(c) for c in command]

    if not cmd_parts:
        raise MCPClientError("Empty MCP server command.")

    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    try:
        proc = subprocess.Popen(
            cmd_parts,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=merged_env,
        )
    except OSError as exc:
        raise MCPClientError(f"Failed to launch MCP server {cmd_parts!r}: {exc}") from exc

    out_queue: queue.Queue[dict[str, Any] | None] = queue.Queue()
    stderr_lines: list[str] = []

    def _drain_stderr() -> None:
        if proc.stderr is None:
            return
        for raw in iter(proc.stderr.readline, b""):
            stderr_lines.append(raw.decode("utf-8", errors="replace").rstrip())

    t_out = threading.Thread(target=_reader_thread, args=(proc.stdout, out_queue), daemon=True)
    t_err = threading.Thread(target=_drain_stderr, daemon=True)
    t_out.start()
    t_err.start()

    try:
        # 1. initialize
        _send_message(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "toolcodec", "version": "0.1.0"},
                },
            },
        )
        _wait_for_response(out_queue, 1, timeout, stderr_lines)

        # 2. notifications/initialized
        _send_message(
            proc,
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
            },
        )

        # 3. tools/list (with pagination support)
        all_raw_tools: list[dict[str, Any]] = []
        cursor: str | None = None
        req_id = 2
        while True:
            params: dict[str, Any] = {}
            if cursor is not None:
                params["cursor"] = cursor
            _send_message(
                proc,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "method": "tools/list",
                    "params": params,
                },
            )
            resp = _wait_for_response(out_queue, req_id, timeout, stderr_lines)
            result = resp.get("result") or {}
            page_tools = result.get("tools") or []
            if isinstance(page_tools, list):
                all_raw_tools.extend(page_tools)
            next_cursor = result.get("nextCursor")
            if not next_cursor:
                break
            cursor = str(next_cursor)
            req_id += 1

        return load_tools_from_payload({"tools": all_raw_tools})
    finally:
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except Exception:
            proc.kill()
            proc.wait(timeout=2.0)
