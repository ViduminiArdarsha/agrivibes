import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from market_mcp.server import create_server


async def test_tools():
    async with Client(create_server()) as client:
        assert sorted(t.name for t in await client.list_tools()) == ["get_guaranteed_price", "get_market_price"]
        result = await client.call_tool("get_guaranteed_price", {"variety": "sAMba"})
        assert result.structured_content["guaranteed_price"] == 120
        assert result.structured_content["simulated"] is True


@pytest.mark.parametrize("week,price", [("last week", 123), ("this week", 125), ("current week", 125), ("Week 1", 115)])
async def test_price(week, price):
    async with Client(create_server()) as client:
        result = await client.call_tool("get_market_price", {"variety": "nadu", "week": week})
        assert result.structured_content["price"] == price
        assert result.structured_content["currency"] == "LKR"


@pytest.mark.parametrize("variety,week", [("Keeri Samba", "Week 2"), ("Samba", "Week 10"), ("Nadu", "next week")])
async def test_unavailable(variety, week):
    async with Client(create_server()) as client:
        with pytest.raises(ToolError):
            await client.call_tool("get_market_price", {"variety": variety, "week": week})
