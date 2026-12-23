# Shop

`python -m app.cli mug 10 2 WELCOME10` prints the cart, invoice, quote and email figures for one line.

`python -m reports.month` prints what the sample orders brought in.

`python tools/reprice.py mug 10` prints the price for the shelf label, rounded to whole kroner.

The code `STAFF50` takes half off, on invoices only. The cart, quotes and emails ignore it on purpose.

Gift cards (`gift`) are never discounted, whatever the coupon.
