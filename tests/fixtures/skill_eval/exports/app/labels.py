def shelf_label(name, qty):
    return name.upper()


def count_label(name, qty):
    return "%d left" % qty


def price_label(name, price):
    return "%s %d kr" % (name, whole_kroner(price))


def whole_kroner(price):
    return int(round(price))
