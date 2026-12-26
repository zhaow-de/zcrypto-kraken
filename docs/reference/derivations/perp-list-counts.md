# The tradable list's length by month
How many contracts spec 00185's D3 lists at each month start of the design window, counted on the frozen sets `kraken-futures-panel` and `kraken-futures-hourly`. The count reads volume, recorded cost, funding presence and listing dates, and no return.
The command, run on 2026-12-26 from the branch `feat/00185-perps-substrate` at code `332ee12ab`, the data root the workstation's checkout: `uv run zcrypto derivatives list-count --data-root <the main checkout>/data`. The hourly set's `set_sha256` is `017df8c46a78c9731349549490b27e56132a8acfde0c75cf7404a4937ec61f0e`, the panel set's `c4e811fd0e04577f10c34a267fc8ab65d39a9ad15ac7e3fd8c5b03ac0cd3929d`. It exited 1, and its output, whole:
```
2023-11 8
2023-12 10
2024-01 11
2024-02 12
2024-03 16
2024-04 31
2024-05 26
2024-06 27
2024-07 25
2024-08 23
2024-09 22
2024-10 19
2024-11 24
2024-12 33
2025-01 34
2025-02 31
2025-03 24
2025-04 26
2025-05 23
2025-06 31
2025-07 29
2025-08 40
2025-09 36
2025-10 31
2025-11 37
2025-12 33
2026-01 26
2026-02 27
2026-03 23
list-count: least 8 in 2023-11
```
Its one line on stderr, less the logger's prefix: `a month from 2024-01 on lists fewer than 15 contracts`.
What it says of D3: 2024-01 lists 11 and 2024-02 lists 12, under the 15 that sends the rule back to the owner before any try is specified (spec 00185 D3, its last paragraph); from 2024-03 on no month lists fewer than 16. The months before 2024-01 are outside that line and are printed for the record. The panel's arrays open on 2023-09-30 and a month start is counted once 720 hours of rows stand behind it, which is why the first month printed is 2023-11.
