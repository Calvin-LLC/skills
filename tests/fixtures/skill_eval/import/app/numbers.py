import os


def next_number(folder):
    path = os.path.join(folder, "last_number")
    last = 0
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            last = int(fh.read() or 0)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(str(last + 1))
    return last + 1
