# AgriVibe

This branch implements **Case 1 – The Fifth Specialist** and **Case 5 – Ask First**.
See the [Windows startup guide and 13 manual checks](docs/market.md).
Ask “What was the price of Nadu rice last week?” for a simulated Week 5 quote of LKR 123/kg.
See the [design](docs/extension.md) and [evaluation report](docs/evaluation.md).

Try “Should I spray?” in a new farmer session. Reply “Minneriya”, then “Leaf blast” in the same chat.
The first two answers each ask one question. Specialist calls start after the problem is known.

Chats and saved fields are held in memory. A backend restart clears them.
The stack runs the frontend, backend, FieldSat and Market MCP. No database setup is required.

## Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Docker with Compose v2.20+ for containers
- OpenAI and Pinecone API keys
- Copernicus Data Space OAuth client credentials for live FieldSat only

## Run locally

Start each block in its own terminal at the repo root. Keep existing .env files and configure credentials on first setup.

```bash
cd fieldsat
uv sync
cp .env.example .env
uv run fieldsat --transport http --port 8001
```

```bash
cd market-mcp
uv sync
uv run market-mcp --transport http --port 8002
```

```bash
cd backend
uv sync
test -f .env || cp .env.example .env
uv run fastapi dev
```

```bash
cd frontend
uv sync
test -f .env || cp .env.example .env
AGRIVIBE_BACKEND_MODE=lesson2 uv run python app.py
```

## Run with Docker Compose

```bash
test -f .env || cp .env.example .env
docker compose up -d --build
```

The app runs at http://localhost:7860.

## Tests

```bash
cd backend && uv run pytest
cd frontend && uv run pytest
cd fieldsat && uv run pytest
cd market-mcp && uv run pytest
```
## Project Resources

- [Demo Video](https://drive.google.com/file/d/1d1L0dDp40ArveGBuABofO7JRtOUzSwH-/view?usp=drive_link)