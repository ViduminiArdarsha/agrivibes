from fastmcp import FastMCP

from market_mcp.dataset import load_dataset
from market_mcp.tools import register_tools


def create_server() -> FastMCP:
    """Build a standalone service with exactly two market tools."""
    server = FastMCP(
        "AgriVibe Market",
        instructions="All prices are simulated LKR/kg. Week 6 is current and Week 5 is last week. "
        "Quote only returned data. No forecasts are available.",
    )
    register_tools(server, load_dataset())
    return server
