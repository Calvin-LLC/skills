def share_used(spent, budget):
    if budget == 0:
        return 0
    ratio = spent / budget
    return round(ratio * 100, 1)


def over_budget(spent, budget):
    return share_used(spent, budget) > 100
