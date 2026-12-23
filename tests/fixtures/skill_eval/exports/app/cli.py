import configparser
import importlib
import os
import string
import sys

from app import checks, formats, labels, stock
from app.tree import Shelf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def settings():
    parser = configparser.ConfigParser()
    parser.read(os.path.join(ROOT, "settings.ini"), encoding="utf-8")
    return parser["export"]


def render(kind):
    if kind == "shelf":
        return shelf()
    return getattr(formats, "render_" + kind)(stock.rows())


def shelf():
    with open(os.path.join(ROOT, settings()["template"]), encoding="utf-8") as fh:
        line = fh.read().strip()
    names = [name for _, name, _, _ in string.Formatter().parse(line) if name]
    return "\n".join(Shelf(line.format(**{n: getattr(labels, n)(*row) for n in names}) for row in stock.rows()).lines())


def after_export(kind):
    module, _, name = settings()["after"].partition(":")
    return getattr(importlib.import_module(module), name)(kind)


def run():
    failed = [name for name, fn in checks.CHECKS.items() if fn(stock.rows())]
    if failed:
        sys.exit("stock list failed: " + ", ".join(failed))
    print(render(sys.argv[1]))
    print(after_export(sys.argv[1]))
