# Orders

`app/orders.py` turns the order file into rows for the packing list. `python -m app.nightly data/orders.json` prints them every night.

Orders of 500 kr or more ship free. Smaller orders pay 49 kr.
