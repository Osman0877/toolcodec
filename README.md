# toolcodec

[![CI](https://github.com/Osman0877/toolcodec/actions/workflows/ci.yml/badge.svg)](https://github.com/Osman0877/toolcodec/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

**Compile, lint, diff, lock, and profile AI tool & MCP schemas across OpenAI, Anthropic, Gemini, and MCP — with zero runtime dependencies.**

Every AI agent and Model Context Protocol (MCP) author runs into the same friction:
1. **Conflicting provider JSON Schema subsets:** OpenAI Strict Mode demands `additionalProperties: false` and all properties in `required`; Google Gemini rejects `$defs`/`$ref`, `$schema`, and `type: ["string", "null"]`; Anthropic expects `input_schema` and strict tool identifiers.
2. **Silent tool regressions & MCP rug pulls:** Adding a required argument or mutating a third-party MCP server description breaks downstream agents or injects hidden prompt directives.
3. **Context window bloat:** Verbose tool schemas quietly burn thousands of tokens before the user even sends a message.

`toolcodec` solves all three in a single pure-Python library, CLI, and GitHub Action with **zero third-party runtime dependencies**.

---

## Features

- **Cross-Provider Schema Compiler (`compile`):** Convert MCP `tools/list`, OpenAPI 3.x specs, OpenAI tools, Anthropic tools, or Gemini `functionDeclarations` cleanly to `openai`, `openai-strict`, `anthropic`, `gemini`, `mcp`, or `canonical`.
- **Compatibility & Security Linter (`lint`):** Validate naming, structural depth, provider incompatibilities (`TC201`–`TC207`), hidden/bidirectional Unicode smuggling (`TC102`), prompt-injection patterns (`TC101`), hardcoded secrets (`TC104`), and token budgets (`TC301`). Outputs `text`, `json`, `markdown`, or GitHub Code Scanning `sarif`.
- **Semantic Breaking-Change Differ (`diff`):** Detect removed tools, newly required parameters, narrowed enums, and incompatible type changes between versions in CI (`--fail-on-breaking`).
- **Cryptographic Rug-Pull Lockfile (`lock`):** Pin SHA-256 digests of tool schemas and descriptions in `toolcodec.lock.json` and fail CI if an upstream MCP server mutates unexpectedly.
- **Live Stdio MCP Introspector (`inspect`):** Spawn any stdio MCP server (`initialize` + `notifications/initialized` + paginated `tools/list`) to extract, lint, compile, profile, or lock live tools.
- **MCP Client Config Auditor (`audit-config`):** Scan `.mcp.json`, `claude_desktop_config.json`, `.cursor/mcp.json`, or `.vscode/mcp.json` for plaintext API keys, unpinned `npx`/`uvx` packages, and unencrypted `http://` remote endpoints.
- **Token Budget Profiler (`profile`):** Estimate context token overhead per tool and pinpoint the heaviest nested properties.

---

## Installation

### From source / GitHub (Python 3.10+)

```bash
pip install git+https://github.com/Osman0877/toolcodec.git
```

Or for local development:

```bash
git clone https://github.com/Osman0877/toolcodec.git
cd toolcodec
pip install -e .
```

Verify installation:

```bash
toolcodec --version
```

---

## Quickstart

### 1. Lint an MCP or tool schema file across all providers

```bash
toolcodec lint examples/sample_mcp_tools.json --provider all
```

Emit SARIF for GitHub Code Scanning or Markdown for PR comments:

```bash
toolcodec lint examples/sample_mcp_tools.json --provider openai-strict,gemini --format sarif > results.sarif
```

### 2. Compile an MCP schema for OpenAI Strict Mode or Google Gemini

```bash
toolcodec compile examples/sample_mcp_tools.json --target openai-strict
toolcodec compile examples/sample_mcp_tools.json --target gemini --wrapped
```

### 3. Detect breaking tool changes in CI

```bash
toolcodec diff examples/sample_tools_v1.json examples/sample_tools_v2.json --fail-on-breaking
```

### 4. Inspect, profile, and lock a live stdio MCP server

```bash
# Inspect tools/list directly from a running stdio server
toolcodec inspect --cmd "python examples/sample_mcp_server.py"

# Profile context token footprint
toolcodec profile --mcp-cmd "python examples/sample_mcp_server.py"

# Create and verify a cryptographic lockfile against rug pulls
toolcodec lock create --mcp-cmd "python examples/sample_mcp_server.py" --lockfile toolcodec.lock.json
toolcodec lock verify --mcp-cmd "python examples/sample_mcp_server.py" --lockfile toolcodec.lock.json
```

### 5. Audit an MCP client configuration file

```bash
toolcodec audit-config .mcp.json
```

---

## GitHub Action Usage

Add `toolcodec` to any repository workflow in 4 lines:

```yaml
- uses: Osman0877/toolcodec@main
  with:
    command: lint
    args: examples/sample_mcp_tools.json --provider all --fail-on error
```

---

## Python API

```python
from toolcodec import compile_tools, diff_tools, lint_tools, load_tools_from_file, profile_toolset

tools = load_tools_from_file("examples/sample_mcp_tools.json")
diagnostics = lint_tools(tools, providers=["openai-strict", "gemini"])
compiled = compile_tools(tools, target="openai-strict")
profile = profile_toolset(tools)
```

---

## Documentation

- [Architecture Overview](docs/architecture.md)
- [Provider Compatibility & Security Rules](docs/provider-rules.md)
- [Tool schema cookbook](docs/cookbook.md)
- [CLI Reference](docs/cli-reference.md)
- [Roadmap](ROADMAP.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)

---

## Contributing

Contributions are warmly welcomed! Whether it is adding a new provider adapter (Bedrock, Mistral, Cohere), a new lint rule, or an example integration, check [CONTRIBUTING.md](CONTRIBUTING.md) and our [`good first issue`](https://github.com/Osman0877/toolcodec/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) backlog.

## License

[MIT](LICENSE)
