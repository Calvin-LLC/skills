# Settings

| Variable | What it does | Default |
|---|---|---|
| `STOCK_DB` | the stock file to read | `data/stock.csv` |
| `STOCK_ROWS` | how many rows to print | 50 |

`--limit` wins over the variable. Set the variable in `/etc/environment` on the till computers, since they start the report without a shell.
