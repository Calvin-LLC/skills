from app.store import load_orders


def monthly_report():
    orders = load_orders()
    cancelled = [order for order in orders if order["status"] == "cancelled"]
    for order in cancelled:
        orders.remove(order)
    return {"orders": len(orders), "cancelled": len(cancelled), "gross": sum(order["total"] for order in orders)}
