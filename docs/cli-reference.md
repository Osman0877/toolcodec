# CLI Reference

## `toolcodec lint`

```bash
toolcodec lint <source> [--mcp-cmd CMD] [--provider all] [--format text|json|markdown|sarif] [--fail-on error|warning|none] [--max-tool-tokens 500] [--no-security]
```

## `toolcodec compile`

```bash
toolcodec compile <source> --target openai|openai-strict|anthropic|gemini|bedrock|mcp|canonical [--wrapped] [-o OUTPUT] [--quiet] [--strict-compile]
```

### Amazon Bedrock Converse

```bash
toolcodec compile examples/sample_mcp_tools.json --target bedrock --wrapped --strict-compile
```

By default, `--target bedrock` emits a list of `{"toolSpec": …}` entries for
`toolConfig.tools`. With `--wrapped`, the result is `{"toolConfig": {"tools": […]}}`.
The compiler places the object schema under `toolSpec.inputSchema.json` and omits
empty descriptions. It does not contact AWS.

Names must contain 1–64 ASCII letters, digits, underscores or hyphens. The
compiler replaces other characters with underscores, truncates long names and
uses `unnamed_tool` for an empty name (warning `TC405`). An explicit non-object
root type skips that tool with error `TC406`. Use `--strict-compile` to exit 1
on errors; valid tools are still emitted.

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
