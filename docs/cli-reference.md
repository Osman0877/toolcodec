# CLI Reference

## `toolcodec lint`

```bash
toolcodec lint <source> [--mcp-cmd CMD] [--provider all] [--format text|json|markdown|sarif] [--fail-on error|warning|none] [--max-tool-tokens 500] [--no-security]
```

## `toolcodec compile`

```bash
toolcodec compile <source> --target openai|openai-strict|anthropic|gemini|mcp|canonical [--wrapped] [--compact] [-o OUTPUT] [--quiet] [--strict-compile]
```

Use `--compact` for single-line JSON. It preserves spaces inside strings and
reports estimated token savings against the usual indented output on stderr.
Add `--quiet` to suppress the report.

For MCP inputs using the default JSON Schema dialect, or MCP and canonical
inputs explicitly using draft 2020-12, repeated top-level object properties
can share a local `$defs` entry when the profiler estimates a further saving.
Each tool keeps its own definitions. Schemas with existing references,
definitions or identifiers, other dialects and provider-specific outputs
only lose formatting whitespace.

## `toolcodec diff`

```bash
toolcodec diff <old_file> <new_file> [--format text|json|markdown] [--fail-on-breaking]
```

## `toolcodec profile`

```bash
toolcodec profile <source> [--mcp-cmd CMD] [--format text|json|markdown] [--top 5] [--max-total-tokens N]
```

## `toolcodec inspect`

```bash
toolcodec inspect --cmd "<server command>" [--timeout 15] [-o tools.json]
```

## `toolcodec lock`

```bash
toolcodec lock create <source> [--mcp-cmd CMD] [--lockfile toolcodec.lock.json]
toolcodec lock verify <source> [--mcp-cmd CMD] [--lockfile toolcodec.lock.json] [--format text|json|markdown|sarif]
```

## `toolcodec audit-config`

```bash
toolcodec audit-config <mcp_config.json> [--format text|json|markdown|sarif] [--fail-on error|warning|none]
```
