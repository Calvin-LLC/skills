import sys

from app.cart import cart_total
from app.emails import saved_amount
from app.invoice import invoice_total
from app.quote import quote_total


def main(sku, price, qty, coupon=""):
    line = (sku, float(price), int(qty), coupon)
    print("cart %.2f" % cart_total(*line))
    print("invoice %.2f" % invoice_total(*line))
    print("quote %.2f" % quote_total(*line))
    print("saved %.2f" % saved_amount(*line))


if __name__ == "__main__":
    main(*sys.argv[1:])
