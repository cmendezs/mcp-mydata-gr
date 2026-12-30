"""The server exposes the 25 tools."""

from mcp_mydata_gr.server import TOOLS, mcp


def test_twenty_five_tools() -> None:
    names = [t.__name__ for t in TOOLS]
    assert len(names) == len(set(names)) == 25
    assert all(n.startswith("gr__") for n in names)
    assert mcp is not None
