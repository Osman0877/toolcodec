"""Load and normalize tool schemas and MCP client configurations."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .models import ToolDefinition


class ToolLoadError(ValueError):
    """Raised when an input file or payload cannot be parsed as tool schemas."""


def _strip_jsonc_comments(text: str) -> str:
    """Strip // line comments and /* */ block comments outside JSON strings."""
    result: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    escape = False

    while i < n:
        ch = text[i]
        if in_string:
            result.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            result.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            result.append(ch)
            i += 1

    return "".join(result)


def parse_json_payload(raw_text: str, *, allow_jsonc: bool = True) -> Any:
    """Parse JSON (or JSONC) text with clear error reporting."""
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        if allow_jsonc:
            cleaned = _strip_jsonc_comments(raw_text)
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                pass
        raise ToolLoadError(f"Invalid JSON input: {exc}") from exc


def load_json_file(path: str | Path) -> Any:
    """Read and parse a JSON/JSONC file from disk."""
    file_path = Path(path)
    if not file_path.exists():
        raise ToolLoadError(f"File not found: {file_path}")
    try:
        content = file_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ToolLoadError(f"Unable to read {file_path}: {exc}") from exc
    return parse_json_payload(content, allow_jsonc=True)


def _normalize_schema(schema: Any) -> dict[str, Any]:
    if schema is None:
        return {"type": "object", "properties": {}}
    if not isinstance(schema, dict):
        raise ToolLoadError(
            f"Expected JSON Schema object dict, got {type(schema).__name__}"
        )
    return copy.deepcopy(schema)


def _parse_single_tool(item: Any) -> ToolDefinition:
    if not isinstance(item, dict):
        raise ToolLoadError(f"Tool entry must be an object, got {type(item).__name__}")

    # OpenAI Responses / Chat Completions tool wrapper: {"type": "function", "function": {...}}
    if item.get("type") == "function" and isinstance(item.get("function"), dict):
        fn = item["function"]
        meta = {}
        if "strict" in fn:
            meta["strict"] = bool(fn["strict"])
        elif "strict" in item:
            meta["strict"] = bool(item["strict"])
        return ToolDefinition(
            name=str(fn.get("name", "")),
            description=str(fn.get("description", "") or ""),
            input_schema=_normalize_schema(fn.get("parameters")),
            source_format="openai",
            metadata=meta,
        )

    # OpenAI Responses flat function tool: {"type": "function", "name": "...", "parameters": {...}}
    if item.get("type") == "function" and "name" in item and "parameters" in item:
        meta = {"strict": bool(item["strict"])} if "strict" in item else {}
        return ToolDefinition(
            name=str(item.get("name", "")),
            description=str(item.get("description", "") or ""),
            input_schema=_normalize_schema(item.get("parameters")),
            source_format="openai-responses",
            metadata=meta,
        )

    # Anthropic tool format: {"name": ..., "input_schema": {...}}
    if "input_schema" in item:
        return ToolDefinition(
            name=str(item.get("name", "")),
            description=str(item.get("description", "") or ""),
            input_schema=_normalize_schema(item.get("input_schema")),
            source_format="anthropic",
        )

    # MCP / Canonical format: {"name": ..., "inputSchema": {...}}
    if "inputSchema" in item:
        output_schema = (
            _normalize_schema(item["outputSchema"])
            if item.get("outputSchema") is not None
            else None
        )
        annotations = (
            copy.deepcopy(item["annotations"])
            if isinstance(item.get("annotations"), dict)
            else None
        )
        return ToolDefinition(
            name=str(item.get("name", "")),
            description=str(item.get("description", "") or ""),
            input_schema=_normalize_schema(item.get("inputSchema")),
            output_schema=output_schema,
            title=str(item["title"]) if item.get("title") is not None else None,
            annotations=annotations,
            source_format="mcp",
        )

    # Gemini / OpenAI raw function declaration: {"name": ..., "parameters": {...}}
    if "parameters" in item or "parametersJsonSchema" in item:
        params = item.get("parameters", item.get("parametersJsonSchema"))
        return ToolDefinition(
            name=str(item.get("name", "")),
            description=str(item.get("description", "") or ""),
            input_schema=_normalize_schema(params),
            source_format="gemini",
        )

    # Fallback minimal tool object with name/description
    if "name" in item:
        return ToolDefinition(
            name=str(item.get("name", "")),
            description=str(item.get("description", "") or ""),
            input_schema={"type": "object", "properties": {}},
            source_format="minimal",
        )

    raise ToolLoadError(
        "Unrecognized tool definition shape; expected inputSchema, input_schema, "
        "parameters, or OpenAI function wrapper."
    )


def _resolve_openapi_ref(ref: str, root: dict[str, Any], seen: set[str]) -> dict[str, Any]:
    if not ref.startswith("#/") or ref in seen:
        return {}
    parts = [p.replace("~1", "/").replace("~0", "~") for p in ref[2:].split("/")]
    node: Any = root
    for part in parts:
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return {}
    if not isinstance(node, dict):
        return {}
    return _inline_openapi_refs(copy.deepcopy(node), root, seen | {ref})


def _inline_openapi_refs(schema: Any, root: dict[str, Any], seen: set[str]) -> Any:
    if isinstance(schema, list):
        return [_inline_openapi_refs(item, root, seen) for item in schema]
    if not isinstance(schema, dict):
        return schema
    if "$ref" in schema and isinstance(schema["$ref"], str):
        resolved = _resolve_openapi_ref(schema["$ref"], root, seen)
        merged = {k: v for k, v in schema.items() if k != "$ref"}
        for k, v in merged.items():
            resolved[k] = _inline_openapi_refs(v, root, seen)
        return resolved
    return {k: _inline_openapi_refs(v, root, seen) for k, v in schema.items()}


def _load_openapi_tools(spec: dict[str, Any]) -> list[ToolDefinition]:
    tools: list[ToolDefinition] = []
    paths = spec.get("paths")
    if not isinstance(paths, dict):
        raise ToolLoadError("OpenAPI document missing 'paths' object.")

    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    for path_str, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        shared_params = path_item.get("parameters") or []
        for method, op in path_item.items():
            if method.lower() not in http_methods or not isinstance(op, dict):
                continue
            op_id = op.get("operationId")
            if not op_id:
                slug = path_str.strip("/").replace("/", "_").replace("{", "").replace("}", "")
                op_id = f"{method.lower()}_{slug or 'root'}"

            description = (op.get("summary") or op.get("description") or "").strip()
            properties: dict[str, Any] = {}
            required: list[str] = []

            all_params = list(shared_params) + list(op.get("parameters") or [])
            for raw_param in all_params:
                param = _inline_openapi_refs(raw_param, spec, set())
                if not isinstance(param, dict) or "name" not in param:
                    continue
                pname = str(param["name"])
                pschema = copy.deepcopy(param.get("schema") or {"type": "string"})
                if param.get("description") and "description" not in pschema:
                    pschema["description"] = param["description"]
                properties[pname] = pschema
                if param.get("required") and pname not in required:
                    required.append(pname)

            req_body = op.get("requestBody")
            if isinstance(req_body, dict):
                req_body = _inline_openapi_refs(req_body, spec, set())
                content = req_body.get("content", {})
                json_media = content.get("application/json") or next(iter(content.values()), None)
                if isinstance(json_media, dict) and isinstance(json_media.get("schema"), dict):
                    body_schema = _inline_openapi_refs(json_media["schema"], spec, set())
                    if body_schema.get("type") == "object" and isinstance(
                        body_schema.get("properties"), dict
                    ):
                        for bprop, bschema in body_schema["properties"].items():
                            properties[bprop] = bschema
                        for breq in body_schema.get("required", []):
                            if breq not in required:
                                required.append(breq)
                    else:
                        properties["body"] = body_schema
                        if req_body.get("required") and "body" not in required:
                            required.append("body")

            input_schema: dict[str, Any] = {
                "type": "object",
                "properties": properties,
            }
            if required:
                input_schema["required"] = required

            tools.append(
                ToolDefinition(
                    name=str(op_id),
                    description=description,
                    input_schema=input_schema,
                    source_format="openapi",
                )
            )
    return tools


def load_tools_from_payload(payload: Any) -> list[ToolDefinition]:
    """Normalize tools from MCP, OpenAI, Anthropic, Gemini, or OpenAPI payloads."""
    if isinstance(payload, list):
        # Gemini tool wrapper list: [{"functionDeclarations": [...]}]
        if payload and all(isinstance(x, dict) and "functionDeclarations" in x for x in payload):
            tools: list[ToolDefinition] = []
            for block in payload:
                for decl in block.get("functionDeclarations", []):
                    tools.append(_parse_single_tool(decl))
            return tools
        return [_parse_single_tool(item) for item in payload]

    if isinstance(payload, dict):
        # OpenAPI 3.x spec
        if "openapi" in payload and "paths" in payload:
            return _load_openapi_tools(payload)

        # JSON-RPC response wrapper: {"jsonrpc": "2.0", "result": {"tools": [...]}}
        if isinstance(payload.get("result"), dict) and isinstance(
            payload["result"].get("tools"), list
        ):
            return [_parse_single_tool(t) for t in payload["result"]["tools"]]

        # MCP tools/list / generic {"tools": [...]}
        if isinstance(payload.get("tools"), list):
            return [_parse_single_tool(t) for t in payload["tools"]]

        # Gemini {"functionDeclarations": [...]}
        if isinstance(payload.get("functionDeclarations"), list):
            return [_parse_single_tool(t) for t in payload["functionDeclarations"]]

        # Single tool object
        if any(
            k in payload
            for k in ("inputSchema", "input_schema", "parameters", "function", "name")
        ):
            return [_parse_single_tool(payload)]

    raise ToolLoadError(
        "Unsupported JSON structure. Expected a list of tools, {'tools': [...]}, "
        "{'functionDeclarations': [...]}, JSON-RPC tools/list result, or OpenAPI 3.x spec."
    )


def load_tools_from_file(path: str | Path) -> list[ToolDefinition]:
    """Load and normalize tool definitions from a JSON/JSONC file."""
    payload = load_json_file(path)
    return load_tools_from_payload(payload)


def load_mcp_config(payload: Any) -> dict[str, dict[str, Any]]:
    """Extract server definitions from Claude/Cursor/VS Code/Windsurf MCP configs."""
    if not isinstance(payload, dict):
        raise ToolLoadError("MCP config must be a JSON object.")

    servers = payload.get("mcpServers")
    if servers is None:
        servers = payload.get("servers")
    if not isinstance(servers, dict):
        raise ToolLoadError("MCP config missing 'mcpServers' or 'servers' mapping.")

    normalized: dict[str, dict[str, Any]] = {}
    for name, cfg in servers.items():
        if isinstance(cfg, dict):
            normalized[str(name)] = copy.deepcopy(cfg)
    return normalized
