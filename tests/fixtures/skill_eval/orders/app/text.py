import re


def make_slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def shorten(value, width):
    return value if len(value) <= width else value[:width - 3] + "..."
