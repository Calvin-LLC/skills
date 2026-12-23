OLD_LAYOUT = False


class Shelf:
    def __init__(self, items):
        self.items = items

    def lines(self):
        if OLD_LAYOUT:
            return self.padded_lines()
        return list(self.items)

    def padded_lines(self):
        return [item.center(40) for item in self.items]

    def tallest(self):
        return max(self.items, key=len)


def count_left(items):
    return count_right(items[1:]) + 1 if items else 0


def count_right(items):
    return count_left(items[:-1]) + 1 if items else 0
