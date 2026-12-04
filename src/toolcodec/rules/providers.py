"""Provider-specific compatibility rules (OpenAI Strict, Anthropic, Gemini, MCP)."""

from __future__ import annotations

from typing import Any

from ..models import Diagnostic, Severity, TargetFormat, ToolDefinition

_OPENAI_STRICT_DISCOURAGED = {"patternProperties", "not", "dependentRequired", "dependentSchemas"}
_GEMINI_UNSUPPORTED = {
    "$schema",
    "$id",
    "$defs",
    "definitions",
    "$ref",
    "additionalProperties",
    "patternProperties",
    "default",
    "const",
    "examples",
}


def _check_openai_strict_node(
    node: Any, path: str, tool_name: str, diagnostics: list[Diagnostic]
) -> None:
    if isinstance(node, list):
        for i, item in enumerate(node):
            _check_openai_strict_node(item, f"{path}[{i}]", tool_name, diagnostics)
        return
    if not isinstance(node, dict):
        return

    for key in _OPENAI_STRICT_DISCOURAGED:
        if key in node:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC201",
                    severity=Severity.ERROR,
                    message=f"Keyword '{key}' is unsupported in OpenAI Strict mode.",
                    tool_name=tool_name,
                    path=f"{path}.{key}",
                    provider="openai-strict",
                )
            )

    if node.get("type") == "object" or "properties" in node:
        if node.get("additionalProperties") is not False:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC202",
                    severity=Severity.ERROR,
                    message="OpenAI Strict mode requires 'additionalProperties: false' on every object.",
                    tool_name=tool_name,
                    path=f"{path}.additionalProperties",
                    provider="openai-strict",
                    suggestion="Run `toolcodec compile --target openai-strict` to normalize automatically.",
                )
            )
        props = node.get("properties")
        if isinstance(props, dict):
            req = set(node.get("required") or [])
            missing = [k for k in props.keys() if k not in req]
            if missing:
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC203",
                        severity=Severity.ERROR,
                        message=(
                            f"OpenAI Strict mode requires all properties in 'required' "
                            f"(missing: {', '.join(missing)})."
                        ),
                        tool_name=tool_name,
                        path=f"{path}.required",
                        provider="openai-strict",
                        suggestion="Include optional fields in 'required' with nullable type, or compile with toolcodec.",
                    )
                )
            for pname, pschema in props.items():
                _check_openai_strict_node(
                    pschema, f"{path}.properties.{pname}", tool_name, diagnostics
                )

    if "items" in node:
        _check_openai_strict_node(node["items"], f"{path}.items", tool_name, diagnostics)
    for comb in ("anyOf", "oneOf", "allOf"):
        if isinstance(node.get(comb), list):
            _check_openai_strict_node(node[comb], f"{path}.{comb}", tool_name, diagnostics)


def _check_gemini_node(
    node: Any, path: str, tool_name: str, diagnostics: list[Diagnostic]
) -> None:
    if isinstance(node, list):
        for i, item in enumerate(node):
            _check_gemini_node(item, f"{path}[{i}]", tool_name, diagnostics)
        return
    if not isinstance(node, dict):
        return

    for key in sorted(_GEMINI_UNSUPPORTED & set(node.keys())):
        diagnostics.append(
            Diagnostic(
                rule_id="TC204",
                severity=Severity.ERROR,
                message=f"Keyword '{key}' is rejected or unsupported in Gemini function parameter schemas.",
                tool_name=tool_name,
                path=f"{path}.{key}",
                provider="gemini",
                suggestion="Run `toolcodec compile --target gemini` to inline refs and normalize schema.",
            )
        )

    if isinstance(node.get("type"), list):
        diagnostics.append(
            Diagnostic(
                rule_id="TC205",
                severity=Severity.ERROR,
                message="Type array unions (e.g. ['string', 'null']) are not supported by Gemini; use 'nullable: true' or 'anyOf'.",
                tool_name=tool_name,
                path=f"{path}.type",
                provider="gemini",
                suggestion="Run `toolcodec compile --target gemini` to convert type unions automatically.",
            )
        )

    if isinstance(node.get("properties"), dict):
        for pname, pschema in node["properties"].items():
            _check_gemini_node(pschema, f"{path}.properties.{pname}", tool_name, diagnostics)
    if "items" in node:
        _check_gemini_node(node["items"], f"{path}.items", tool_name, diagnostics)
    for comb in ("anyOf", "oneOf", "allOf"):
        if isinstance(node.get(comb), list):
            _check_gemini_node(node[comb], f"{path}.{comb}", tool_name, diagnostics)


def _check_anthropic_node(
    node: Any, path: str, tool_name: str, diagnostics: list[Diagnostic]
) -> None:
    if isinstance(node, list):
        for i, item in enumerate(node):
            _check_anthropic_node(item, f"{path}[{i}]", tool_name, diagnostics)
        return
    if not isinstance(node, dict):
        return

    if node.get("nullable") is True:
        diagnostics.append(
            Diagnostic(
                rule_id="TC206",
                severity=Severity.WARNING,
                message="Non-standard 'nullable: true' should be a JSON Schema type union ['T', 'null'] for Anthropic.",
                tool_name=tool_name,
                path=f"{path}.nullable",
                provider="anthropic",
            )
        )

    if isinstance(node.get("properties"), dict):
        for pname, pschema in node["properties"].items():
            _check_anthropic_node(pschema, f"{path}.properties.{pname}", tool_name, diagnostics)
    if "items" in node:
        _check_anthropic_node(node["items"], f"{path}.items", tool_name, diagnostics)


def _check_mcp_tool(tool: ToolDefinition, diagnostics: list[Diagnostic]) -> None:
    if tool.annotations is None:
        diagnostics.append(
            Diagnostic(
                rule_id="TC207",
                severity=Severity.INFO,
                message=f"MCP tool '{tool.name}' does not declare safety hints (annotations.readOnlyHint / destructiveHint).",
                tool_name=tool.name,
                path="$.annotations",
                provider="mcp",
                suggestion="Add MCP tool annotations so clients can apply appropriate confirmation policies.",
            )
        )


def check_provider_rules(
    tools: list[ToolDefinition],
    providers: list[TargetFormat],
) -> list[Diagnostic]:
    """Validate tool schemas against one or more target provider rule sets."""
    diagnostics: list[Diagnostic] = []
    for tool in tools:
        for provider in providers:
            if provider == TargetFormat.OPENAI_STRICT:
                _check_openai_strict_node(
                    tool.input_schema, "$.inputSchema", tool.name, diagnostics
                )
            elif provider == TargetFormat.GEMINI:
                _check_gemini_node(
                    tool.input_schema, "$.inputSchema", tool.name, diagnostics
                )
            elif provider == TargetFormat.ANTHROPIC:
                _check_anthropic_node(
                    tool.input_schema, "$.inputSchema", tool.name, diagnostics
                )
            elif provider == TargetFormat.MCP:
                _check_mcp_tool(tool, diagnostics)
    return diagnostics
