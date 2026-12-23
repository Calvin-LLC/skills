import json
import os
from functools import lru_cache

ORDERS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "orders.json")


@lru_cache(maxsize=None)
def load_orders():
    with open(ORDERS, encoding="utf-8") as fh:
        return json.load(fh)
