from app.contacts import clean_phone
from app.payments import settle
from app.suppliers import dial_code

if __name__ == "__main__":
    print(settle({"kind": "card", "amount": 120, "currency": "NOK", "tries": 0}, {"open": True, "limit": 500}))
    print(clean_phone("+47 22 33 44 55"), dial_code("0047 22-33-44-55"))
