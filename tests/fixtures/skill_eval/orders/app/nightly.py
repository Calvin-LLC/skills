import sys

from app.orders import load_orders, packing_rows


def main(path):
    for order_id, item in packing_rows(load_orders(path)):
        print(order_id, item)


if __name__ == "__main__":
    main(sys.argv[1])
