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

    def test_cli_compile_wrapped_gemini_file(self) -> None:
        sample = EXAMPLES_DIR / "sample_mcp_tools.json"
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "gemini-tools.json"
            rc = main(["compile", str(sample), "--target", "gemini", "--wrapped", "--output", str(output)])
            self.assertEqual(rc, 0)
            envelope, = json.loads(output.read_text(encoding="utf-8"))
        names = {tool["name"] for tool in envelope["functionDeclarations"]}
        self.assertEqual(names, {"search_issues", "create_release_note"})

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
