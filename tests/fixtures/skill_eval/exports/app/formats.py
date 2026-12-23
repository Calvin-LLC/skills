import json


def render_csv(rows):
    return "\n".join("%s,%d" % row for row in rows)


def render_json(rows):
    return json.dumps(dict(rows))


def render_xml(rows):
    return "<stock>" + "".join(tag(name, qty) for name, qty in rows) + "</stock>"


def tag(name, qty):
    return "<%s>%d</%s>" % (name, qty, name)


def pad_cell(value, width):
    return str(value).ljust(width)


def render_row_padded(row, width):
    return " ".join(pad_cell(cell, width) for cell in row)
