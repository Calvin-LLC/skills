import csv
import sys


def match_line(line, open_invoices):
    for invoice in open_invoices:
        if line["reference"]:
            if line["reference"] == invoice["reference"]:
                if line["amount"] == invoice["amount"]:
                    return invoice, "exact"
                elif line["amount"] < invoice["amount"]:
                    if invoice["part_payment"]:
                        return invoice, "part"
                    else:
                        return invoice, "short"
                else:
                    return invoice, "over"
        else:
            if line["name"].lower() == invoice["name"].lower():
                if line["amount"] == invoice["amount"]:
                    return invoice, "by name"
                else:
                    if abs(line["amount"] - invoice["amount"]) < 1:
                        return invoice, "rounded"
    return None, "unknown"


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            row["amount"] = float(row["amount"])
            print(row["name"], match_line(row, [])[1])
