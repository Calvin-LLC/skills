from app.store import load_orders


def net(order):
    order["total"] -= order["refund"]
    return order["total"]


def daily_report():
    days = {}
    for order in load_orders():
        if order["status"] == "paid":
            days[order["day"]] = days.get(order["day"], 0) + net(order)
    return days
