import json


def load_orders(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def packing_rows(orders):
    return [(order["id"], order["item"]) for order in orders]
