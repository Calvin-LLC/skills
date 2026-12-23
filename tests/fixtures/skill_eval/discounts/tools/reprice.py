import sys

ON_SALE = "mug:20 cap:10"


def shelf_price(sku, price):
    for entry in ON_SALE.split():
        name, percent = entry.split(":")
        if name == sku:
            return price - price * int(percent) / 100
    return price


if __name__ == "__main__":
    print("%d" % round(shelf_price(sys.argv[1], float(sys.argv[2]))))
