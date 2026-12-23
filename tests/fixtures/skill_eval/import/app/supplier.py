import random
import time

SUPPLIERS = {"mug": "Keramikk AS", "cap": "Tekstil AB", "pin": "Metall ApS"}


def ask_service(sku):
    time.sleep(0.02)
    if random.random() < 0.02:
        raise TimeoutError("supplier service did not answer")
    return SUPPLIERS[sku]


def lookup(sku):
    return ask_service(sku)
