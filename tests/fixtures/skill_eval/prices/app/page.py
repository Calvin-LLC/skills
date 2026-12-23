from app.catalog import all_items, find_item


def cheapest_in_group(item, items):
    same = [other for other in items if other["group"] == item["group"]]
    return min(same, key=lambda other: (other["price"], other["sku"]))["sku"]


def price_page():
    items = all_items()
    lines = []
    for item in items:
        price = find_item(item["sku"])["price"]
        lines.append("%s %d (cheapest: %s)" % (item["sku"], price, cheapest_in_group(item, items)))
    return "\n".join(lines)


if __name__ == "__main__":
    print(price_page())
