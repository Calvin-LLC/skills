CHECKS = {}


def check(name):
    def add(fn):
        CHECKS[name] = fn
        return fn
    return add


@check("empty")
def no_rows(rows):
    return not rows


@check("negative")
def negative_count(rows):
    return any(qty < 0 for _, qty in rows)


def duplicate_names(rows):
    names = [name for name, _ in rows]
    return len(names) != len(set(names))
