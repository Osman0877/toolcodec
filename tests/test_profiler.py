import unittest

from toolcodec.models import ToolDefinition
from toolcodec.profiler import profile_toolset


class ProfilerTests(unittest.TestCase):
    def test_profile_orders_heaviest_tools_and_properties(self) -> None:
        light = ToolDefinition(
            name="ping",
            description="Health check.",
            input_schema={"type": "object", "properties": {}},
        )
        heavy = ToolDefinition(
            name="create_deployment",
            description=(
                "Create a cloud deployment with environment overrides, health checks, "
                "rollback triggers, and traffic routing weights."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "service": {"type": "string", "description": "Target service identifier."},
                    "routing": {
                        "type": "object",
                        "properties": {
                            "canary_percent": {"type": "integer"},
                            "sticky_session": {"type": "boolean"},
                        },
                    },
                },
            },
        )
        prof = profile_toolset([light, heavy])
        self.assertEqual(len(prof.tools), 2)
        self.assertEqual(prof.tools[0].tool_name, "create_deployment")
        self.assertGreater(prof.tools[0].total_tokens, prof.tools[1].total_tokens)
        self.assertEqual(prof.tools[0].property_count, 4)
        self.assertEqual(prof.tools[0].heaviest_properties[0][0], "routing")


if __name__ == "__main__":
    unittest.main()
