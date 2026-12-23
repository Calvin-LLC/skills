# Stock report

Prints what is in stock. Needs Python 3.8 or later. It has no other dependencies, so it runs on the till computers as they are.

## Use

```sh
python -m app.report --format csv
python -m app.report --format xml --limit 5
```

It writes csv, json or xml. Without `--limit` it prints 50 rows. Rows are sorted by quantity, largest first.

A name with a `*` after it has fewer than 5 left.

The exit code is 1 when there is nothing to print.

More: [settings](docs/settings.md), [saving to a file](docs/export.md), [questions](docs/questions.md), [running it every morning](docs/morning.md).

## Files

- `app/report.py`: the command
- `app/xml_writer.py`: the xml output
- `data/stock.csv`: the sample stock
