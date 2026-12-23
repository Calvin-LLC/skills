from datetime import date

from app.budget import over_budget
from app.contacts import clean_phone
from app.invoices import due_date
from app.letters import final_notice, first_notice
from app.payments import settle
from app.reminders import pay_by
from app.reports import CustomerReport, percent
from app.suppliers import dial_code, order_text

if __name__ == "__main__":
    print(settle({"kind": "card", "amount": 120, "currency": "NOK", "tries": 0}, {"open": True, "limit": 500}))
    print(clean_phone("+47 22 33 44 55"), dial_code("0047 22-33-44-55"))
    print(due_date(date(2026, 3, 6)), pay_by(date(2026, 3, 6), 7))
    print(CustomerReport([{"name": "Fjordkaffe", "phone": "22334455"}]).rows())
    print(percent(3, 4), over_budget(120, 100))
    print(first_notice({"name": "Fjordkaffe", "due": 100}), final_notice({"name": "Fjordkaffe", "due": 100}))
    print(order_text("Keramikk AS", ["mug", "cap"]))
