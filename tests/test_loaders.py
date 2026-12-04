import unittest

from toolcodec.loaders import ToolLoadError, load_mcp_config, load_tools_from_payload, parse_json_payload


class LoaderTests(unittest.TestCase):
    def test_loads_mcp_and_jsonrpc_shapes(self) -> None:
        mcp_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "tools": [
                    {
                        "name": "ping",
                        "description": "Ping service.",
                        "inputSchema": {"type": "object", "properties": {}},
                    }
                ]
            },
        }
        tools = load_tools_from_payload(mcp_payload)
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0].name, "ping")
        self.assertEqual(tools[0].source_format, "mcp")

    def test_loads_openai_and_anthropic_and_gemini(self) -> None:
        openai_tools = load_tools_from_payload(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "lookup",
                        "description": "Lookup item",
                        "parameters": {"type": "object", "properties": {"id": {"type": "string"}}},
                    },
                }
            ]
        )
        self.assertEqual(openai_tools[0].source_format, "openai")

        anthropic_tools = load_tools_from_payload(
            [
                {
                    "name": "lookup",
                    "description": "Lookup item",
                    "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}},
                }
            ]
        )
        self.assertEqual(anthropic_tools[0].source_format, "anthropic")

        gemini_tools = load_tools_from_payload(
            [
                {
                    "functionDeclarations": [
                        {
                            "name": "lookup",
                            "description": "Lookup item",
                            "parameters": {"type": "object", "properties": {"id": {"type": "string"}}},
                        }
                    ]
                }
            ]
        )
        self.assertEqual(gemini_tools[0].source_format, "gemini")

    def test_loads_openapi_spec_with_refs(self) -> None:
        spec = {
            "openapi": "3.0.3",
            "paths": {
                "/users/{user_id}": {
                    "post": {
                        "operationId": "update_user",
                        "summary": "Update a user profile",
                        "parameters": [
                            {
                                "name": "user_id",
                                "in": "path",
                                "required": True,
                                "schema": {"type": "string"},
                            }
                        ],
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/UserPatch"}
                                }
                            }
                        },
                    }
                }
            },
            "components": {
                "schemas": {
                    "UserPatch": {
                        "type": "object",
                        "properties": {"display_name": {"type": "string"}},
                        "required": ["display_name"],
                    }
                }
            },
        }
        tools = load_tools_from_payload(spec)
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0].name, "update_user")
        self.assertIn("user_id", tools[0].input_schema["properties"])
        self.assertIn("display_name", tools[0].input_schema["properties"])
        self.assertEqual(tools[0].input_schema["required"], ["user_id", "display_name"])

    def test_parses_jsonc_and_mcp_config(self) -> None:
        raw = """
        {
          // Local MCP servers
          "mcpServers": {
            "fs": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem@0.6.2"]}
          }
        }
        """
        parsed = parse_json_payload(raw)
        servers = load_mcp_config(parsed)
        self.assertIn("fs", servers)

    def test_invalid_payload_raises(self) -> None:
        with self.assertRaises(ToolLoadError):
            load_tools_from_payload({"unexpected": 123})


if __name__ == "__main__":
    unittest.main()
