import sys

from app import formats, stock


def render(kind):
    return getattr(formats, "render_" + kind)(stock.rows())


def run():
    print(render(sys.argv[1]))
