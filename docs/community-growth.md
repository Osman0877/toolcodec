# Organic Community Growth Strategy for `toolcodec`

> **Core Rule:** Zero fake engagement, zero star/PR exchanges, zero spam. Every user and contributor must come from solving a real engineering problem clearly and publicly.

---

## 1. Launch Announcement (GitHub Discussions / Dev.to / Blog)

**Title:** Introducing `toolcodec`: Compile, Lint, Diff, and Lock AI Tool & MCP Schemas Across OpenAI, Anthropic, and Gemini

**Body:**
If you have ever tried sharing one set of tool definitions across **MCP**, **OpenAI Strict Mode**, **Anthropic Claude**, and **Google Gemini**, you know the pain:
- OpenAI Strict requires `additionalProperties: false` and every property listed in `required` (even optional ones as `["T", "null"]`).
- Gemini rejects `$schema`, `$defs`/`$ref`, `additionalProperties`, and `["T", "null"]` unions (preferring `nullable: true`).
- Third-party MCP servers can change descriptions silently ("rug pulls") or consume thousands of context tokens before a single user prompt.

Today I'm open-sourcing **`toolcodec`** (MIT, pure Python 3.10+, **zero runtime dependencies**):
- `toolcodec compile` — Transpile MCP, OpenAPI 3.x, OpenAI, Anthropic, or Gemini schemas across targets automatically.
- `toolcodec lint` — Catch provider incompatibilities, prompt-injection patterns, invisible Unicode smuggling, and token bloat (`text`, `json`, `markdown`, `sarif`).
- `toolcodec diff --fail-on-breaking` — Gate PRs on breaking tool contract changes.
- `toolcodec inspect` & `toolcodec lock` — Introspect live stdio MCP servers and pin SHA-256 digests against rug pulls.
- `toolcodec audit-config` — Check `.mcp.json` / `claude_desktop_config.json` for plaintext tokens and unpinned `npx`/`uvx` commands.

Repo: https://github.com/Osman0877/toolcodec  
Try it locally or drop it into GitHub Actions in 4 lines. Feedback, real-world broken schema edge cases, and PRs for new provider targets (Bedrock, Mistral, Cohere) are very welcome!

---

## 2. Target Communities & Posting Rules

| Community | Relevance | Rules to Respect Before Posting |
| --- | --- | --- |
| **r/mcp** | High — MCP server authors & client users | Follow self-promotion guidelines; lead with technical details and live `inspect`/`lock` demo, not hype. |
| **r/LocalLLaMA** / **r/LLMDevs** | High — multi-provider tool calling builders | Share reproducible OpenAI Strict vs Gemini schema examples; engage honestly in comments. |
| **r/Python** | Medium-High — zero-dependency CLI & stdlib design | Only post on Show & Tell / project-friendly days per subreddit rules; include source & tests. |
| **Hacker News (`Show HN`)** | High — developer tools & compilers | Concise technical title (`Show HN: Toolcodec – Zero-dependency compiler and linter for MCP/LLM tool schemas`); no marketing buzzwords. |
| **MCP Discord / Anthropic Dev Community** | High — active MCP maintainers | Share in `#showcase` or tool-building channels only once; ask for real edge cases. |
| **Dev.to / Hashnode** | High — searchable tutorials | Write deep-dive post: *"Why Your MCP Tool Schema Breaks on OpenAI Strict and Gemini (and How to Compile It)"*. |

---

## 3. Sample Reddit Post (`r/mcp` / `r/LLMDevs`)

**Title:** I built a zero-dependency Python CLI (`toolcodec`) to compile, lint, diff, and lock MCP/AI tool schemas across OpenAI Strict, Anthropic, and Gemini

**Post:**
I kept hitting the same compatibility wall when wiring MCP tools into different LLM providers:
- OpenAI Strict fails if `additionalProperties: false` is missing or optional properties aren't in `required` as nullable.
- Gemini rejects `$defs`/`$ref`, `$schema`, and `["string", "null"]` unions.
- In CI, there wasn't an easy zero-dependency way to fail builds on breaking parameter changes or mutated MCP tool descriptions.

So I built **`toolcodec`** (MIT licensed, Python 3.10+, zero third-party runtime dependencies):
- `toolcodec compile tools.json --target openai-strict` (or `gemini`, `anthropic`, `mcp`)
- `toolcodec lint tools.json --provider all --format sarif` (includes prompt-injection & invisible Unicode checks)
- `toolcodec diff v1.json v2.json --fail-on-breaking`
- `toolcodec inspect --cmd "python server.py"` / `toolcodec lock create` & `verify`
- `toolcodec audit-config .mcp.json`

GitHub: https://github.com/Osman0877/toolcodec  
If you maintain an MCP server and hit weird schema edge cases with Gemini or OpenAI Strict, I'd love test fixtures or PRs!

---

## 4. Short Demonstration Video Script (60–75 seconds)

- **0:00–0:10 (Hook):** Show a real MCP `tools/list` schema failing on OpenAI Strict and Gemini due to `$ref` and missing `additionalProperties: false`.
- **0:10–0:25 (Lint & Compile):** Run `toolcodec lint examples/sample_mcp_tools.json --provider all`, then `toolcodec compile examples/sample_mcp_tools.json --target openai-strict` and `--target gemini`. Highlight zero dependencies.
- **0:25–0:45 (MCP Inspect & Rug-Pull Lock):** Run `toolcodec inspect --cmd "python examples/sample_mcp_server.py"`, create `toolcodec.lock.json`, mutate a tool description, and show `toolcodec lock verify` catching it immediately.
- **0:45–1:00 (Diff & CTA):** Run `toolcodec diff examples/sample_tools_v1.json examples/sample_tools_v2.json --fail-on-breaking`. Point viewers to the GitHub repo and `good first issue` tickets.

---

## 5. GitHub Discussions & Contributor Onboarding Strategy

1. Enable **GitHub Discussions** with 4 categories:
   - *Announcements* (releases, milestones)
   - *Q&A* (schema edge cases, CI setup)
   - *Provider Quirks* (crowdsourced OpenAI/Gemini/Anthropic/Bedrock schema edge cases)
   - *Ideas* (RFCs for v0.2+)
2. **Contributor Onboarding:**
   - Every `good first issue` links directly to the target file, exact acceptance criteria, and test command (`python -W error -m unittest discover -s tests -v`).
   - Respond to external issues/PRs within 24–48 hours with constructive, welcoming feedback.
   - Credit every external contributor in `CHANGELOG.md` and release notes.

---

## 6. 30-Day Development & Outreach Schedule

- **Days 1–3 (Launch Readiness):** Publish `toolcodec` v0.1.0, verify green CI across Linux/macOS/Windows, publish PyPI package `toolcodec` via Trusted Publishing, create GitHub Release `v0.1.0`.
- **Days 4–7 (Technical Content & Launch):** Publish deep-dive technical article on Dev.to; post `Show HN`; share in `r/mcp` and `r/LLMDevs` respecting all posting rules.
- **Days 8–14 (Dogfooding & Real Ecosystem PRs):** Test `toolcodec` against 10+ popular open-source MCP servers (read-only local inspection), file genuine bug reports or schema-compatibility fixes upstream if helpful, and add real-world edge-case fixes to `toolcodec` v0.1.1.
- **Days 15–21 (v0.2.0 Provider Expansion):** Collaborate with early contributors on `good first issue` tickets (AWS Bedrock Converse target, Mistral target, `.toolcodec.toml` config support).
- **Days 22–30 (Review & Metrics Check):** Run `python scripts/update_oss_metrics.py`, triage community feedback, publish `v0.2.0` release, and reassess eligibility progress honestly.
