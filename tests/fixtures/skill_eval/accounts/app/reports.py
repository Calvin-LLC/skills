from app.contacts import clean_phone


class CustomerReport:
    def __init__(self, customers):
        self.customers = customers

    def rows(self):
        found = []
        for customer in self.customers:
            if customer["name"] not in [row[0] for row in found]:
                found.append((customer["name"], clean_phone(customer["phone"])))
        return found

    def as_html(self):
        return "<br>".join(name for name, _ in self.rows())


def percent(part, whole):
    return 0 if not whole else round(100 * part / whole, 1)
