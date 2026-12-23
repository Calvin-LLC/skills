import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

with open(os.path.join(ROOT, "old", "rates.json"), encoding="utf-8") as fh:
    print("countries with a rate: %d" % len(json.load(fh)))
