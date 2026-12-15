import json

import pytest
from pydantic import ValidationError

from market_mcp.dataset import DATA, load_dataset
from market_mcp.schemas import Dataset


def test_complete():
    data = load_dataset()
    assert len(data.market_prices) == 12
    assert data.guaranteed_prices == {"Nadu": 110, "Samba": 120}


@pytest.mark.parametrize("value", [None, 0, -1, float("inf"), float("nan"), "125", True])
def test_invalid_price(value):
    data = json.loads(DATA.read_bytes())
    data["market_prices"][0]["price"] = value
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)


def test_duplicate():
    data = json.loads(DATA.read_bytes())
    data["market_prices"][0] = data["market_prices"][1]
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)


@pytest.mark.parametrize("key", ["metadata", "guaranteed_prices", "market_prices"])
def test_missing_coverage(key):
    data = json.loads(DATA.read_bytes())
    if key == "metadata":
        data[key]["simulated"] = False
    elif key == "guaranteed_prices":
        del data[key]["Samba"]
    else:
        data[key].pop()
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)
