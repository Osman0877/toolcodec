"""Output formatters (text, JSON, Markdown, SARIF 2.1.0) for diagnostics, diffs, and profiles."""

from __future__ import annotations

import json
from typing import Any

from .models import ChangeImpact, Diagnostic, DiffChange, Severity, ToolsetProfile

_SARIF_LEVEL = {
    Severity.ERROR: "error",
    Severity.WARNING: "warning",
    Severity.INFO: "note",
}


def format_diagnostics_text(diagnostics: list[Diagnostic]) -> str:
    if not diagnostics:
        return "No issues found."
    lines: list[str] = []
    for d in diagnostics:
        loc = f"{d.tool_name} ({d.path})" if d.tool_name else d.path
        provider_tag = f" [{d.provider}]" if d.provider else ""
        lines.append(f"{d.severity.value.upper():7s} {d.rule_id}{provider_tag} {loc}: {d.message}")
        if d.suggestion:
            lines.append(f"        suggestion: {d.suggestion}")
    errors = sum(1 for d in diagnostics if d.severity == Severity.ERROR)
    warnings = sum(1 for d in diagnostics if d.severity == Severity.WARNING)
    infos = sum(1 for d in diagnostics if d.severity == Severity.INFO)
    lines.append(f"\nSummary: {errors} error(s), {warnings} warning(s), {infos} info(s)")
    return "\n".join(lines)


def format_diagnostics_json(diagnostics: list[Diagnostic]) -> str:
    payload = {
        "summary": {
            "total": len(diagnostics),
            "errors": sum(1 for d in diagnostics if d.severity == Severity.ERROR),
            "warnings": sum(1 for d in diagnostics if d.severity == Severity.WARNING),
            "info": sum(1 for d in diagnostics if d.severity == Severity.INFO),
        },
        "diagnostics": [d.to_dict() for d in diagnostics],
    }
    return json.dumps(payload, indent=2)


def format_diagnostics_markdown(diagnostics: list[Diagnostic]) -> str:
    if not diagnostics:
        return "### toolcodec Report\n\nNo issues found."
    lines = [
        "### toolcodec Report",
        "",
        "| Severity | Rule | Tool | Path | Message |",
        "| --- | --- | --- | --- | --- |",
    ]
    for d in diagnostics:
        tool = d.tool_name or "-"
        msg = d.message.replace("|", "\\|")
        lines.append(
            f"| {d.severity.value.upper()} | `{d.rule_id}` | `{tool}` | `{d.path}` | {msg} |"
        )
    return "\n".join(lines)


def format_diagnostics_sarif(
    diagnostics: list[Diagnostic],
    *,
    artifact_uri: str = "tools.json",
    tool_version: str = "0.1.0",
) -> str:
    """Emit a SARIF v2.1.0 document compatible with GitHub Code Scanning."""
    rules_seen: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for d in diagnostics:
        if d.rule_id not in rules_seen:
            rules_seen[d.rule_id] = {
                "id": d.rule_id,
                "shortDescription": {"text": f"toolcodec rule {d.rule_id}"},
                "defaultConfiguration": {"level": _SARIF_LEVEL[d.severity]},
            }
        results.append(
            {
                "ruleId": d.rule_id,
                "level": _SARIF_LEVEL[d.severity],
                "message": {
                    "text": f"[{d.tool_name or 'global'} {d.path}] {d.message}"
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": artifact_uri},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )

    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "toolcodec",
                        "version": tool_version,
                        "informationUri": "https://github.com/Osman0877/toolcodec",
                        "rules": list(rules_seen.values()),
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)


def format_diff_text(changes: list[DiffChange]) -> str:
    if not changes:
        return "No schema differences detected."
    lines = []
    for c in changes:
        lines.append(f"{c.impact.value.upper():12s} {c.tool_name} ({c.path}): {c.message}")
    breaking = sum(1 for c in changes if c.impact == ChangeImpact.BREAKING)
    non_breaking = sum(1 for c in changes if c.impact == ChangeImpact.NON_BREAKING)
    patch = sum(1 for c in changes if c.impact == ChangeImpact.PATCH)
    lines.append(
        f"\nSummary: {breaking} breaking, {non_breaking} non-breaking, {patch} patch"
    )
    return "\n".join(lines)


def format_diff_markdown(changes: list[DiffChange]) -> str:
    if not changes:
        return "### toolcodec Schema Diff\n\nNo schema differences detected."
    lines = [
        "### toolcodec Schema Diff",
        "",
        "| Impact | Tool | Category | Path | Change |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in changes:
        msg = c.message.replace("|", "\\|")
        lines.append(
            f"| {c.impact.value.upper()} | `{c.tool_name}` | `{c.category}` | `{c.path}` | {msg} |"
        )
    return "\n".join(lines)


def format_profile_text(profile: ToolsetProfile) -> str:
    if not profile.tools:
        return "No tools to profile."
    lines = [
        f"Toolset Token Profile ({profile.estimation_method})",
        f"Tools: {len(profile.tools)} | Total: ~{profile.total_tokens} tokens | Avg: ~{profile.average_tokens:.1f} tokens/tool",
        "",
        f"{'Tool':<32} {'Total':>7} {'Desc':>6} {'Schema':>7} {'Props':>6} {'Depth':>6}",
        "-" * 70,
    ]
    for t in profile.tools:
        lines.append(
            f"{t.tool_name[:32]:<32} {t.total_tokens:>7} {t.description_tokens:>6} "
            f"{t.input_schema_tokens:>7} {t.property_count:>6} {t.max_depth:>6}"
        )
    return "\n".join(lines)


def format_profile_markdown(profile: ToolsetProfile) -> str:
    lines = [
        "### toolcodec Token Profile",
        "",
        f"- **Tools:** {len(profile.tools)}",
        f"- **Estimated total tokens:** ~{profile.total_tokens}",
        f"- **Average per tool:** ~{profile.average_tokens:.1f}",
        "",
        "| Tool | Total Tokens | Description | Input Schema | Properties | Max Depth |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for t in profile.tools:
        lines.append(
            f"| `{t.tool_name}` | {t.total_tokens} | {t.description_tokens} | "
            f"{t.input_schema_tokens} | {t.property_count} | {t.max_depth} |"
        )
    return "\n".join(lines)
