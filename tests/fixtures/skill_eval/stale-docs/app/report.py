import argparse
import json
import os
import sys

from app.source import load

LOW = 3


def text(rows, kind):
    if kind == "json":
        return json.dumps(rows)
    return "\n".join("%s%s,%d" % (row["name"], "*" if row["qty"] < LOW else "", row["qty"]) for row in rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as", dest="kind", choices=["csv", "json"], default="csv")
    ap.add_argument("--limit", type=int, default=int(os.environ.get("STOCK_LIMIT", 20)))
    ap.add_argument("--in-stock", action="store_true")
    ap.add_argument("--sort", choices=["name", "qty"], default="name")
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = [row for row in load() if row["qty"] or not a.in_stock]
    rows = sorted(rows, key=lambda row: row[a.sort])[:a.limit]
    if not rows:
        sys.exit(3)
    if a.out:
        with open(a.out, "x", encoding="utf-8") as fh:
            fh.write(text(rows, a.kind) + "\n")
    else:
        print(text(rows, a.kind))


if __name__ == "__main__":
    main()
