import sys
import unittest
from pathlib import Path

from toolcodec.mcp_client import inspect_stdio_mcp_server

SAMPLE_SERVER = Path(__file__).resolve().parent.parent / "examples" / "sample_mcp_server.py"


class MCPClientTests(unittest.TestCase):
    def test_inspects_real_stdio_mcp_server_with_pagination(self) -> None:
        tools = inspect_stdio_mcp_server([sys.executable, str(SAMPLE_SERVER)], timeout=10.0)
        names = [t.name for t in tools]
        self.assertEqual(names, ["ping", "add_numbers"])
        self.assertEqual(tools[0].annotations, {"readOnlyHint": True, "destructiveHint": False})


if __name__ == "__main__":
    unittest.main()
