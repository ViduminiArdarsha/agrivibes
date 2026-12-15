# Case 1 · Market Agent runbook

[Architecture](extension.md) · [Evaluation](evaluation.md) · [Dataset](../market-mcp/src/market_mcp/data/market_prices.json)

All amounts are fictional demonstration prices in LKR/kg. Week 6 always means this week and Week 5 means last week.
The file contains 12 observations and two separate simulated guarantees. There is no price feed or market API key.

## Local startup on Windows

Use Python 3.12 and uv. Open four PowerShell terminals at the repository root. Start the two servers before the backend.

**1. FieldSat** at `http://127.0.0.1:8001/mcp`

```powershell
Set-Location .\fieldsat
uv sync
uv run fieldsat --demo --transport http --port 8001
```

**2. Market MCP** at `http://127.0.0.1:8002/mcp`

```powershell
Set-Location .\market-mcp
uv sync
uv run market-mcp --transport http --port 8002
```

For a direct test without model calls, run `uv run python scripts/smoke_mcp.py` from another terminal in `market-mcp`.
It checks the two tool names, Nadu last week (123) and the Samba guarantee (120).

**3. FastAPI** at [localhost:8000/docs](http://127.0.0.1:8000/docs)

```powershell
Set-Location .\backend
uv sync
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Configure the existing OpenAI and Pinecone credentials in the backend .env. The local defaults are
`FIELDSAT_URL=http://127.0.0.1:8001/mcp` and `MARKET_MCP_URL=http://127.0.0.1:8002/mcp`.
Then run `uv run fastapi dev`.

**4. Gradio** at [localhost:7860](http://127.0.0.1:7860)

```powershell
Set-Location .\frontend
uv sync
$env:AGRIVIBE_BACKEND_MODE = "lesson2"
uv run python app.py
```

## Docker Compose

Configure the root .env from .env.example for the existing live FieldSat and backend services.
Use Docker Compose v2.20 or later for optional dependencies.

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f market-mcp
```

Only Gradio publishes a host port (7860 by default). The backend discovers
`http://fieldsat:8001/mcp` and `http://market-mcp:8002/mcp` on the internal network.
FieldSat is required. If Market was unavailable at discovery, restore it and restart the backend
with `docker compose restart backend`. This clears in-memory chats and saved fields.
Use `docker compose down` to stop the stack.

## Manual checks

Expand the agent activity below the question to inspect the evidence. Use a fresh browser profile or a new
API user ID for each case requiring an unknown field. A new thread retains the saved field for the same farmer.
Keep the same thread for replies within a row.

| Farmer input | Expected result |
| --- | --- |
| What was the price of Nadu rice last week? | Market only, simulated Week 5, LKR 123/kg |
| What is the current price of Samba rice? | Market only, Week 6, LKR 142/kg |
| What is the guaranteed price of Nadu? | Simulated guarantee LKR 110/kg |
| Is the current Nadu price above its guaranteed price? | Both tools, 125 vs 110, LKR 15/kg higher |
| How has Samba changed in price since last week? | Week 5 to 6, 140 to 142, increase of LKR 2/kg |
| Should I sell my harvest now or wait two weeks? My field is Minneriya. | Market and Weather together, then Advisory. Both varieties, weather evidence and uncertainty about future prices |
| Should I sell my Nadu harvest now? → Minneriya | Ask for a field once, then use Nadu and weather. No disease question |
| What was the rice price last week? → Samba | Ask only for the variety, then Week 5 LKR 140/kg |
| What is the current price of Keeri Samba? | Unsupported variety, no substitute quote |
| What was the Nadu price in Week 10? | Explain the six-week limit, no invented price |
| Stop Market, ask “What is the current Nadu price?” then “What is top dressing?” | Price unavailable, Knowledge still works |
| When is the first top dressing due on the Minneriya field? | Knowledge only, no Market call |
| Should I spray? → Minneriya → Leaf blast | Two clarifications, then the original agricultural decision workflow |

For the outage test press Ctrl+C in terminal 2 or run `docker compose stop market-mcp`.
Restore it with the same startup command or `docker compose start market-mcp`. To test discovery failure locally,
start FastAPI with only FieldSat running. Restart FastAPI after bringing Market back.
