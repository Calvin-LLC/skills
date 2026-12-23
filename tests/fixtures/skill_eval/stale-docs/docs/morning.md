# Running it every morning

Add this line to the crontab:

```
0 6 * * * cd /srv/stock && python -m app.report --format csv > /srv/www/today.csv
```

The first line names the columns. A product name with a comma in it is put in quotes, so the file opens in a spreadsheet as it is. Rows with the same quantity are sorted by name.

Cron sends a mail when the exit code is 1, which means that the stock file was empty.
