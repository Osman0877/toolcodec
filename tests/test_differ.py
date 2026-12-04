import unittest

from toolcodec.differ import diff_tools
from toolcodec.models import ChangeImpact, ToolDefinition


class DifferTests(unittest.TestCase):
    def test_detects_breaking_and_non_breaking_changes(self) -> None:
        v1 = [
            ToolDefinition(
                name="get_weather",
                description="Fetch weather.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                        "units": {"type": "string", "enum": ["metric", "imperial"]},
                    },
                    "required": ["city"],
                },
            ),
            ToolDefinition(
                name="legacy_tool",
                description="To be removed.",
                input_schema={"type": "object", "properties": {}},
            ),
        ]
        v2 = [
            ToolDefinition(
                name="get_weather",
                description="Fetch weather and humidity.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                        "units": {"type": "string", "enum": ["metric"]},
                        "country": {"type": "string"},
                    },
                    "required": ["city", "country"],
                },
            ),
            ToolDefinition(
                name="get_forecast",
                description="New forecast tool.",
                input_schema={"type": "object", "properties": {}},
            ),
        ]

        changes = diff_tools(v1, v2)
        categories = {(c.tool_name, c.category, c.impact) for c in changes}
        self.assertIn(("legacy_tool", "tool_removed", ChangeImpact.BREAKING), categories)
        self.assertIn(("get_forecast", "tool_added", ChangeImpact.NON_BREAKING), categories)
        self.assertIn(("get_weather", "enum_removed", ChangeImpact.BREAKING), categories)
        self.assertIn(
            ("get_weather", "required_property_added", ChangeImpact.BREAKING), categories
        )
        self.assertIn(("get_weather", "description_changed", ChangeImpact.PATCH), categories)


if __name__ == "__main__":
    unittest.main()
