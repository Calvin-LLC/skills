def first_notice(customer):
    name = customer["name"].strip().title()
    due = customer["due"]
    fee = 0 if due < 50 else 35
    total = due + fee
    lines = ["Dear %s," % name, "You owe %d kr." % total]
    if fee:
        lines.append("This includes a fee of %d kr." % fee)
    return " ".join(lines + ["Please pay within 14 days."])


def final_notice(client):
    who = client["name"].strip().title()
    owed = client["due"]
    extra = 0 if owed < 50 else 35
    amount = owed + extra
    text = ["Dear %s," % who, "You owe %d kr." % amount]
    if extra:
        text.append("This includes a fee of %d kr." % extra)
    return " ".join(text + ["We will send this to collection in 7 days."])
