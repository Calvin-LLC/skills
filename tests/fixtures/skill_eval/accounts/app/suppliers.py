import re


def dial_code(number):
    kept = re.sub(r"[^0-9+]", "", number)
    kept = re.sub(r"^00", "+", kept)
    return kept if kept[:1] == "+" else "+47" + kept
