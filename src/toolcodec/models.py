"""Core data models for toolcodec."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Diagnostic severity levels ordered by criticality."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    @property
    def rank(self) -> int:
        return {Severity.INFO: 0, Severity.WARNING: 1, Severity.ERROR: 2}[self]


class TargetFormat(str, Enum):
    """Supported tool schema target formats."""

    CANONICAL = "canonical"
    MCP = "mcp"
    OPENAI = "openai"
    OPENAI_STRICT = "openai-strict"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    BEDROCK = "bedrock"


class ChangeImpact(str, Enum):
    """Semantic compatibility classification for schema diffs."""

    BREAKING = "breaking"
    NON_BREAKING = "non-breaking"
    PATCH = "patch"


@dataclass(frozen=True)
class Diagnostic:
    """A single lint, security, or compilation diagnostic."""

    rule_id: str
    severity: Severity
    message: str
    tool_name: str | None = None
    path: str = "$"
    provider: str | None = None
    suggestion: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "path": self.path,
        }
        if self.tool_name is not None:
            data["tool_name"] = self.tool_name
        if self.provider is not None:
            data["provider"] = self.provider
        if self.suggestion is not None:
            data["suggestion"] = self.suggestion
        return data


@dataclass
class ToolDefinition:
    """Provider-agnostic canonical representation of an AI / MCP tool."""

    name: str
    description: str = ""
    input_schema: dict[str, Any] = field(
        default_factory=lambda: {"type": "object", "properties": {}}
    )
    output_schema: dict[str, Any] | None = None
    title: str | None = None
    annotations: dict[str, Any] | None = None
    source_format: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_canonical_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }
        if self.title is not None:
            payload["title"] = self.title
        if self.output_schema is not None:
            payload["outputSchema"] = self.output_schema
        if self.annotations is not None:
            payload["annotations"] = self.annotations
        return payload


@dataclass
class CompileResult:
    """Result of compiling a list of canonical tools to a target format."""

    target: TargetFormat
    tools: list[dict[str, Any]]
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(d.severity == Severity.ERROR for d in self.diagnostics)


@dataclass(frozen=True)
class DiffChange:
    """A single semantic difference between two versions of a toolset."""

    tool_name: str
    impact: ChangeImpact
    category: str
    message: str
    path: str = "$"

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "impact": self.impact.value,
            "category": self.category,
            "message": self.message,
            "path": self.path,
        }


@dataclass(frozen=True)
class ToolTokenProfile:
    """Estimated context-window token usage for a single tool."""

    tool_name: str
    total_tokens: int
    name_tokens: int
    description_tokens: int
    input_schema_tokens: int
    output_schema_tokens: int
    property_count: int
    max_depth: int
    heaviest_properties: tuple[tuple[str, int], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "total_tokens": self.total_tokens,
            "name_tokens": self.name_tokens,
            "description_tokens": self.description_tokens,
            "input_schema_tokens": self.input_schema_tokens,
            "output_schema_tokens": self.output_schema_tokens,
            "property_count": self.property_count,
            "max_depth": self.max_depth,
            "heaviest_properties": [
                {"name": name, "tokens": tokens}
                for name, tokens in self.heaviest_properties
            ],
        }


@dataclass(frozen=True)
class ToolsetProfile:
    """Aggregate token profile across a full toolset."""

    tools: tuple[ToolTokenProfile, ...]
    total_tokens: int
    average_tokens: float
    estimation_method: str = "heuristic-cl100k-approx"

    def to_dict(self) -> dict[str, Any]:
        return {
            "estimation_method": self.estimation_method,
            "tool_count": len(self.tools),
            "total_tokens": self.total_tokens,
            "average_tokens": round(self.average_tokens, 2),
            "tools": [t.to_dict() for t in self.tools],
        }
