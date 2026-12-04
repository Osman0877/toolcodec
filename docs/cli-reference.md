# CLI Reference

## `toolcodec lint`

```bash
toolcodec lint <source> [--mcp-cmd CMD] [--provider all] [--format text|json|markdown|sarif] [--fail-on error|warning|none] [--max-tool-tokens 500] [--no-security]
```

## `toolcodec compile`

```bash
toolcodec compile <source> --target openai|openai-strict|anthropic|gemini|mcp|canonical [--wrapped] [-o OUTPUT] [--quiet] [--strict-compile]
```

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
