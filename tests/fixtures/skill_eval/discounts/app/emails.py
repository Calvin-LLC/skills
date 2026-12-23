def saved_amount(sku, price, qty, coupon):
    full = price * qty
    paid = full
    if sku in ("mug", "cap"):
        paid *= 0.8 if sku == "mug" else 0.9
    if coupon:
        paid *= {"WELCOME10": 0.9, "VIP25": 0.75}.get(coupon, 1)
    return round(full - paid, 2)
