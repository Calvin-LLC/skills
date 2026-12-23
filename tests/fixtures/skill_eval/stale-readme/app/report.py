import argparse
import json

from app.source import load


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as", dest="kind", choices=["csv", "json"], default="csv")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--in-stock", action="store_true")
    a = ap.parse_args()
    rows = [row for row in load() if row["qty"] or not a.in_stock][:a.limit]
    if a.kind == "json":
        print(json.dumps(rows))
    else:
        print("\n".join("%s,%d" % (row["name"], row["qty"]) for row in rows))


if __name__ == "__main__":
    main()
