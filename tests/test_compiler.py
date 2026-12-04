import unittest

from toolcodec.compiler import compile_tools
from toolcodec.models import ToolDefinition


class CompilerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = ToolDefinition(
            name="search_issues",
            description="Search repository issues.",
            input_schema={
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "$defs": {
                    "State": {"type": "string", "enum": ["open", "closed"]},
                },
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "state": {"$ref": "#/$defs/State"},
                    "limit": {"type": ["integer", "null"], "default": 10},
                },
                "required": ["query"],
            },
        )

    def test_compile_openai_strict(self) -> None:
        result = compile_tools([self.sample], "openai-strict")
        self.assertFalse(result.has_errors)
        fn = result.tools[0]["function"]
        self.assertTrue(fn["strict"])
        params = fn["parameters"]
        self.assertFalse(params["additionalProperties"])
        self.assertEqual(set(params["required"]), {"query", "state", "limit"})
        # Optional 'state' becomes nullable after resolving $ref
        self.assertEqual(params["properties"]["state"]["type"], ["string", "null"])
        self.assertNotIn("$defs", params)

    def test_compile_gemini_inlines_refs_and_converts_null_union(self) -> None:
        result = compile_tools([self.sample], "gemini")
        self.assertFalse(result.has_errors)
        params = result.tools[0]["parameters"]
        self.assertNotIn("$schema", params)
        self.assertNotIn("$defs", params)
        self.assertNotIn("additionalProperties", params)
        self.assertEqual(params["properties"]["state"]["enum"], ["open", "closed"])
        self.assertEqual(params["properties"]["limit"]["type"], "integer")
        self.assertTrue(params["properties"]["limit"]["nullable"])
        self.assertNotIn("default", params["properties"]["limit"])

    def test_compile_anthropic_and_mcp(self) -> None:
        anth = compile_tools([self.sample], "anthropic").tools[0]
        self.assertIn("input_schema", anth)
        mcp = compile_tools([self.sample], "mcp").tools[0]
        self.assertIn("inputSchema", mcp)

    def test_sanitizes_invalid_tool_name(self) -> None:
        bad = ToolDefinition(
            name="my.tool/v1",
            description="Test tool.",
            input_schema={"type": "object", "properties": {}},
        )
        result = compile_tools([bad], "openai")
        self.assertEqual(result.tools[0]["function"]["name"], "my_tool_v1")
        self.assertTrue(any(d.rule_id == "TC405" for d in result.diagnostics))


if __name__ == "__main__":
    unittest.main()
