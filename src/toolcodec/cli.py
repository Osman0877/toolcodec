"""Command-line interface for toolcodec."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .compiler import compact_input_schema, compile_tools
from .differ import diff_tools
from .formatters import (
    format_diagnostics_json,
    format_diagnostics_markdown,
    format_diagnostics_sarif,
    format_diagnostics_text,
    format_diff_markdown,
    format_diff_text,
    format_profile_markdown,
    format_profile_text,
)
from .linter import audit_mcp_config_servers, lint_tools
from .loaders import (
    ToolLoadError,
    load_json_file,
    load_mcp_config,
    load_tools_from_file,
    load_tools_from_payload,
    parse_json_payload,
)
from .lockfile import verify_lockfile, write_lockfile
from .mcp_client import MCPClientError, inspect_stdio_mcp_server
from .models import ChangeImpact, Diagnostic, Severity, TargetFormat, ToolDefinition
from .profiler import estimate_text_tokens, profile_toolset

__version__ = "0.1.0"


def _load_source_tools(
    source: str | None,
    *,
    mcp_cmd: str | None = None,
    timeout: float = 15.0,
) -> tuple[list[ToolDefinition], str]:
    if mcp_cmd:
        tools = inspect_stdio_mcp_server(mcp_cmd, timeout=timeout)
        return tools, f"mcp-stdio:{mcp_cmd}"

    if source is None or source == "-":
        raw = sys.stdin.read()
        payload = parse_json_payload(raw, allow_jsonc=True)
        return load_tools_from_payload(payload), "<stdin>"

    return load_tools_from_file(source), str(source)


def _should_fail(diagnostics: list[Diagnostic], fail_on: str) -> bool:
    if fail_on == "none":
        return False
    threshold = Severity.WARNING if fail_on == "warning" else Severity.ERROR
    return any(d.severity.rank >= threshold.rank for d in diagnostics)


def _emit_diagnostics(
    diagnostics: list[Diagnostic],
    fmt: str,
    *,
    artifact_uri: str = "tools.json",
) -> None:
    if fmt == "json":
        print(format_diagnostics_json(diagnostics))
    elif fmt == "markdown":
        print(format_diagnostics_markdown(diagnostics))
    elif fmt == "sarif":
        print(
            format_diagnostics_sarif(
                diagnostics, artifact_uri=artifact_uri, tool_version=__version__
            )
        )
    else:
        print(format_diagnostics_text(diagnostics))


def _cmd_lint(args: argparse.Namespace) -> int:
    tools, src_label = _load_source_tools(
        args.source, mcp_cmd=args.mcp_cmd, timeout=args.timeout
    )
    providers = [p.strip() for p in args.provider.split(",") if p.strip()]
    diagnostics = lint_tools(
        tools,
        providers=providers,
        max_tool_tokens=args.max_tool_tokens,
        include_security=not args.no_security,
    )
    _emit_diagnostics(diagnostics, args.format, artifact_uri=src_label)
    return 1 if _should_fail(diagnostics, args.fail_on) else 0


def _cmd_compile(args: argparse.Namespace) -> int:
    tools, _ = _load_source_tools(
        args.source, mcp_cmd=args.mcp_cmd, timeout=args.timeout
    )
    result = compile_tools(tools, args.target)

    if args.wrapped:
        if result.target == TargetFormat.GEMINI:
            output_obj: object = [{"functionDeclarations": result.tools}]
        elif result.target in (TargetFormat.MCP, TargetFormat.CANONICAL):
            output_obj = {"tools": result.tools}
        else:
            output_obj = result.tools
    else:
        output_obj = result.tools

    rendered = json.dumps(output_obj, indent=2, ensure_ascii=False)
    if args.compact:
        if result.target in (TargetFormat.MCP, TargetFormat.CANONICAL):
            for tool in result.tools:
                tool["inputSchema"] = compact_input_schema(tool["inputSchema"], result.target)
        compact = json.dumps(output_obj, separators=(",", ":"), ensure_ascii=False)
        if not args.quiet:
            saved = estimate_text_tokens(rendered) - estimate_text_tokens(compact)
            print(f"Compact: {saved} estimated tokens saved", file=sys.stderr)
        rendered = compact
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    if result.diagnostics and not args.quiet:
        print(format_diagnostics_text(result.diagnostics), file=sys.stderr)

    if args.strict_compile and result.has_errors:
        return 1
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    old_tools = load_tools_from_file(args.old)
    new_tools = load_tools_from_file(args.new)
    changes = diff_tools(old_tools, new_tools)

    if args.format == "json":
        payload = {
            "summary": {
                "total": len(changes),
                "breaking": sum(1 for c in changes if c.impact == ChangeImpact.BREAKING),
                "non_breaking": sum(
                    1 for c in changes if c.impact == ChangeImpact.NON_BREAKING
                ),
                "patch": sum(1 for c in changes if c.impact == ChangeImpact.PATCH),
            },
            "changes": [c.to_dict() for c in changes],
        }
        print(json.dumps(payload, indent=2))
    elif args.format == "markdown":
        print(format_diff_markdown(changes))
    else:
        print(format_diff_text(changes))

    if args.fail_on_breaking and any(c.impact == ChangeImpact.BREAKING for c in changes):
        return 1
    return 0


def _cmd_profile(args: argparse.Namespace) -> int:
    tools, _ = _load_source_tools(
        args.source, mcp_cmd=args.mcp_cmd, timeout=args.timeout
    )
    prof = profile_toolset(tools, top_n=args.top)

    if args.format == "json":
        print(json.dumps(prof.to_dict(), indent=2))
    elif args.format == "markdown":
        print(format_profile_markdown(prof))
    else:
        print(format_profile_text(prof))

    if args.max_total_tokens is not None and prof.total_tokens > args.max_total_tokens:
        print(
            f"ERROR: Total estimated tokens ({prof.total_tokens}) exceeds budget ({args.max_total_tokens}).",
            file=sys.stderr,
        )
        return 1
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    tools = inspect_stdio_mcp_server(args.cmd, timeout=args.timeout)
    payload = {"tools": [t.to_canonical_dict() for t in tools]}
    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


def _cmd_lock(args: argparse.Namespace) -> int:
    tools, src_label = _load_source_tools(
        args.source, mcp_cmd=args.mcp_cmd, timeout=args.timeout
    )
    if args.lock_action == "create":
        out = write_lockfile(args.lockfile, tools, source=src_label)
        print(f"Wrote lockfile for {len(tools)} tool(s) to {out}")
        return 0

    # verify
    lock_data = load_json_file(args.lockfile)
    if not isinstance(lock_data, dict):
        raise ToolLoadError("Lockfile must contain a JSON object.")
    diagnostics = verify_lockfile(tools, lock_data)
    _emit_diagnostics(diagnostics, args.format, artifact_uri=args.lockfile)
    return 1 if diagnostics else 0


def _cmd_audit_config(args: argparse.Namespace) -> int:
    payload = load_json_file(args.config)
    servers = load_mcp_config(payload)
    diagnostics = audit_mcp_config_servers(servers)
    _emit_diagnostics(diagnostics, args.format, artifact_uri=args.config)
    return 1 if _should_fail(diagnostics, args.fail_on) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="toolcodec",
        description="Compile, lint, diff, lock, and profile AI tool & MCP schemas.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # lint
    p_lint = sub.add_parser("lint", help="Lint schemas for provider compatibility & security.")
    p_lint.add_argument("source", nargs="?", help="Path to JSON/JSONC schema file (or '-' for stdin).")
    p_lint.add_argument("--mcp-cmd", help="Command to spawn a stdio MCP server and lint its tools.")
    p_lint.add_argument("--timeout", type=float, default=15.0, help="MCP server timeout in seconds.")
    p_lint.add_argument(
        "--provider",
        default="all",
        help="Comma-separated targets: all, openai-strict, anthropic, gemini, mcp.",
    )
    p_lint.add_argument(
        "--format",
        choices=("text", "json", "markdown", "sarif"),
        default="text",
    )
    p_lint.add_argument(
        "--fail-on",
        choices=("error", "warning", "none"),
        default="error",
    )
    p_lint.add_argument("--max-tool-tokens", type=int, default=500)
    p_lint.add_argument("--no-security", action="store_true")
    p_lint.set_defaults(func=_cmd_lint)

    # compile
    p_comp = sub.add_parser("compile", help="Compile/transpile tools to a target provider schema.")
    p_comp.add_argument("source", nargs="?", help="Path to JSON/JSONC schema file (or '-' for stdin).")
    p_comp.add_argument("--mcp-cmd", help="Command to spawn a stdio MCP server and compile its tools.")
    p_comp.add_argument("--timeout", type=float, default=15.0)
    p_comp.add_argument(
        "--target",
        required=True,
        choices=("canonical", "mcp", "openai", "openai-strict", "anthropic", "gemini"),
    )
    p_comp.add_argument("-o", "--output", help="Write compiled JSON to file.")
    p_comp.add_argument("--wrapped", action="store_true", help="Wrap output in provider envelope.")
    p_comp.add_argument(
        "--compact", action="store_true",
        help="Minify JSON and share repeated object properties in eligible input schemas.",
    )
    p_comp.add_argument("--quiet", action="store_true", help="Suppress compiler diagnostics on stderr.")
    p_comp.add_argument("--strict-compile", action="store_true", help="Exit 1 on compilation errors.")
    p_comp.set_defaults(func=_cmd_compile)

    # diff
    p_diff = sub.add_parser("diff", help="Detect breaking vs non-breaking tool schema changes.")
    p_diff.add_argument("old", help="Baseline tool schema file.")
    p_diff.add_argument("new", help="Updated tool schema file.")
    p_diff.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    p_diff.add_argument(
        "--fail-on-breaking",
        action="store_true",
        help="Exit with code 1 if any breaking changes are detected.",
    )
    p_diff.set_defaults(func=_cmd_diff)

    # profile
    p_prof = sub.add_parser("profile", help="Estimate context token footprint of tool schemas.")
    p_prof.add_argument("source", nargs="?", help="Path to JSON/JSONC schema file (or '-' for stdin).")
    p_prof.add_argument("--mcp-cmd", help="Command to spawn a stdio MCP server and profile its tools.")
    p_prof.add_argument("--timeout", type=float, default=15.0)
    p_prof.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    p_prof.add_argument("--top", type=int, default=5, help="Top N heaviest properties per tool.")
    p_prof.add_argument("--max-total-tokens", type=int, help="Fail if total estimated tokens exceed budget.")
    p_prof.set_defaults(func=_cmd_profile)

    # inspect
    p_insp = sub.add_parser("inspect", help="Introspect a live stdio MCP server via JSON-RPC 2.0.")
    p_insp.add_argument("--cmd", required=True, help="Command line to start the stdio MCP server.")
    p_insp.add_argument("--timeout", type=float, default=15.0)
    p_insp.add_argument("-o", "--output", help="Write extracted MCP tools JSON to file.")
    p_insp.set_defaults(func=_cmd_inspect)

    # lock
    p_lock = sub.add_parser("lock", help="Create or verify cryptographic tool schema lockfiles.")
    p_lock.add_argument("lock_action", choices=("create", "verify"))
    p_lock.add_argument("source", nargs="?", help="Path to JSON/JSONC schema file (or '-' for stdin).")
    p_lock.add_argument("--mcp-cmd", help="Command to spawn a stdio MCP server.")
    p_lock.add_argument("--timeout", type=float, default=15.0)
    p_lock.add_argument("--lockfile", default="toolcodec.lock.json")
    p_lock.add_argument("--format", choices=("text", "json", "markdown", "sarif"), default="text")
    p_lock.set_defaults(func=_cmd_lock)

    # audit-config
    p_cfg = sub.add_parser(
        "audit-config",
        help="Audit MCP client configuration files (.mcp.json, claude_desktop_config.json, etc.).",
    )
    p_cfg.add_argument("config", help="Path to MCP client configuration JSON/JSONC file.")
    p_cfg.add_argument("--format", choices=("text", "json", "markdown", "sarif"), default="text")
    p_cfg.add_argument("--fail-on", choices=("error", "warning", "none"), default="error")
    p_cfg.set_defaults(func=_cmd_audit_config)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.func(args))
    except (ToolLoadError, MCPClientError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
