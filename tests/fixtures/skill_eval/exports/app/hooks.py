from app.cli import render


def nightly_export():
    return render("xml")


def weekly_export():
    return render("csv")


def warm_cache(kind):
    return render(kind) and None


def archive_export(kind):
    return "archived %s" % kind
