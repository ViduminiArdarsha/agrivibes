# Market MCP

All prices are fictional LKR/kg for demonstrations. Week 6 is fixed as the current week.
Edit the packaged JSON and restart to change prices. No external credentials are needed.

Run `uv sync` then `uv run market-mcp --transport http --port 8002`.
In a second terminal in this directory run `uv run python scripts/smoke_mcp.py` for a live check.
Run `uv run pytest -q` for the offline suite.

- `get_market_price(variety, week)` accepts Nadu or Samba and Week 1 through Week 6, this week, current week or last week.
- `get_guaranteed_price(variety)` returns the variety's simulated guaranteed price.

The server validates the entire dataset before accepting requests. Unsupported queries return tool errors.
