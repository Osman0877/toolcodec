"""toolcodec: Compile, lint, diff, lock, and profile AI tool & MCP schemas."""

from .cli import __version__
from .compiler import compile_tools
from .differ import diff_tools
from .linter import audit_mcp_config_servers, lint_tools
from .loaders import (
    ToolLoadError,
    load_mcp_config,
    load_tools_from_file,
    load_tools_from_payload,
)
from .lockfile import build_lockfile, canonical_tool_digest, verify_lockfile, write_lockfile
from .mcp_client import MCPClientError, inspect_stdio_mcp_server
from .models import (
    ChangeImpact,
    CompileResult,
    Diagnostic,
    DiffChange,
    Severity,
    TargetFormat,
    ToolDefinition,
    ToolsetProfile,
    ToolTokenProfile,
)
from .profiler import estimate_json_tokens, estimate_text_tokens, profile_tool, profile_toolset

__all__ = [
    "__version__",
    "ChangeImpact",
    "CompileResult",
    "Diagnostic",
    "DiffChange",
    "MCPClientError",
    "Severity",
    "TargetFormat",
    "ToolDefinition",
    "ToolLoadError",
    "ToolTokenProfile",
    "ToolsetProfile",
    "audit_mcp_config_servers",
    "build_lockfile",
    "canonical_tool_digest",
    "compile_tools",
    "diff_tools",
    "estimate_json_tokens",
    "estimate_text_tokens",
    "inspect_stdio_mcp_server",
    "lint_tools",
    "load_mcp_config",
    "load_tools_from_file",
    "load_tools_from_payload",
    "profile_tool",
    "profile_toolset",
    "verify_lockfile",
    "write_lockfile",
]
