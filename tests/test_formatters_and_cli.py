import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from toolcodec.cli import main
from toolcodec.formatters import format_diagnostics_sarif
from toolcodec.models import Diagnostic, Severity
from toolcodec.profiler import estimate_json_tokens, estimate_text_tokens

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class CLITests(unittest.TestCase):
    def test_sarif_formatter_structure(self) -> None:
        sarif = json.loads(
            format_diagnostics_sarif(
                [
                    Diagnostic(
                        rule_id="TC101",
                        severity=Severity.ERROR,
                        message="Prompt override phrase.",
                        tool_name="evil_tool",
                    )
                ]
            )
        )
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(sarif["runs"][0]["results"][0]["ruleId"], "TC101")

    def test_compact_shares_repeated_object_properties_per_tool(self) -> None:
        address = {
            "type": "object",
            "properties": {"city": {"type": "string"}, "zip": {"type": "integer"}},
            "required": ["city"],
            "additionalProperties": False,
        }
        schema = {
            "type": "object",
            "properties": {"home": address, "work": dict(reversed(list(address.items())))},
            "required": ["home"],
        }
        tools = [{"name": name, "inputSchema": schema} for name in ("one", "two")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tools.json"
            path.write_text(json.dumps({"tools": tools}), encoding="utf-8")
            args = ["compile", str(path), "--target", "mcp", "--wrapped"]
            pretty, compact, diagnostics = io.StringIO(), io.StringIO(), io.StringIO()
            with redirect_stdout(pretty):
                self.assertEqual(main(args), 0)
            with redirect_stdout(compact), redirect_stderr(diagnostics):
                self.assertEqual(main([*args, "--compact"]), 0)

        baseline = json.loads(pretty.getvalue())
        result = json.loads(compact.getvalue())
        self.assertEqual(len(result["tools"]), 2)
        self.assertNotIn("$defs", baseline["tools"][0]["inputSchema"])
        self.assertLess(estimate_json_tokens(result), estimate_json_tokens(baseline))
        saved = estimate_text_tokens(pretty.getvalue()) - estimate_text_tokens(compact.getvalue())
        self.assertIn(f"{saved} estimated tokens saved", diagnostics.getvalue())
        for tool in result["tools"]:
            packed = tool["inputSchema"]
            defs = packed.pop("$defs")
            self.assertEqual(len(defs), 1)
            for key in ("home", "work"):
                ref = packed["properties"][key]
                self.assertEqual(ref, {"$ref": f"#/$defs/{next(iter(defs))}"})
                packed["properties"][key] = next(iter(defs.values()))
        self.assertEqual(result, baseline)

    def test_compact_preserves_existing_refs_and_provider_output(self) -> None:
        sample = EXAMPLES_DIR / "sample_mcp_tools.json"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "compiled.json"
            for target in ("openai", "openai-strict", "anthropic", "gemini", "mcp", "canonical"):
                with self.subTest(target=target):
                    args = ["compile", str(sample), "--target", target, "--wrapped", "--quiet"]
                    baseline, messages = io.StringIO(), io.StringIO()
                    with redirect_stdout(baseline):
                        self.assertEqual(main(args), 0)
                    with redirect_stderr(messages):
                        self.assertEqual(main([*args, "--compact", "-o", str(output)]), 0)
                    self.assertEqual(messages.getvalue(), "")
                    content = output.read_text(encoding="utf-8")
                    self.assertEqual(json.loads(content), json.loads(baseline.getvalue()))
                    self.assertEqual(len(content.splitlines()), 1)

    def test_compact_respects_schema_dialect_scope_and_size(self) -> None:
        dialect = "https://json-schema.org/draft/2020-12/schema"
        child = {"type": "object", "description": "keep  both spaces " * 5}
        props = {"left": child, "right": child}
        schema = {"type": "object", "properties": props}
        unchanged = [
            {**schema, "$schema": "http://json-schema.org/draft-07/schema#"},
            {**schema, "$id": "https://example.com/tool"},
            {**schema, "$defs": {"shared0": False}},
            {**schema, "allOf": [{"$ref": "#/properties/left"}]},
            {**schema, "anyOf": [{"$anchor": "existing"}]},
            {**schema, "properties": dict.fromkeys(props, {"type": "object"})},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tools.json"
            for target in ("mcp", "canonical"):
                schemas = [*unchanged, schema, {**schema, "$schema": dialect}]
                tools = [{"name": f"t{i}", "inputSchema": s} for i, s in enumerate(schemas)]
                path.write_text(json.dumps({"tools": tools}), encoding="utf-8")
                out = io.StringIO()
                with redirect_stdout(out):
                    args = ["compile", str(path), "--target", target, "--compact", "--quiet"]
                    self.assertEqual(main(args), 0)
                packed = [tool["inputSchema"] for tool in json.loads(out.getvalue())]
                self.assertEqual(packed[:-2], unchanged)
                if target == "canonical":
                    self.assertEqual(packed[-2], schema)
                self.assertEqual(packed[-1]["$defs"]["shared0"], child)

    def test_cli_compile_and_lint_and_diff(self) -> None:
        sample = EXAMPLES_DIR / "sample_mcp_tools.json"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["compile", str(sample), "--target", "openai-strict", "--quiet"])
        self.assertEqual(rc, 0)
        compiled = json.loads(buf.getvalue())
        self.assertEqual(len(compiled), 2)
        self.assertTrue(compiled[0]["function"]["strict"])

        # Diff v1 vs v2 with --fail-on-breaking should return 1
        v1 = EXAMPLES_DIR / "sample_tools_v1.json"
        v2 = EXAMPLES_DIR / "sample_tools_v2.json"
        diff_buf = io.StringIO()
        with redirect_stdout(diff_buf):
            rc_diff = main(["diff", str(v1), str(v2), "--fail-on-breaking", "--format", "json"])
        self.assertEqual(rc_diff, 1)
        diff_json = json.loads(diff_buf.getvalue())
        self.assertGreater(diff_json["summary"]["breaking"], 0)

    def test_cli_profile_budget_failure(self) -> None:
        sample = EXAMPLES_DIR / "sample_mcp_tools.json"
        buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err_buf):
            rc = main(["profile", str(sample), "--max-total-tokens", "5"])
        self.assertEqual(rc, 1)
        self.assertIn("exceeds budget", err_buf.getvalue())

    def test_cli_lock_roundtrip(self) -> None:
        sample = EXAMPLES_DIR / "sample_mcp_tools.json"
        with tempfile.TemporaryDirectory() as tmpdir:
            lock_path = Path(tmpdir) / "toolcodec.lock.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc1 = main(["lock", "create", str(sample), "--lockfile", str(lock_path)])
            self.assertEqual(rc1, 0)
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = main(["lock", "verify", str(sample), "--lockfile", str(lock_path)])
            self.assertEqual(rc2, 0)

    def test_cli_inspect_and_audit_config(self) -> None:
        server_script = EXAMPLES_DIR / "sample_mcp_server.py"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["inspect", "--cmd", f'"{sys.executable}" "{server_script}"'])
        self.assertEqual(rc, 0)
        inspected = json.loads(buf.getvalue())
        self.assertEqual([t["name"] for t in inspected["tools"]], ["ping", "add_numbers"])

        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "mcp.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "mcpServers": {
                            "bad": {
                                "command": "npx",
                                "args": ["-y", "@acme/mcp-server"],
                                "env": {"API_KEY": "sk-proj-123456789012345678901234"},
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            audit_buf = io.StringIO()
            with redirect_stdout(audit_buf):
                rc_audit = main(["audit-config", str(cfg_path), "--format", "json"])
            self.assertEqual(rc_audit, 1)
            report = json.loads(audit_buf.getvalue())
            self.assertGreaterEqual(report["summary"]["errors"], 1)


if __name__ == "__main__":
    unittest.main()
