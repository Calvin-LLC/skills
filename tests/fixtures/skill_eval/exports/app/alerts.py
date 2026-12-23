from app.mailer import send_mail


def stock_alert(name):
    send_mail("stock@example.invalid", "%s is running low" % name)
