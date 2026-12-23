from app.cart import SALE

CODES = {"WELCOME10": 0.90, "VIP25": 0.75}


def quote_total(sku, price, qty, coupon):
    gross = price * qty
    after_sale = gross - gross * SALE.get(sku, 0)
    return round(after_sale * CODES.get(coupon, 1), 2)
