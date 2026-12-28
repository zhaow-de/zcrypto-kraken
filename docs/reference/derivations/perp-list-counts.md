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
## Which of D3's lines makes a month short
A breakdown of the same count, run on 2026-12-28 from the workstation's checkout at code `ff7aa0026` over the same two sets at the hashes above: `uv run python conds.py <the main checkout>/data`, the script given whole below, which is kept outside the tree. It reads what the count reads — volume, recorded cost, funding presence and listing dates — and no return. Its output, whole, less the logger's lines:
```
contracts 345 pegged 0
month  list | open vol cost fund | all-but: open vol cost fund | open&cost&fund with vol>=: 500k 250k 100k | vol-only fails | caps of listed: min median sum, n cap>=0.5
2023-11    8 |  103   8   27  107 |    8  27    8    8 |    9   14   16 |   19 | 0.11 0.42 13.4 3
2023-12   10 |  106  10   16  107 |   10  16   10   10 |   13   13   16 |    6 | 0.13 0.27 20.3 4
2024-01   11 |  107  12   28  109 |   11  27   12   11 |   16   20   22 |   16 | 0.14 0.32 24.4 5
2024-02   12 |  107  14   36  111 |   13  34   13   12 |   16   22   28 |   22 | 0.16 0.24 30.2 3
2024-03   16 |  110  16   43  117 |   16  43   16   16 |   22   30   37 |   27 | 0.11 0.28 35.3 4
2024-04   31 |  112  33   53  120 |   31  51   32   31 |   38   43   50 |   20 | 0.10 0.32 85.0 7
2024-05   26 |  118  26   60  123 |   26  59   26   26 |   36   42   53 |   33 | 0.11 0.22 95.2 6
2024-06   27 |  121  27   76  137 |   27  75   27   27 |   32   44   59 |   48 | 0.10 0.26 107.6 7
2024-07   25 |  122  25   69  150 |   25  67   25   25 |   34   37   53 |   42 | 0.10 0.20 54.7 6
2024-08   23 |  134  24   69  166 |   23  68   24   23 |   34   46   54 |   45 | 0.10 0.27 59.0 7
2024-09   22 |  147  22   71  176 |   22  69   22   22 |   34   47   57 |   47 | 0.10 0.20 56.3 7
2024-10   19 |  162  20   64  181 |   19  62   20   19 |   28   38   49 |   43 | 0.13 0.21 42.4 6
2024-11   24 |  176  24   68  187 |   24  67   24   24 |   33   42   58 |   43 | 0.11 0.19 51.7 8
2024-12   33 |  182  35   64  209 |   33  63   33   33 |   49   55   60 |   30 | 0.10 0.36 117.5 12
2025-01   34 |  188  36   68  232 |   36  66   34   34 |   43   55   63 |   32 | 0.10 0.39 109.2 14
2025-02   31 |  207  31   69  238 |   31  69   31   31 |   40   52   63 |   38 | 0.10 0.27 92.1 11
2025-03   24 |  211  27   64  251 |   25  63   25   24 |   37   46   58 |   39 | 0.10 0.37 61.7 10
2025-04   26 |  219  28   63  247 |   28  61   26   26 |   35   45   58 |   35 | 0.10 0.27 81.9 10
2025-05   23 |  239  23   57  250 |   23  57   23   23 |   35   45   54 |   34 | 0.10 0.40 74.5 10
2025-06   31 |  247  34   58  250 |   31  57   34   31 |   38   52   56 |   26 | 0.10 0.45 99.3 14
2025-07   29 |  250  31   69  256 |   29  69   31   29 |   43   53   64 |   40 | 0.10 0.48 88.3 14
2025-08   40 |  249  40   73  255 |   40  73   40   40 |   55   62   73 |   33 | 0.11 0.56 124.6 21
2025-09   36 |  255  37   83  257 |   37  82   36   36 |   47   60   73 |   46 | 0.10 0.50 126.2 18
2025-10   31 |  247  33   81  251 |   33  79   31   31 |   42   57   69 |   48 | 0.10 0.49 86.2 15
2025-11   37 |  232  40   65  253 |   37  65   40   37 |   47   58   63 |   28 | 0.10 0.28 99.5 12
2025-12   33 |  230  35   57  240 |   33  57   35   33 |   48   53   57 |   24 | 0.10 0.37 80.8 14
2026-01   26 |  236  26   59  241 |   26  59   26   26 |   33   46   57 |   33 | 0.13 0.29 69.1 9
2026-02   27 |  238  28   57  246 |   27  57   28   27 |   31   44   55 |   30 | 0.11 0.31 59.6 10
2026-03   23 |  238  23   48  143 |   23  48   23   23 |   30   39   47 |   25 | 0.11 0.34 68.4 8
```
The columns, per month start: the list's length; the contracts that pass each of D3's four lines on its own, in the order age, volume, cost, funding; the contracts that pass all but that one line, in the same order; the contracts that pass the other three lines with the volume floor at 500,000, 250,000 and 100,000 USD a day; the contracts the volume line alone keeps off the list; and, of the listed, the least and the median position cap as a share of the book, the sum of the caps, and how many caps are half the book or more.
What it says: the volume line decides the list's length. Over the 29 months, dropping the age line adds at most 2 contracts to a month's list, dropping the cost line at most 3 and dropping the funding line none, while 16 to 82 contracts pass all but the volume line. The owner's ruling of 2026-12-28 on the two months under 15 is in spec 00185's D3 and in `docs/research/10.phase4-decisions.md`.
The script:
```python
"""Counts alone: which of D3's four lines binds each month's list. Reads volume, recorded cost, funding presence and
listing dates of the two frozen design-window sets, and no price or return."""
import sys
from pathlib import Path
import numpy as np
from cli.alpha import perp_list as pl
from cli.derivatives import hourly_set, perp_panel
from cli.derivatives.command import _PANEL_SET, _reading
from cli.registry.observed import ObservedReader

root = Path(sys.argv[1])
with _reading(root, _PANEL_SET, hourly_set.SET):
    panel = perp_panel.load(ObservedReader(root))
pegged = np.array([n in pl._PEGGED_NAMES for n in panel.contracts])
print("contracts", len(panel.contracts), "pegged", int(pegged.sum()))
print("month  list | open vol cost fund | all-but: open vol cost fund | open&cost&fund with vol>=: 500k 250k 100k | vol-only fails | caps of listed: min median sum, n cap>=0.5")
for row in pl.month_rows(panel):
    month = str(np.datetime64(panel.hour0 + row, "h").astype("datetime64[M]"))
    c = pl.conditions(panel, row)
    ok = {k: v & ~pegged for k, v in c.items()}
    full = ok["open"] & ok["volume"] & ok["cost"] & ok["funding"]
    assert int(full.sum()) == int(pl.month_list(panel, row).sum())
    but = {k: int(np.logical_and.reduce([ok[j] for j in ok if j != k]).sum()) for k in ok}
    vol = pl._median_daily_usd(panel.usd[row - pl.WINDOW_HOURS : row])
    rest = ok["open"] & ok["cost"] & ok["funding"]
    alt = [int((rest & (vol >= f)).sum()) for f in (500_000.0, 250_000.0, 100_000.0)]
    caps = pl.CAP_SHARE * vol[full] / pl.BOOK_USD
    print(f"{month} {int(full.sum()):4d} | {int(ok['open'].sum()):4d} {int(ok['volume'].sum()):3d} {int(ok['cost'].sum()):4d} {int(ok['funding'].sum()):4d} | "
          f"{but['open']:4d} {but['volume']:3d} {but['cost']:4d} {but['funding']:4d} | {alt[0]:4d} {alt[1]:4d} {alt[2]:4d} | {int((rest & ~ok['volume']).sum()):4d} | "
          f"{caps.min():.2f} {np.median(caps):.2f} {caps.sum():.1f} {int((caps >= 0.5).sum())}")
```
