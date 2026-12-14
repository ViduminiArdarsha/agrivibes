# AgriVibe

This branch implements **Case 5 – Ask First**.
See the [design](docs/extension.md) and [evaluation report](docs/evaluation.md).

Try “Should I spray?” in a new farmer session. Reply “Minneriya”, then “Leaf blast” in the same chat.
The first two answers each ask one question. Specialist calls start after the problem is known.

Chats and saved fields are held in memory. A backend restart clears them.
The stack runs the frontend, backend and FieldSat. No database setup is required.

## Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Docker with Compose v2
- OpenAI and Pinecone API keys
- Copernicus Data Space OAuth client credentials

## Run locally

```bash
cd fieldsat
uv sync
cp .env.example .env
uv run fieldsat --transport http --port 8001
```

```bash
cd backend
uv sync
cp .env.example .env
uv run fastapi dev
```

```bash
cd frontend
uv sync
cp .env.example .env
AGRIVIBE_BACKEND_MODE=lesson2 uv run python app.py
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

The app runs at http://localhost:7860.

## Tests

```bash
cd backend && uv run pytest
cd frontend && uv run pytest
cd fieldsat && uv run pytest
```
