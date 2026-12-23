SALE = {"mug": 0.20, "cap": 0.10}
COUPONS = {"WELCOME10": 0.10, "VIP25": 0.25}


def cart_total(sku, price, qty, coupon):
    unit = price * (1 - SALE.get(sku, 0))
    unit = unit * (1 - COUPONS.get(coupon, 0))
    return round(unit * qty, 2)
