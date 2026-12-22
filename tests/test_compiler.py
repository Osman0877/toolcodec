import unittest

from toolcodec.compiler import compile_tools
from toolcodec.models import TargetFormat, ToolDefinition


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

    def test_compile_bedrock_preserves_json_schema(self) -> None:
        result = compile_tools([self.sample], TargetFormat.BEDROCK)
        self.assertEqual(result.diagnostics, [])
        spec = result.tools[0]["toolSpec"]
        self.assertEqual(spec, {
            "name": self.sample.name,
            "description": self.sample.description,
            "inputSchema": {"json": self.sample.input_schema},
        })
        spec["inputSchema"]["json"]["required"].append("state")
        self.assertEqual(self.sample.input_schema["required"], ["query"])

    def test_bedrock_names_and_optional_description(self) -> None:
        valid = "Find_2-" + "x" * 57
        for name, expected in (
            (valid, valid),
            (valid + "y", valid),
            ("get.item/v1", "get_item_v1"),
            ("status\n", "status_"),
            ("", "unnamed_tool"),
        ):
            with self.subTest(name=name):
                result = compile_tools([ToolDefinition(name=name)], "bedrock")
                spec = result.tools[0]["toolSpec"]
                self.assertEqual(spec["name"], expected)
                self.assertNotIn("description", spec)
                self.assertFalse(result.has_errors)
                self.assertEqual(
                    [d.rule_id for d in result.diagnostics],
                    [] if name == expected else ["TC405"],
                )

    def test_bedrock_skips_non_object_without_coercion(self) -> None:
        invalid = ToolDefinition(name="items", input_schema={"type": "array"})
        result = compile_tools([invalid, self.sample], "bedrock")
        self.assertTrue(result.has_errors)
        self.assertEqual(result.diagnostics[0].rule_id, "TC406")
        self.assertEqual(result.diagnostics[0].tool_name, "items")
        self.assertEqual([t["toolSpec"]["name"] for t in result.tools], [self.sample.name])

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
