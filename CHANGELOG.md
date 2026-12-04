# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-04

### Added
- Zero-dependency Python 3.10+ core package and `toolcodec` CLI.
- Loaders for MCP `tools/list`, JSON-RPC envelopes, OpenAI function/Responses tools, Anthropic tools, Gemini `functionDeclarations`, OpenAPI 3.x specs, and MCP client configs (`mcpServers`/`servers`).
- Cross-provider compiler (`compile`) targeting `openai`, `openai-strict`, `anthropic`, `gemini`, `mcp`, and `canonical`.
- Modular linter (`lint`) with structural (`TC001`–`TC008`), prompt-injection & Unicode smuggling (`TC101`–`TC106`), provider compatibility (`TC201`–`TC207`), and token-budget (`TC301`) rules.
- Semantic breaking-change schema differ (`diff`) with CI exit gate (`--fail-on-breaking`).
- Cryptographic SHA-256 lockfile generator and verifier (`lock create` / `lock verify`).
- Live stdio JSON-RPC 2.0 MCP server introspector (`inspect`) with pagination support.
- MCP client configuration auditor (`audit-config`).
- Token-budget profiler (`profile`) and formatters (`text`, `json`, `markdown`, `sarif`).
- Reusable composite GitHub Action (`action.yml`) and cross-platform CI matrix.
