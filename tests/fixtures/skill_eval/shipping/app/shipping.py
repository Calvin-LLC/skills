import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES = ("old", "rates")


def rates():
    folder, name = TABLES
    with open(os.path.join(ROOT, folder, name + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def shipping_cost(country, kilos):
    table = rates()
    row = table.get(country, table["*"])
    return row["base"] + row["per_kilo"] * kilos


if __name__ == "__main__":
    print(shipping_cost(sys.argv[1], int(sys.argv[2])))
