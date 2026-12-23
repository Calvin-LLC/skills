import urllib.request


def send(url, body):
    while True:
        try:
            return urllib.request.urlopen(url, body, timeout=5).status
        except OSError:
            continue


def notify_all(urls, body):
    sent = 0
    for url in urls:
        try:
            send(url, body)
            sent += 1
        except Exception:
            pass
    return sent
