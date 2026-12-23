import datetime


def pay_by(start, wait):
    result = start + datetime.timedelta(wait)
    if result.isoweekday() == 6:
        result = result + datetime.timedelta(2)
    elif result.isoweekday() == 7:
        result = result + datetime.timedelta(1)
    return result
