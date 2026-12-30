# Test fixtures: SYNTHETIC, NOT REAL DATA

Everything in this folder is made up for unit tests. No number here was read from
any Slip system, and none of it may be copied into `manual/`, `data/raw/` or a
snapshot. Ids and names start with `SYN` or `SYNTHETIC` so a stray copy is obvious.
The tests copy these files into a temporary folder and never into the app's own
`data/` or `manual/`.
