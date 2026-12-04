# Roadmap

`toolcodec` aims to be the standard offline-first schema compiler, linter, and contract gate for AI tool calling and MCP servers.

## v0.1.0 (Current)
- Zero-dependency Python library and CLI (`compile`, `lint`, `diff`, `profile`, `inspect`, `lock`, `audit-config`)
- Support for MCP, OpenAI, OpenAI Strict, Anthropic, Gemini, and OpenAPI 3.x inputs
- Output formatters: `text`, `json`, `markdown`, `sarif`
- Reusable GitHub Action (`action.yml`)

## v0.2.0
- Additional provider targets: AWS Bedrock Converse, Mistral, Cohere
- Streamable HTTP / SSE MCP server introspection (`inspect --url ...`)
- Configurable `.toolcodec.toml` project policy file (rule overrides, custom token budgets, allowlists)
- PyPI release automation via Trusted Publishing (OIDC)

## v0.3.0
- Python AST / decorator extractor (`@mcp.tool()` / Pydantic function signature inspection without executing server code)
- TypeScript / Zod schema extractor helper
- Schema compaction mode (`compile --compact`) to strip redundant phrasing and deduplicate repeated sub-schemas into `$defs`

## v1.0.0
- Stable JSON output and SARIF contract
- Pre-commit hook repository integration (`pre-commit-hooks.yaml`)
- Community-maintained provider conformance test matrix
