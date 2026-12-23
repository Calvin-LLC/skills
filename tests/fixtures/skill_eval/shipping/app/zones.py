import csv
import glob
import os
import sys

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def zone(country):
    for path in sorted(glob.glob(os.path.join(DATA, "*_zones.csv"))):
        with open(path, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row["country"] == country:
                    return row["zone"]
    return "unknown"


if __name__ == "__main__":
    print(zone(sys.argv[1]))
