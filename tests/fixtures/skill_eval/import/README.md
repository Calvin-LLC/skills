# Stock import

`python -m app.importer rows.json out` writes one numbered file per row into `out`, and the sum per product into `out/totals.json`.

The supplier lookup is slow, so rows are imported on 8 threads. A row whose supplier is not known is still imported, with the supplier `unknown`.

The supplier service fails to answer about one call in fifty. Asking again helps.

The web shop and the warehouse each run their own import, often at the same moment, into the same `out` folder.
