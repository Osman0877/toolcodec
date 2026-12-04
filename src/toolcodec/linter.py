"""Unified linting entry points for tool schemas and MCP configs."""

from __future__ import annotations

from typing import Sequence

from .models import Diagnostic, TargetFormat, ToolDefinition
from .rules import (
    audit_mcp_config_servers,
    check_common_rules,
    check_provider_rules,
    check_security_rules,
)

DEFAULT_PROVIDERS: tuple[TargetFormat, ...] = (
    TargetFormat.OPENAI_STRICT,
    TargetFormat.ANTHROPIC,
    TargetFormat.GEMINI,
    TargetFormat.MCP,
)


def parse_providers(providers: Sequence[str | TargetFormat] | None) -> list[TargetFormat]:
    """Resolve provider names (including 'all') into TargetFormat enums."""
    if not providers:
        return list(DEFAULT_PROVIDERS)
    resolved: list[TargetFormat] = []
    for item in providers:
        if isinstance(item, TargetFormat):
            if item not in resolved:
                resolved.append(item)
            continue
        cleaned = item.strip().lower()
        if cleaned == "all":
            for default_p in DEFAULT_PROVIDERS:
                if default_p not in resolved:
                    resolved.append(default_p)
        else:
            fmt = TargetFormat(cleaned)
            if fmt not in resolved:
                resolved.append(fmt)
    return resolved


def lint_tools(
    tools: list[ToolDefinition],
    *,
    providers: Sequence[str | TargetFormat] | None = None,
    max_tool_tokens: int = 500,
    include_security: bool = True,
) -> list[Diagnostic]:
    """Run structural, security, and cross-provider compatibility checks."""
    target_providers = parse_providers(providers)
    diagnostics: list[Diagnostic] = []
    diagnostics.extend(check_common_rules(tools, max_tool_tokens=max_tool_tokens))
    if include_security:
        diagnostics.extend(check_security_rules(tools))
    diagnostics.extend(check_provider_rules(tools, target_providers))
    return diagnostics


__all__ = ["audit_mcp_config_servers", "lint_tools", "parse_providers"]
