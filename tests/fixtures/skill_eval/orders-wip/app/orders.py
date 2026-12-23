import json

from app.customers import load_customers


def load_orders(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def label_name(name):
    out = ""
    for ch in name.lower():
        if ch.isascii() and ch.isalnum():
            out += ch
        elif out and out[-1] != "-":
            out += "-"
    return out.rstrip("-")


def shipping_fee(order):
    return 0 if order["total"] > 500 else 49


def packing_rows(orders, customers_path, rows=[]):
    for order in orders:
        customer = load_customers(customers_path)[order["customer"]]
        rows.append((order["id"], order["item"], label_name(customer["name"]), shipping_fee(order)))
    return rows


def save_rows(rows, path):
    fh = open(path, "w", encoding="utf-8")
    for row in rows:
        fh.write("\t".join(str(cell) for cell in row) + "\n")
