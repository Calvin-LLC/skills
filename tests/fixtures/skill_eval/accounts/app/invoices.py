from datetime import timedelta


def due_date(sent, days=14):
    day = sent + timedelta(days=days)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day
