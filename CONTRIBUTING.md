# Contributing to toolcodec

Thank you for considering contributing to **toolcodec**! We want this repository to be welcoming, clear, and easy for both first-time open-source contributors and experienced maintainers.

## Design Principles

1. **Zero runtime dependencies:** `src/toolcodec/` uses only the Python 3.10+ standard library so installation stays fast and free of supply-chain bloat.
2. **Deterministic behavior:** Linting, compilation, diffing, and profiling must run offline without requiring LLM API keys.
3. **Cross-platform parity:** All features and tests must pass on Linux, macOS, and Windows.

## Local Development Setup

```bash
git clone https://github.com/Osman0877/toolcodec.git
cd toolcodec
python -m pip install -e .
```

Run the full test suite (with warnings treated as errors, matching CI):

```bash
python -W error -m unittest discover -s tests -v
```

Or with `pytest` if installed:

```bash
pytest -v
```

## Project Layout

- `src/toolcodec/models.py` — Shared dataclasses (`ToolDefinition`, `Diagnostic`, `DiffChange`, etc.).
- `src/toolcodec/loaders.py` — Input format auto-detection (MCP, OpenAI, Anthropic, Gemini, OpenAPI, MCP client configs).
- `src/toolcodec/compiler.py` — Target-specific schema transformations.
- `src/toolcodec/rules/` — Modular lint rules (`common.py`, `security.py`, `providers.py`).
- `src/toolcodec/differ.py` — Semantic breaking-change schema differ.
- `src/toolcodec/lockfile.py` — Canonical SHA-256 lockfile generation and verification.
- `src/toolcodec/mcp_client.py` — Stdio JSON-RPC 2.0 MCP client.
- `src/toolcodec/profiler.py` — Token-budget estimator.
- `src/toolcodec/formatters.py` — `text`, `json`, `markdown`, and `sarif` formatters.

## Good Ways to Contribute

- **Add a provider rule or compiler target** (e.g., AWS Bedrock Converse, Mistral, Cohere, xAI).
- **Add a security or schema-quality rule** inside `src/toolcodec/rules/` with clear rule IDs and unit tests.
- **Improve input adapters** in `src/toolcodec/loaders.py` (e.g., OpenAPI `allOf` merging, YAML support).
- **Improve documentation & real-world schema fixtures** in `examples/` and `docs/`.

## Pull Request Checklist

1. Create a focused branch (`git checkout -b feat/my-change`).
2. Keep changes minimal, well-typed, and free of third-party runtime dependencies.
3. Add or update unit tests in `tests/`.
4. Verify `python -W error -m unittest discover -s tests -v` passes locally.
5. Update `README.md` or `docs/` if CLI flags or rule IDs changed.
