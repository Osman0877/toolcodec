# Tool schema cookbook

Run these recipes from the repository root with Python 3.10+ and `toolcodec` installed. The local examples run offline without provider credentials.

## Export and lint a Python MCP server’s tools

```sh
toolcodec inspect --cmd "python examples/sample_mcp_server.py" --output exported-tools.json
toolcodec lint exported-tools.json --provider mcp --fail-on error
```

`inspect` starts the sample server over stdio and follows both pages of `tools/list`. The `tools` array in `exported-tools.json` should contain `ping` and `add_numbers`. Lint checks that saved snapshot using the common, security, and MCP rules. The sample should exit with status `0`.

## Compile one toolset for OpenAI Strict and Gemini

```sh
toolcodec compile examples/sample_mcp_tools.json --target openai-strict --output openai-tools.json
toolcodec compile examples/sample_mcp_tools.json --target gemini --wrapped --output gemini-tools.json
```

Use the contents of the corresponding file as the request’s `tools` array. In `openai-tools.json`, the strict `search_issues` function lists `repo`, `query`, `state`, and `limit` in `required`. In `gemini-tools.json`, `--wrapped` groups both tools under `functionDeclarations`, and `state` carries its enum values inline.

## Gate a pull request on breaking changes

```sh
toolcodec diff examples/sample_tools_v1.json examples/sample_tools_v2.json --fail-on-breaking
```

The baseline comes first. This example exits `1` because `get_weather` now requires `country_code` and drops `imperial` from `units`. Comparing v1 to itself exits `0`.

In a GitHub Actions job triggered by `pull_request`, use the default PR merge checkout with two commits of history so its first parent (the base revision) is available. The runner needs `toolcodec` and PowerShell 7.4+ to preserve the schema’s bytes when redirecting `git show` output.

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 2
- name: Check tool compatibility
  shell: pwsh
  run: |
    $baseline = Join-Path $env:RUNNER_TEMP 'base-tools.json'
    git show 'HEAD^1:examples/sample_mcp_tools.json' > $baseline
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    toolcodec diff $baseline examples/sample_mcp_tools.json --fail-on-breaking
```

Require the job’s status check in the target branch’s protection rules to block merges when the comparison fails.
