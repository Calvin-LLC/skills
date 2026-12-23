# Questions

**How do I print every row?** Pass `--limit 0`.

**Are sold-out items listed?** No. An item with nothing left is always skipped.

**Does the json output mark low stock?** Yes, with the same `*` after the name.

**What does the json output look like?** An object with the name as the key and the count as the value.

**Can I read a stock file from another folder?** Yes, set the variable in [settings](settings.md) to its full path.
