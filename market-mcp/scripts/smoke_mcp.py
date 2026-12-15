"""Live check against the local Market MCP server."""

import asyncio

from fastmcp import Client


async def main():
    async with Client("http://127.0.0.1:8002/mcp") as client:
        assert sorted(t.name for t in await client.list_tools()) == ["get_guaranteed_price", "get_market_price"]
        market = await client.call_tool("get_market_price", {"variety": "Nadu", "week": "last week"})
        guarantee = await client.call_tool("get_guaranteed_price", {"variety": "Samba"})
        assert market.structured_content["price"] == 123
        assert guarantee.structured_content["guaranteed_price"] == 120
        print(market.structured_content, guarantee.structured_content)


if __name__ == "__main__":
    asyncio.run(main())
