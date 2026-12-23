import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from app.numbers import next_number
from app.supplier import lookup
from app.totals import add_total


def import_row(folder, row):
    supplier = lookup(row["sku"])
    number = next_number(folder)
    with open(os.path.join(folder, "%05d.json" % number), "w", encoding="utf-8") as fh:
        json.dump({"sku": row["sku"], "qty": row["qty"], "supplier": supplier}, fh)
    add_total(folder, row["sku"], row["qty"])


def import_rows(rows, folder):
    os.makedirs(folder, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        for row in rows:
            pool.submit(import_row, folder, row)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        import_rows(json.load(fh), sys.argv[2])
