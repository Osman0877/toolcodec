# Provider Compatibility & Security Rules

## Structural & Quality Rules (`TC001`–`TC008`, `TC301`)

| Rule ID | Severity | Description |
| --- | --- | --- |
| `TC001` | ERROR | Missing or invalid tool name (must match `^[a-zA-Z0-9_-]{1,64}$`). |
| `TC002` | ERROR | Duplicate tool name within the same toolset. |
| `TC003` | WARNING / INFO | Missing or overly brief tool description. |
| `TC004` | ERROR | Root `inputSchema` is not `"type": "object"`. |
| `TC005` | WARNING | Property lacks explicit `type`, `enum`, `$ref`, or combinator. |
| `TC006` | WARNING | Schema depth (`> 5`) or property count (`> 30`) exceeds threshold. |
| `TC007` | ERROR | Field listed in `required` is missing from `properties`. |
| `TC008` | INFO | Property lacks a `description`. |
| `TC301` | WARNING | Estimated token count for tool exceeds `--max-tool-tokens` budget. |

## Security Rules (`TC101`–`TC106`)

| Rule ID | Severity | Description |
| --- | --- | --- |
| `TC101` | ERROR | Prompt-injection or override directive detected in tool metadata. |
| `TC102` | ERROR | Invisible zero-width, bidirectional override, or Unicode Tag characters detected. |
| `TC104` | ERROR | Hardcoded API key / secret token pattern detected in schema or MCP config `env`. |
| `TC105` | WARNING | Unpinned `npx` or `uvx` package in MCP client configuration. |
| `TC106` | ERROR | Non-localhost remote MCP server configured over unencrypted `http://`. |

## Provider Rules (`TC201`–`TC207`)

| Rule ID | Provider | Description |
| --- | --- | --- |
| `TC201` | `openai-strict` | Unsupported keyword (`patternProperties`, `not`, `dependentRequired`, etc.). |
| `TC202` | `openai-strict` | Object missing `additionalProperties: false`. |
| `TC203` | `openai-strict` | Object properties missing from `required` list. |
| `TC204` | `gemini` | Keyword unsupported by Gemini parameter schemas (`$schema`, `$defs`, `$ref`, `additionalProperties`, `default`, `const`). |
| `TC205` | `gemini` | Type array union (`["string", "null"]`) used instead of `nullable: true` or `anyOf`. |
| `TC206` | `anthropic` | Non-standard `nullable: true` keyword used instead of JSON Schema type union. |
| `TC207` | `mcp` | MCP tool missing `annotations` hints (`readOnlyHint`, `destructiveHint`). |

## Lockfile & Compiler Diagnostics (`TC401`–`TC503`)

| Rule ID | Severity | Description |
| --- | --- | --- |
| `TC401`–`TC405` | INFO–ERROR | Compiler transformation notices (recursive `$ref`, stripped keys, sanitized names). |
| `TC500`–`TC503` | ERROR | Lockfile validation failures (missing tool, unapproved new tool, or schema/description rug pull). |
