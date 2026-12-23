def invoice_total(sku, price, qty, coupon):
    off = 0
    if sku == "mug":
        off += 20
    elif sku == "cap":
        off += 10
    if coupon == "WELCOME10":
        off += 10
    elif coupon == "VIP25":
        off += 25
    elif coupon == "STAFF50":
        off += 50
    return round(price * qty * (100 - off) / 100, 2)
