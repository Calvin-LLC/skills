import json
import os


def add_total(folder, sku, qty):
    path = os.path.join(folder, "totals.json")
    totals = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            totals = json.load(fh)
    totals[sku] = totals.get(sku, 0) + qty
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(totals, fh)
