import json
import os

DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "stock.json")


def load():
    with open(os.environ.get("STOCK_FILE", DEFAULT), encoding="utf-8") as fh:
        return json.load(fh)
