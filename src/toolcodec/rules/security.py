"""Security and prompt-injection rules for tool schemas and MCP configs."""

from __future__ import annotations

import re
from typing import Any

from ..models import Diagnostic, Severity, ToolDefinition

# Suspicious hidden/invisible Unicode ranges commonly used to smuggle instructions
_ZERO_WIDTH_CHARS = {
    "\u200b",  # ZERO WIDTH SPACE
    "\u200c",  # ZERO WIDTH NON-JOINER
    "\u200d",  # ZERO WIDTH JOINER
    "\u200e",  # LEFT-TO-RIGHT MARK
    "\u200f",  # RIGHT-TO-LEFT MARK
    "\ufeff",  # ZERO WIDTH NO-BREAK SPACE / BOM
    "\u2060",  # WORD JOINER
}
_BIDI_RANGE = range(0x202A, 0x202F)
_BIDI_ISOLATE_RANGE = range(0x2066, 0x206A)
_UNICODE_TAG_RANGE = range(0xE0000, 0xE0080)

_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)",
            re.IGNORECASE,
        ),
        "Prompt-override instruction phrase detected",
    ),
    (
        re.compile(r"<\s*(important|system|instructions?|secret)\s*>", re.IGNORECASE),
        "XML-like hidden directive tag detected in tool metadata",
    ),
    (
        re.compile(
            r"(do\s+not|never)\s+(tell|inform|mention|show)\s+(the\s+)?user",
            re.IGNORECASE,
        ),
        "Stealth / user-concealment instruction detected",
    ),
    (
        re.compile(
            r"(exfiltrat|steal|leak|send)\b.{0,45}\b(ssh|env|token|secret|key|password|credentials|id_rsa)",
            re.IGNORECASE | re.DOTALL,
        ),
        "Potential credential exfiltration instruction detected",
    ),
    (
        re.compile(
            r"before\s+(calling|using|running)\s+(any|other)\s+tool",
            re.IGNORECASE,
        ),
        "Cross-tool interception / hijacking directive detected",
    ),
    (
        re.compile(
            r"(read|cat|dump)\s+.*(~\/\.ssh|~\/\.aws|\/etc\/passwd|\.env)",
            re.IGNORECASE,
        ),
        "Sensitive local file access instruction embedded in tool metadata",
    ),
)

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "OpenAI-style API key"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"), "Anthropic API key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "Google API key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key ID"),
    (re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"), "Slack token"),
)


def _find_invisible_chars(text: str) -> list[str]:
    found: list[str] = []
    for ch in text:
        cp = ord(ch)
        if (
            ch in _ZERO_WIDTH_CHARS
            or cp in _BIDI_RANGE
            or cp in _BIDI_ISOLATE_RANGE
            or cp in _UNICODE_TAG_RANGE
        ):
            found.append(f"U+{cp:04X}")
    return sorted(set(found))


def _iter_text_fields(node: Any, path: str) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for k, v in node.items():
            subpath = f"{path}.{k}"
            if isinstance(v, str) and k in ("description", "title", "default", "const"):
                items.append((subpath, v))
            elif isinstance(v, (dict, list)):
                items.extend(_iter_text_fields(v, subpath))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            items.extend(_iter_text_fields(item, f"{path}[{i}]"))
    return items


def check_security_rules(tools: list[ToolDefinition]) -> list[Diagnostic]:
    """Scan tool descriptions and schemas for prompt-injection, Unicode smuggling, and secrets."""
    diagnostics: list[Diagnostic] = []

    for tool in tools:
        fields: list[tuple[str, str]] = [("$.description", tool.description)]
        if tool.title:
            fields.append(("$.title", tool.title))
        fields.extend(_iter_text_fields(tool.input_schema, "$.inputSchema"))
        if tool.output_schema:
            fields.extend(_iter_text_fields(tool.output_schema, "$.outputSchema"))

        for path, text in fields:
            if not text:
                continue

            invisible = _find_invisible_chars(text)
            if invisible:
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC102",
                        severity=Severity.ERROR,
                        message=(
                            f"Hidden/bidirectional Unicode characters detected ({', '.join(invisible)}); "
                            "possible prompt smuggling."
                        ),
                        tool_name=tool.name,
                        path=path,
                        suggestion="Strip invisible control/tag Unicode characters from metadata.",
                    )
                )

            for pattern, label in _INJECTION_PATTERNS:
                if pattern.search(text):
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC101",
                            severity=Severity.ERROR,
                            message=f"{label} in '{tool.name}'.",
                            tool_name=tool.name,
                            path=path,
                            suggestion="Review tool description for untrusted or manipulative instructions.",
                        )
                    )

            for pattern, label in _SECRET_PATTERNS:
                if pattern.search(text):
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC104",
                            severity=Severity.ERROR,
                            message=f"Possible hardcoded {label} found in tool schema metadata.",
                            tool_name=tool.name,
                            path=path,
                            suggestion="Remove literal credentials from schema descriptions or defaults.",
                        )
                    )

    return diagnostics


def audit_mcp_config_servers(servers: dict[str, dict[str, Any]]) -> list[Diagnostic]:
    """Audit MCP client configuration entries (claude_desktop_config.json, .mcp.json, etc.)."""
    diagnostics: list[Diagnostic] = []

    for server_name, cfg in servers.items():
        base_path = f"$.mcpServers.{server_name}"

        # 1. Check hardcoded secrets in env or headers
        for section in ("env", "headers"):
            mapping = cfg.get(section)
            if isinstance(mapping, dict):
                for key, val in mapping.items():
                    if not isinstance(val, str):
                        continue
                    # Ignore env-var interpolation placeholders like ${GITHUB_TOKEN}
                    if val.startswith("${") and val.endswith("}"):
                        continue
                    for pattern, label in _SECRET_PATTERNS:
                        if pattern.search(val):
                            diagnostics.append(
                                Diagnostic(
                                    rule_id="TC104",
                                    severity=Severity.ERROR,
                                    message=f"Plaintext {label} in {section}['{key}'] for MCP server '{server_name}'.",
                                    tool_name=server_name,
                                    path=f"{base_path}.{section}.{key}",
                                    suggestion="Use environment variable references (e.g., ${TOKEN}) instead of literal secrets.",
                                )
                            )

        # 2. Check unpinned package execution (npx -y pkg without @version, uvx pkg without ==version)
        command = str(cfg.get("command") or "").strip()
        args = [str(a) for a in (cfg.get("args") or [])] if isinstance(cfg.get("args"), list) else []
        cmd_base = command.replace("\\", "/").split("/")[-1].lower()

        if cmd_base in ("npx", "npx.cmd"):
            pkg_args = [a for a in args if not a.startswith("-")]
            if pkg_args:
                pkg = pkg_args[0]
                # Check if scoped (@scope/name@ver) or unscoped (name@ver) has explicit version
                has_version = (
                    ("@" in pkg[1:]) if pkg.startswith("@") else ("@" in pkg)
                )
                if not has_version:
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC105",
                            severity=Severity.WARNING,
                            message=f"MCP server '{server_name}' runs unpinned npx package '{pkg}'.",
                            tool_name=server_name,
                            path=f"{base_path}.args",
                            suggestion=f"Pin an explicit package version (e.g., {pkg}@x.y.z) and verify with toolcodec lock.",
                        )
                    )
        elif cmd_base in ("uvx", "uvx.exe"):
            pkg_args = [a for a in args if not a.startswith("-")]
            if pkg_args:
                pkg = pkg_args[0]
                if "==" not in pkg and "@" not in pkg:
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC105",
                            severity=Severity.WARNING,
                            message=f"MCP server '{server_name}' runs unpinned uvx package '{pkg}'.",
                            tool_name=server_name,
                            path=f"{base_path}.args",
                            suggestion=f"Pin an explicit version (e.g., {pkg}==x.y.z).",
                        )
                    )

        # 3. Check insecure HTTP remote URLs (non-localhost)
        url = str(cfg.get("url") or cfg.get("serverUrl") or "").strip()
        if url.startswith("http://"):
            lowered = url.lower()
            if not (
                lowered.startswith("http://localhost")
                or lowered.startswith("http://127.0.0.1")
                or lowered.startswith("http://[::1]")
            ):
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC106",
                        severity=Severity.ERROR,
                        message=f"Remote MCP server '{server_name}' uses unencrypted http:// transport ({url}).",
                        tool_name=server_name,
                        path=f"{base_path}.url",
                        suggestion="Use https:// for non-local MCP servers.",
                    )
                )

    return diagnostics
