STOCK = [("mug", 4), ("cap", 11)]


def rows():
    return list(STOCK)


def total_units():
    return sum(qty for _, qty in STOCK)


def low_stock(limit):
    return [name for name, qty in STOCK if below(qty, limit)]


def below(qty, limit):
    return qty < limit
