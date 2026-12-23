# Probing a version feed

Read at step 7 of `SKILL.md`, when the repo tracks a binary that a CDN or version feed serves.

1. Build the real URL from the fetch script itself, with every template variable substituted. A URL with a `${PRODUCT_ID}`-style placeholder left in, or a controller root path, returns 403 or 000 and reads as lost access when the full URL answers.
2. Request headers only, so the etag arrives without the blob: `curl -sI -o <null device> -w '%{http_code} etag=%header{etag}' <url>`.
3. Compare the etag with the repo's recorded `.last-*` stamp. A different etag is a finding for the brief: a newer upstream build that no tracking note shows yet.
4. Check for a scheduled monitoring job before promising automatic alerts.

Done when the brief states the HTTP status and whether the etag matches the stamp.
