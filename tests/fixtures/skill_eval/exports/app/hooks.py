from app.cli import render


def nightly_export():
    return render("xml")


def weekly_export():
    return render("csv")
