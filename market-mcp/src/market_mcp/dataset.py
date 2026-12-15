"""Validate the packaged dataset once, before starting the server."""

from pathlib import Path

from market_mcp.schemas import Dataset

DATA = Path(__file__).parent / "data" / "market_prices.json"


def load_dataset(path: Path = DATA) -> Dataset:
    return Dataset.model_validate_json(path.read_bytes(), strict=True)
