"""Provider-agnostic structural and quality rules for AI tool schemas."""

from __future__ import annotations

import re
from typing import Any

from ..models import Diagnostic, Severity, ToolDefinition
from ..profiler import profile_tool

_TOOL_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _walk_schema_nodes(
    node: Any,
    path: str,
    depth: int,
    max_depth_seen: list[int],
    diagnostics: list[Diagnostic],
    tool_name: str,
) -> None:
    if depth > max_depth_seen[0]:
        max_depth_seen[0] = depth

    if isinstance(node, list):
        for idx, item in enumerate(node):
            _walk_schema_nodes(
                item, f"{path}[{idx}]", depth, max_depth_seen, diagnostics, tool_name
            )
        return

    if not isinstance(node, dict):
        return

    props = node.get("properties")
    if isinstance(props, dict):
        required = node.get("required")
        if isinstance(required, list):
            for req_name in required:
                if req_name not in props:
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC007",
                            severity=Severity.ERROR,
                            message=f"Required field '{req_name}' is not declared in 'properties'.",
                            tool_name=tool_name,
                            path=f"{path}.required",
                            suggestion=f"Add '{req_name}' to 'properties' or remove it from 'required'.",
                        )
                    )

        for prop_name, prop_schema in props.items():
            prop_path = f"{path}.properties.{prop_name}"
            if isinstance(prop_schema, dict):
                has_type_or_comb = any(
                    k in prop_schema
                    for k in ("type", "anyOf", "oneOf", "allOf", "$ref", "enum", "const")
                )
                if not has_type_or_comb:
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC005",
                            severity=Severity.WARNING,
                            message=f"Property '{prop_name}' lacks an explicit 'type', 'enum', or combinator.",
                            tool_name=tool_name,
                            path=prop_path,
                            suggestion="Specify 'type' so models generate valid argument types reliably.",
                        )
                    )
                if not str(prop_schema.get("description") or "").strip():
                    diagnostics.append(
                        Diagnostic(
                            rule_id="TC008",
                            severity=Severity.INFO,
                            message=f"Property '{prop_name}' has no description.",
                            tool_name=tool_name,
                            path=prop_path,
                            suggestion="Add a concise 1-sentence description explaining expected values or units.",
                        )
                    )
                _walk_schema_nodes(
                    prop_schema,
                    prop_path,
                    depth + 1,
                    max_depth_seen,
                    diagnostics,
                    tool_name,
                )

    if "items" in node:
        _walk_schema_nodes(
            node["items"],
            f"{path}.items",
            depth + 1,
            max_depth_seen,
            diagnostics,
            tool_name,
        )
    for comb in ("anyOf", "oneOf", "allOf"):
        if isinstance(node.get(comb), list):
            _walk_schema_nodes(
                node[comb],
                f"{path}.{comb}",
                depth + 1,
                max_depth_seen,
                diagnostics,
                tool_name,
            )


def check_common_rules(
    tools: list[ToolDefinition],
    *,
    max_tool_tokens: int = 500,
    max_depth_limit: int = 5,
    max_properties_limit: int = 30,
) -> list[Diagnostic]:
    """Run structural, naming, and token-budget checks across all tools."""
    diagnostics: list[Diagnostic] = []
    seen_names: set[str] = set()

    for idx, tool in enumerate(tools):
        name = tool.name.strip()
        if not name:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC001",
                    severity=Severity.ERROR,
                    message=f"Tool at index {idx} has an empty name.",
                    tool_name=tool.name or f"<index:{idx}>",
                    path="$.name",
                )
            )
        else:
            if not _TOOL_NAME_RE.match(name):
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC001",
                        severity=Severity.ERROR,
                        message=f"Tool name '{name}' must match ^[a-zA-Z0-9_-]{{1,64}}$.",
                        tool_name=name,
                        path="$.name",
                        suggestion="Use snake_case or kebab-case alphanumeric names up to 64 chars.",
                    )
                )
            if name in seen_names:
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC002",
                        severity=Severity.ERROR,
                        message=f"Duplicate tool name '{name}' causes tool shadowing.",
                        tool_name=name,
                        path="$.name",
                    )
                )
            seen_names.add(name)

        desc = tool.description.strip()
        if not desc:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC003",
                    severity=Severity.WARNING,
                    message=f"Tool '{name or idx}' is missing a description.",
                    tool_name=name or None,
                    path="$.description",
                    suggestion="Explain when to call the tool, key constraints, and return format.",
                )
            )
        elif len(desc) < 12:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC003",
                    severity=Severity.INFO,
                    message=f"Tool '{name or idx}' has a very brief description ({len(desc)} chars).",
                    tool_name=name or None,
                    path="$.description",
                )
            )

        schema = tool.input_schema
        if schema.get("type") != "object":
            diagnostics.append(
                Diagnostic(
                    rule_id="TC004",
                    severity=Severity.ERROR,
                    message=f"Root inputSchema must have 'type': 'object' (found {schema.get('type')!r}).",
                    tool_name=name or None,
                    path="$.inputSchema.type",
                )
            )

        max_depth_seen = [0]
        _walk_schema_nodes(
            schema, "$.inputSchema", 0, max_depth_seen, diagnostics, name or f"<index:{idx}>"
        )

        profile = profile_tool(tool)
        if profile.max_depth > max_depth_limit:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC006",
                    severity=Severity.WARNING,
                    message=f"Schema nesting depth ({profile.max_depth}) exceeds recommended limit ({max_depth_limit}).",
                    tool_name=name or None,
                    path="$.inputSchema",
                    suggestion="Flatten deeply nested parameter structures for higher tool-call accuracy.",
                )
            )
        if profile.property_count > max_properties_limit:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC006",
                    severity=Severity.WARNING,
                    message=f"Tool declares {profile.property_count} properties (recommended <= {max_properties_limit}).",
                    tool_name=name or None,
                    path="$.inputSchema.properties",
                    suggestion="Split overly broad tools into focused operations.",
                )
            )
        if profile.total_tokens > max_tool_tokens:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC301",
                    severity=Severity.WARNING,
                    message=f"Tool consumes ~{profile.total_tokens} tokens (budget threshold: {max_tool_tokens}).",
                    tool_name=name or None,
                    path="$",
                    suggestion="Trim verbose examples or deduplicate repeated nested descriptions.",
                )
            )

    return diagnostics
