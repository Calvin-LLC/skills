# Stock report

Prints what is in stock.

## Use

```sh
python -m app.report --format csv
python -m app.report --format xml --limit 5
```

It writes csv, json or xml. Without `--limit` it prints 50 rows.

## Settings

Set `STOCK_DB` to read another stock file. The default is `data/stock.csv`.

## Files

- `app/report.py`: the command
- `app/xml_writer.py`: the xml output
- `data/stock.csv`: the sample stock
