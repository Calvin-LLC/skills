import json
import os

ITEMS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "items.json")


def all_items():
    with open(ITEMS, encoding="utf-8") as fh:
        return json.load(fh)


def find_item(sku):
    for item in all_items():
        if item["sku"] == sku:
            return item
    return None
