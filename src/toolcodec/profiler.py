"""Deterministic token-budget and complexity profiler for AI tool schemas."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from .models import ToolDefinition, ToolTokenProfile, ToolsetProfile

# Tokenize alphanumeric chunks, punctuation runs, and whitespace compactly.
_TOKEN_CHUNK_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]+|\s+")


def estimate_text_tokens(text: str) -> int:
    """Estimate LLM tokens deterministically without external tokenizer packages.

    Calibrated to approximate BPE (cl100k / o200k / Claude) token counts for
    prose and compact JSON tool definitions.
    """
    if not text:
        return 0
    count = 0
    for match in _TOKEN_CHUNK_RE.finditer(text):
        chunk = match.group(0)
        if chunk.isspace():
            # Whitespace usually merges into adjacent JSON/prose tokens.
            if "\n" in chunk:
                count += chunk.count("\n")
            continue
        if chunk.isalnum() or "_" in chunk:
            # CamelCase / snake_case identifiers average ~4 chars per token.
            count += max(1, math.ceil(len(chunk) / 4))
        else:
            # Punctuation clusters like `": ` or `":{` often compress to 1 token per 2 chars.
            count += max(1, math.ceil(len(chunk) / 2))
    return count


def estimate_json_tokens(obj: Any) -> int:
    """Estimate tokens for a compactly serialized JSON object."""
    if obj is None:
        return 0
    serialized = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    return estimate_text_tokens(serialized)


def _schema_depth(node: Any, depth: int = 0) -> int:
    if isinstance(node, dict):
        children = [
            _schema_depth(v, depth + 1)
            for k, v in node.items()
            if k in ("properties", "items", "anyOf", "oneOf", "allOf", "$defs", "definitions")
        ]
        if not children:
            return depth
        return max(children)
    if isinstance(node, list):
        if not node:
            return depth
        return max(_schema_depth(item, depth) for item in node)
    return depth


def _count_properties(schema: dict[str, Any]) -> int:
    props = schema.get("properties")
    if not isinstance(props, dict):
        return 0
    total = len(props)
    for val in props.values():
        if isinstance(val, dict):
            total += _count_properties(val)
    return total


def profile_tool(tool: ToolDefinition, top_n: int = 5) -> ToolTokenProfile:
    """Compute a token and structural complexity profile for a single tool."""
    name_tokens = estimate_text_tokens(tool.name)
    desc_tokens = estimate_text_tokens(tool.description)
    input_tokens = estimate_json_tokens(tool.input_schema)
    output_tokens = estimate_json_tokens(tool.output_schema) if tool.output_schema else 0

    # Add small fixed wrapper overhead (~6 tokens for tool envelope keys).
    total = 6 + name_tokens + desc_tokens + input_tokens + output_tokens

    prop_scores: list[tuple[str, int]] = []
    props = tool.input_schema.get("properties")
    if isinstance(props, dict):
        for pname, pschema in props.items():
            ptokens = estimate_text_tokens(pname) + estimate_json_tokens(pschema)
            prop_scores.append((pname, ptokens))
        prop_scores.sort(key=lambda item: item[1], reverse=True)

    return ToolTokenProfile(
        tool_name=tool.name,
        total_tokens=total,
        name_tokens=name_tokens,
        description_tokens=desc_tokens,
        input_schema_tokens=input_tokens,
        output_schema_tokens=output_tokens,
        property_count=_count_properties(tool.input_schema),
        max_depth=_schema_depth(tool.input_schema),
        heaviest_properties=tuple(prop_scores[:top_n]),
    )


def profile_toolset(tools: list[ToolDefinition], top_n: int = 5) -> ToolsetProfile:
    """Compute token profiles across all tools sorted from heaviest to lightest."""
    profiles = [profile_tool(tool, top_n=top_n) for tool in tools]
    profiles.sort(key=lambda p: p.total_tokens, reverse=True)
    total = sum(p.total_tokens for p in profiles)
    avg = (total / len(profiles)) if profiles else 0.0
    return ToolsetProfile(
        tools=tuple(profiles),
        total_tokens=total,
        average_tokens=avg,
    )
