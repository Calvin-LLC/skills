import smtplib


def send_mail(to, text):
    with smtplib.SMTP("localhost") as server:
        server.sendmail("shop@example.invalid", [to], text)
