"""Semantic breaking-change diffing between two versions of a toolset."""

from __future__ import annotations

from typing import Any

from .models import ChangeImpact, DiffChange, ToolDefinition


def _normalize_types(schema: dict[str, Any]) -> set[str]:
    t = schema.get("type")
    if isinstance(t, str):
        return {t}
    if isinstance(t, list):
        return {str(x) for x in t}
    return set()


def _compare_schema_node(
    tool_name: str,
    old_schema: dict[str, Any],
    new_schema: dict[str, Any],
    path: str,
    changes: list[DiffChange],
) -> None:
    old_types = _normalize_types(old_schema)
    new_types = _normalize_types(new_schema)
    if old_types and new_types and old_types != new_types:
        # Widening type (adding nullable or additional union type) is non-breaking for callers
        if old_types.issubset(new_types):
            changes.append(
                DiffChange(
                    tool_name=tool_name,
                    impact=ChangeImpact.NON_BREAKING,
                    category="type_widened",
                    message=f"Type widened from {sorted(old_types)} to {sorted(new_types)}.",
                    path=path,
                )
            )
        else:
            changes.append(
                DiffChange(
                    tool_name=tool_name,
                    impact=ChangeImpact.BREAKING,
                    category="type_changed",
                    message=f"Incompatible type change from {sorted(old_types)} to {sorted(new_types)}.",
                    path=path,
                )
            )

    old_enum = old_schema.get("enum")
    new_enum = new_schema.get("enum")
    if isinstance(old_enum, list) and isinstance(new_enum, list):
        removed_vals = [v for v in old_enum if v not in new_enum]
        added_vals = [v for v in new_enum if v not in old_enum]
        if removed_vals:
            changes.append(
                DiffChange(
                    tool_name=tool_name,
                    impact=ChangeImpact.BREAKING,
                    category="enum_removed",
                    message=f"Removed enum value(s): {removed_vals}.",
                    path=f"{path}.enum",
                )
            )
        if added_vals:
            changes.append(
                DiffChange(
                    tool_name=tool_name,
                    impact=ChangeImpact.NON_BREAKING,
                    category="enum_added",
                    message=f"Added enum value(s): {added_vals}.",
                    path=f"{path}.enum",
                )
            )

    old_props = old_schema.get("properties")
    new_props = new_schema.get("properties")
    if isinstance(old_props, dict) or isinstance(new_props, dict):
        old_p = old_props if isinstance(old_props, dict) else {}
        new_p = new_props if isinstance(new_props, dict) else {}
        old_req = set(old_schema.get("required") or [])
        new_req = set(new_schema.get("required") or [])

        for pname in sorted(set(old_p.keys()) - set(new_p.keys())):
            changes.append(
                DiffChange(
                    tool_name=tool_name,
                    impact=ChangeImpact.BREAKING,
                    category="property_removed",
                    message=f"Property '{pname}' was removed.",
                    path=f"{path}.properties.{pname}",
                )
            )

        for pname in sorted(set(new_p.keys()) - set(old_p.keys())):
            if pname in new_req:
                changes.append(
                    DiffChange(
                        tool_name=tool_name,
                        impact=ChangeImpact.BREAKING,
                        category="required_property_added",
                        message=f"New required property '{pname}' added.",
                        path=f"{path}.properties.{pname}",
                    )
                )
            else:
                changes.append(
                    DiffChange(
                        tool_name=tool_name,
                        impact=ChangeImpact.NON_BREAKING,
                        category="optional_property_added",
                        message=f"New optional property '{pname}' added.",
                        path=f"{path}.properties.{pname}",
                    )
                )

        for pname in sorted(set(old_p.keys()) & set(new_p.keys())):
            if pname not in old_req and pname in new_req:
                changes.append(
                    DiffChange(
                        tool_name=tool_name,
                        impact=ChangeImpact.BREAKING,
                        category="property_made_required",
                        message=f"Previously optional property '{pname}' is now required.",
                        path=f"{path}.required",
                    )
                )
            elif pname in old_req and pname not in new_req:
                changes.append(
                    DiffChange(
                        tool_name=tool_name,
                        impact=ChangeImpact.NON_BREAKING,
                        category="property_made_optional",
                        message=f"Previously required property '{pname}' is now optional.",
                        path=f"{path}.required",
                    )
                )

            if isinstance(old_p[pname], dict) and isinstance(new_p[pname], dict):
                _compare_schema_node(
                    tool_name,
                    old_p[pname],
                    new_p[pname],
                    f"{path}.properties.{pname}",
                    changes,
                )

    if isinstance(old_schema.get("items"), dict) and isinstance(new_schema.get("items"), dict):
        _compare_schema_node(
            tool_name,
            old_schema["items"],
            new_schema["items"],
            f"{path}.items",
            changes,
        )


def diff_tools(
    old_tools: list[ToolDefinition],
    new_tools: list[ToolDefinition],
) -> list[DiffChange]:
    """Compare two toolset snapshots and classify breaking vs non-breaking changes."""
    old_map = {t.name: t for t in old_tools}
    new_map = {t.name: t for t in new_tools}
    changes: list[DiffChange] = []

    for removed_name in sorted(set(old_map.keys()) - set(new_map.keys())):
        changes.append(
            DiffChange(
                tool_name=removed_name,
                impact=ChangeImpact.BREAKING,
                category="tool_removed",
                message=f"Tool '{removed_name}' was removed.",
                path="$",
            )
        )

    for added_name in sorted(set(new_map.keys()) - set(old_map.keys())):
        changes.append(
            DiffChange(
                tool_name=added_name,
                impact=ChangeImpact.NON_BREAKING,
                category="tool_added",
                message=f"Tool '{added_name}' was added.",
                path="$",
            )
        )

    for name in sorted(set(old_map.keys()) & set(new_map.keys())):
        old_t = old_map[name]
        new_t = new_map[name]
        if old_t.description.strip() != new_t.description.strip():
            changes.append(
                DiffChange(
                    tool_name=name,
                    impact=ChangeImpact.PATCH,
                    category="description_changed",
                    message=f"Description changed for tool '{name}'.",
                    path="$.description",
                )
            )
        _compare_schema_node(
            name, old_t.input_schema, new_t.input_schema, "$.inputSchema", changes
        )

    return changes
