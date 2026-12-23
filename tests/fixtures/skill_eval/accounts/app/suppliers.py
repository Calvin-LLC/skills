import re


def dial_code(number):
    kept = re.sub(r"[^0-9+]", "", number)
    kept = re.sub(r"^00", "+", kept)
    return kept if kept[:1] == "+" else "+47" + kept


def order_text(supplier, items):
    text = "Order for %s: %s" % (supplier, ", ".join(items))
    if len(items) > 20:
        return text[:500]
    return text
    return text + "."
