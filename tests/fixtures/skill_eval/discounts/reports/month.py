ORDERS = [("mug", 10.0, 2, "WELCOME10"), ("cap", 20.0, 1, "VIP25"), ("pin", 5.0, 3, "")]
PERCENT_LEFT = {"mug": 80, "cap": 90}


def order_income(sku, price, qty, coupon):
    income = price * qty * PERCENT_LEFT.get(sku, 100) / 100
    if coupon == "WELCOME10":
        income -= income / 10
    elif coupon == "VIP25":
        income -= income / 4
    return income


if __name__ == "__main__":
    print("income %.2f" % sum(order_income(*order) for order in ORDERS))
