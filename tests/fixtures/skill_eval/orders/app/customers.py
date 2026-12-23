import json


def load_customers(path):
    with open(path, encoding="utf-8") as fh:
        return {row["id"]: row for row in json.load(fh)}
