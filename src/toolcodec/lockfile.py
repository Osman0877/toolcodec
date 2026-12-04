"""Cryptographic lockfile generation and verification to detect MCP rug pulls."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Diagnostic, Severity, ToolDefinition

LOCKFILE_VERSION = 1


def canonical_tool_digest(tool: ToolDefinition) -> str:
    """Compute a deterministic SHA-256 digest of a tool's contract and metadata."""
    payload = tool.to_canonical_dict()
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def build_lockfile(
    tools: list[ToolDefinition],
    *,
    source: str = "unknown",
) -> dict[str, Any]:
    """Build a lockfile mapping each tool name to its SHA-256 contract digest."""
    entries: dict[str, dict[str, Any]] = {}
    for tool in sorted(tools, key=lambda t: t.name):
        entries[tool.name] = {
            "sha256": canonical_tool_digest(tool),
            "description_sha256": hashlib.sha256(
                tool.description.encode("utf-8")
            ).hexdigest(),
        }
    return {
        "lockfileVersion": LOCKFILE_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "tools": entries,
    }


def write_lockfile(
    path: str | Path,
    tools: list[ToolDefinition],
    *,
    source: str = "unknown",
) -> Path:
    """Write a toolcodec lockfile to disk."""
    out_path = Path(path)
    data = build_lockfile(tools, source=source)
    out_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return out_path


def verify_lockfile(
    tools: list[ToolDefinition],
    lock_data: dict[str, Any],
) -> list[Diagnostic]:
    """Verify current tools against a saved lockfile and report mismatches."""
    diagnostics: list[Diagnostic] = []
    locked_tools = lock_data.get("tools")
    if not isinstance(locked_tools, dict):
        return [
            Diagnostic(
                rule_id="TC500",
                severity=Severity.ERROR,
                message="Invalid lockfile: missing 'tools' mapping.",
                path="$.tools",
            )
        ]

    current_map = {t.name: t for t in tools}

    for name in sorted(set(locked_tools.keys()) - set(current_map.keys())):
        diagnostics.append(
            Diagnostic(
                rule_id="TC501",
                severity=Severity.ERROR,
                message=f"Locked tool '{name}' is missing from current server/schema.",
                tool_name=name,
                path="$",
            )
        )

    for name in sorted(set(current_map.keys()) - set(locked_tools.keys())):
        diagnostics.append(
            Diagnostic(
                rule_id="TC502",
                severity=Severity.ERROR,
                message=f"Unapproved new tool '{name}' not present in lockfile.",
                tool_name=name,
                path="$",
                suggestion="Audit the new tool and run `toolcodec lock create` to update the lockfile.",
            )
        )

    for name in sorted(set(current_map.keys()) & set(locked_tools.keys())):
        expected = locked_tools[name]
        if not isinstance(expected, dict) or "sha256" not in expected:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC500",
                    severity=Severity.ERROR,
                    message=f"Malformed lockfile entry for tool '{name}'.",
                    tool_name=name,
                )
            )
            continue

        actual_hash = canonical_tool_digest(current_map[name])
        if actual_hash != expected["sha256"]:
            desc_hash = hashlib.sha256(
                current_map[name].description.encode("utf-8")
            ).hexdigest()
            if desc_hash != expected.get("description_sha256"):
                msg = (
                    f"Tool '{name}' description/metadata mutated since lockfile "
                    "(possible MCP rug pull)."
                )
            else:
                msg = f"Tool '{name}' schema mutated since lockfile."
            diagnostics.append(
                Diagnostic(
                    rule_id="TC503",
                    severity=Severity.ERROR,
                    message=msg,
                    tool_name=name,
                    path="$",
                    suggestion="Inspect `toolcodec diff` before regenerating the lockfile.",
                )
            )

    return diagnostics
