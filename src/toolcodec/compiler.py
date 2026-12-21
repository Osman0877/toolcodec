"""Cross-provider tool schema compiler (OpenAI, Anthropic, Gemini, MCP)."""

from __future__ import annotations

import copy
import json
import re
from typing import Any

from .models import CompileResult, Diagnostic, Severity, TargetFormat, ToolDefinition
from .profiler import estimate_json_tokens

_VALID_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _resolve_local_refs(
    node: Any,
    defs: dict[str, Any],
    seen: frozenset[str],
    diagnostics: list[Diagnostic],
    tool_name: str,
    path: str,
) -> Any:
    """Inline local $defs / definitions references while guarding against cycles."""
    if isinstance(node, list):
        return [
            _resolve_local_refs(item, defs, seen, diagnostics, tool_name, f"{path}[{idx}]")
            for idx, item in enumerate(node)
        ]
    if not isinstance(node, dict):
        return node

    node = copy.deepcopy(node)
    if "$ref" in node and isinstance(node["$ref"], str):
        ref = node["$ref"]
        ref_key = None
        if ref.startswith("#/$defs/"):
            ref_key = ref[len("#/$defs/") :]
        elif ref.startswith("#/definitions/"):
            ref_key = ref[len("#/definitions/") :]

        if ref_key is not None and ref_key in defs:
            if ref in seen:
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC401",
                        severity=Severity.WARNING,
                        message=f"Recursive $ref '{ref}' cannot be fully inlined; replaced with generic object.",
                        tool_name=tool_name,
                        path=path,
                    )
                )
                return {"type": "object"}
            target = _resolve_local_refs(
                defs[ref_key], defs, seen | {ref}, diagnostics, tool_name, path
            )
            if isinstance(target, dict):
                extras = {
                    k: _resolve_local_refs(v, defs, seen, diagnostics, tool_name, f"{path}.{k}")
                    for k, v in node.items()
                    if k != "$ref"
                }
                merged = copy.deepcopy(target)
                merged.update(extras)
                return merged
        else:
            diagnostics.append(
                Diagnostic(
                    rule_id="TC402",
                    severity=Severity.ERROR,
                    message=f"Unresolvable $ref '{ref}' for target provider.",
                    tool_name=tool_name,
                    path=path,
                )
            )

    result: dict[str, Any] = {}
    for key, value in node.items():
        if key in ("$defs", "definitions"):
            continue
        result[key] = _resolve_local_refs(
            value, defs, seen, diagnostics, tool_name, f"{path}.{key}"
        )
    return result


def _collect_defs(schema: dict[str, Any]) -> dict[str, Any]:
    defs: dict[str, Any] = {}
    for container_key in ("$defs", "definitions"):
        raw = schema.get(container_key)
        if isinstance(raw, dict):
            defs.update(raw)
    return defs


def _make_nullable(prop_schema: dict[str, Any]) -> dict[str, Any]:
    """Convert a property schema to accept null for OpenAI Strict optional fields."""
    schema = copy.deepcopy(prop_schema)
    if "type" in schema:
        t = schema["type"]
        if isinstance(t, str) and t != "null":
            schema["type"] = [t, "null"]
            return schema
        if isinstance(t, list) and "null" not in t:
            schema["type"] = [*t, "null"]
            return schema
        return schema
    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        has_null = any(
            isinstance(opt, dict) and opt.get("type") == "null" for opt in schema["anyOf"]
        )
        if not has_null:
            schema["anyOf"].append({"type": "null"})
        return schema
    return {"anyOf": [schema, {"type": "null"}]}


def _transform_openai_strict(
    node: Any,
    diagnostics: list[Diagnostic],
    tool_name: str,
    path: str,
) -> Any:
    """Recursively enforce OpenAI Strict Structured Outputs / Function Calling rules."""
    if isinstance(node, list):
        return [
            _transform_openai_strict(item, diagnostics, tool_name, f"{path}[{i}]")
            for i, item in enumerate(node)
        ]
    if not isinstance(node, dict):
        return node

    out = copy.deepcopy(node)
    out.pop("$schema", None)

    # Convert nullable: true (Gemini/OpenAPI style) into JSON Schema type union
    if out.pop("nullable", False) is True:
        out = _make_nullable(out)

    # Convert oneOf -> anyOf when needed (OpenAI strict prefers anyOf)
    if "oneOf" in out and "anyOf" not in out:
        out["anyOf"] = out.pop("oneOf")
        diagnostics.append(
            Diagnostic(
                rule_id="TC403",
                severity=Severity.INFO,
                message="Normalized 'oneOf' to 'anyOf' for OpenAI strict compatibility.",
                tool_name=tool_name,
                path=path,
                provider="openai-strict",
            )
        )

    is_object = out.get("type") == "object" or (
        isinstance(out.get("type"), list) and "object" in out["type"]
    ) or "properties" in out
    if is_object:
        out.setdefault("type", "object")
        props = out.get("properties")
        if not isinstance(props, dict):
            props = {}
            out["properties"] = props

        existing_required = set(out.get("required") or [])
        transformed_props: dict[str, Any] = {}
        for pname, pschema in props.items():
            transformed = _transform_openai_strict(
                pschema, diagnostics, tool_name, f"{path}.properties.{pname}"
            )
            if pname not in existing_required and isinstance(transformed, dict):
                transformed = _make_nullable(transformed)
            transformed_props[pname] = transformed

        out["properties"] = transformed_props
        out["required"] = list(transformed_props.keys())
        out["additionalProperties"] = False

    if "items" in out:
        out["items"] = _transform_openai_strict(
            out["items"], diagnostics, tool_name, f"{path}.items"
        )
    for comb in ("anyOf", "allOf"):
        if comb in out and isinstance(out[comb], list):
            out[comb] = _transform_openai_strict(
                out[comb], diagnostics, tool_name, f"{path}.{comb}"
            )

    return out


_GEMINI_UNSUPPORTED_KEYS = {
    "$schema",
    "additionalProperties",
    "default",
    "examples",
    "$id",
    "patternProperties",
    "const",
}


def _transform_gemini(
    node: Any,
    diagnostics: list[Diagnostic],
    tool_name: str,
    path: str,
) -> Any:
    """Recursively adapt JSON Schema to Google Gemini Function Calling subset."""
    if isinstance(node, list):
        return [
            _transform_gemini(item, diagnostics, tool_name, f"{path}[{i}]")
            for i, item in enumerate(node)
        ]
    if not isinstance(node, dict):
        return node

    out = copy.deepcopy(node)

    # Convert const -> single-item enum
    if "const" in out and "enum" not in out:
        const_val = out["const"]
        out["enum"] = [const_val]
        if "type" not in out and isinstance(const_val, str):
            out["type"] = "string"

    # Strip unsupported Gemini keywords with warnings where semantics could narrow/widen
    for bad_key in list(out.keys()):
        if bad_key in _GEMINI_UNSUPPORTED_KEYS:
            if bad_key in ("additionalProperties", "patternProperties", "default"):
                diagnostics.append(
                    Diagnostic(
                        rule_id="TC404",
                        severity=Severity.INFO,
                        message=f"Removed '{bad_key}' which is unsupported in Gemini parameter schemas.",
                        tool_name=tool_name,
                        path=f"{path}.{bad_key}",
                        provider="gemini",
                    )
                )
            out.pop(bad_key, None)

    # Convert type: ["string", "null"] -> type: "string", nullable: true
    t = out.get("type")
    if isinstance(t, list):
        non_null = [item for item in t if item != "null"]
        has_null = "null" in t
        if len(non_null) == 1:
            out["type"] = non_null[0]
            if has_null:
                out["nullable"] = True
        elif len(non_null) > 1:
            out.pop("type", None)
            out["anyOf"] = [{"type": item} for item in non_null]
            if has_null:
                out["nullable"] = True

    if "oneOf" in out and "anyOf" not in out:
        out["anyOf"] = out.pop("oneOf")

    if "properties" in out and isinstance(out["properties"], dict):
        out["properties"] = {
            k: _transform_gemini(v, diagnostics, tool_name, f"{path}.properties.{k}")
            for k, v in out["properties"].items()
        }
    if "items" in out:
        out["items"] = _transform_gemini(out["items"], diagnostics, tool_name, f"{path}.items")
    for comb in ("anyOf", "allOf"):
        if comb in out and isinstance(out[comb], list):
            out[comb] = _transform_gemini(out[comb], diagnostics, tool_name, f"{path}.{comb}")

    return out


def _transform_anthropic(
    node: Any,
    diagnostics: list[Diagnostic],
    tool_name: str,
    path: str,
) -> Any:
    """Normalize schema for Anthropic tool use (clean JSON Schema draft object)."""
    if isinstance(node, list):
        return [
            _transform_anthropic(item, diagnostics, tool_name, f"{path}[{i}]")
            for i, item in enumerate(node)
        ]
    if not isinstance(node, dict):
        return node

    out = copy.deepcopy(node)
    if out.pop("nullable", False) is True:
        out = _make_nullable(out)

    if "properties" in out and isinstance(out["properties"], dict):
        out["properties"] = {
            k: _transform_anthropic(v, diagnostics, tool_name, f"{path}.properties.{k}")
            for k, v in out["properties"].items()
        }
    if "items" in out:
        out["items"] = _transform_anthropic(out["items"], diagnostics, tool_name, f"{path}.items")
    for comb in ("anyOf", "oneOf", "allOf"):
        if comb in out and isinstance(out[comb], list):
            out[comb] = _transform_anthropic(out[comb], diagnostics, tool_name, f"{path}.{comb}")
    return out


def _sanitize_tool_name(name: str, diagnostics: list[Diagnostic], provider: str) -> str:
    if _VALID_NAME_RE.match(name):
        return name
    sanitized = re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:64] or "unnamed_tool"
    diagnostics.append(
        Diagnostic(
            rule_id="TC405",
            severity=Severity.WARNING,
            message=f"Tool name '{name}' does not match ^[a-zA-Z0-9_-]{{1,64}}$; compiled as '{sanitized}'.",
            tool_name=name,
            path="$.name",
            provider=provider,
        )
    )
    return sanitized


def _has_schema_scope(node: Any) -> bool:
    """Conservatively skip references, resource IDs and embedded dialects."""
    if isinstance(node, list):
        return any(_has_schema_scope(item) for item in node)
    if isinstance(node, dict):
        return any(
            key.startswith("$") or key == "definitions" or _has_schema_scope(value)
            for key, value in node.items()
        )
    return False


def compact_input_schema(schema: dict[str, Any], target: TargetFormat) -> dict[str, Any]:
    """Share identical object properties within one plain 2020-12 input schema."""
    if target not in (TargetFormat.MCP, TargetFormat.CANONICAL):
        return schema
    # MCP defaults to 2020-12. Do not infer a dialect for other formats.
    dialect = "https://json-schema.org/draft/2020-12/schema"
    default = dialect if target == TargetFormat.MCP else None
    if schema.get("$schema", default) != dialect:
        return schema
    props = schema.get("properties")
    if not isinstance(props, dict) or _has_schema_scope(
        {key: value for key, value in schema.items() if key != "$schema"}
    ):
        return schema

    groups: dict[str, list[str]] = {}
    for name, child in props.items():
        if isinstance(child, dict) and child.get("type") == "object":
            key = json.dumps(child, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            groups.setdefault(key, []).append(name)

    properties = dict(props)
    definitions: dict[str, Any] = {}
    for names in groups.values():
        if len(names) < 2:
            continue
        definition = props[names[0]]
        label = f"shared{len(definitions)}"
        ref = {"$ref": f"#/$defs/{label}"}
        saved = len(names) * (estimate_json_tokens(definition) - estimate_json_tokens(ref))
        if saved <= estimate_json_tokens({label: definition}):
            continue
        definitions[label] = definition
        for name in names:
            properties[name] = dict(ref)

    if not definitions:
        return schema
    candidate = {**schema, "properties": properties, "$defs": definitions}
    return candidate if estimate_json_tokens(candidate) < estimate_json_tokens(schema) else schema


def compile_tools(
    tools: list[ToolDefinition],
    target: TargetFormat | str,
) -> CompileResult:
    """Compile canonical tool definitions into the requested provider format."""
    target_enum = TargetFormat(target) if isinstance(target, str) else target
    diagnostics: list[Diagnostic] = []
    compiled: list[dict[str, Any]] = []

    for tool in tools:
        schema = copy.deepcopy(tool.input_schema)
        if "type" not in schema:
            schema["type"] = "object"
        if schema.get("type") == "object" and "properties" not in schema:
            schema["properties"] = {}

        if target_enum == TargetFormat.CANONICAL or target_enum == TargetFormat.MCP:
            entry = tool.to_canonical_dict()
            entry["inputSchema"] = schema
            compiled.append(entry)
            continue

        safe_name = _sanitize_tool_name(tool.name, diagnostics, target_enum.value)
        defs = _collect_defs(schema)

        if target_enum == TargetFormat.OPENAI:
            resolved = (
                _resolve_local_refs(
                    schema, defs, frozenset(), diagnostics, tool.name, "$.inputSchema"
                )
                if defs
                else schema
            )
            compiled.append(
                {
                    "type": "function",
                    "function": {
                        "name": safe_name,
                        "description": tool.description,
                        "parameters": resolved,
                    },
                }
            )
        elif target_enum == TargetFormat.OPENAI_STRICT:
            resolved = (
                _resolve_local_refs(
                    schema, defs, frozenset(), diagnostics, tool.name, "$.inputSchema"
                )
                if defs
                else schema
            )
            strict_schema = _transform_openai_strict(
                resolved, diagnostics, tool.name, "$.inputSchema"
            )
            compiled.append(
                {
                    "type": "function",
                    "function": {
                        "name": safe_name,
                        "description": tool.description,
                        "strict": True,
                        "parameters": strict_schema,
                    },
                }
            )
        elif target_enum == TargetFormat.ANTHROPIC:
            anthropic_schema = _transform_anthropic(
                schema, diagnostics, tool.name, "$.inputSchema"
            )
            compiled.append(
                {
                    "name": safe_name,
                    "description": tool.description,
                    "input_schema": anthropic_schema,
                }
            )
        elif target_enum == TargetFormat.GEMINI:
            resolved = _resolve_local_refs(
                schema, defs, frozenset(), diagnostics, tool.name, "$.inputSchema"
            )
            gemini_schema = _transform_gemini(
                resolved, diagnostics, tool.name, "$.inputSchema"
            )
            compiled.append(
                {
                    "name": safe_name,
                    "description": tool.description,
                    "parameters": gemini_schema,
                }
            )

    return CompileResult(target=target_enum, tools=compiled, diagnostics=diagnostics)
