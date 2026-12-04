# Architecture Overview

`toolcodec` separates input parsing, canonical modeling, rule evaluation, compilation, diffing, profiling, and output rendering into independent, composable modules:

```text
  MCP JSON / OpenAI / Anthropic / Gemini / OpenAPI / Live Stdio MCP Server
                                   │
                                   ▼
                         loaders.py / mcp_client.py
                                   │
                                   ▼
                        models.ToolDefinition (Canonical)
           ┌───────────────────┬───┴───────────────┬────────────────┐
           ▼                   ▼                   ▼                ▼
      compiler.py          linter.py           differ.py       profiler.py
   (openai-strict,     (common, security,   (breaking vs      (token budget
   gemini, anthropic)    provider rules)    non-breaking)     & hotspots)
           │                   │                   │                │
           └───────────────────┴───────────────────┴────────────────┘
                                   │
                                   ▼
                     formatters.py (text / json / md / sarif)
```

## Key Design Decisions

1. **Zero Runtime Dependencies:** All core functionality relies strictly on the Python 3.10+ standard library (`json`, `re`, `hashlib`, `subprocess`, `dataclasses`, `argparse`).
2. **Canonical Intermediate Representation:** `ToolDefinition` normalizes `inputSchema`, `input_schema`, `parameters`, and OpenAPI operations into one uniform structure before any rule or compiler pass runs.
3. **Rule Isolation:** Each rule category (`common.py`, `security.py`, `providers.py`) emits immutable `Diagnostic` instances with stable rule IDs (`TC001`–`TC503`), enabling easy extension by external contributors.
