# The second batch of registered trials read at Tier 6 — 24 records rebuilt from declared candidates, each read on a unique match or on a tie that agrees at Tier 6
**Ruling.** Iteration `iter-233`, branch `feat/iter-233-tier6-second-batch`, cut from `develop` at `23df40db7`, for topic `T0235` (`docs/open-topics/T0235-read-the-second-batch-of-registered-trials-at-tier-6.md`). The owner said, verbatim, on 2026-12-18: "concerning the trials re-run at Tier 6, if possible, combine the 19 replayable and 1-47 together. Otherwise, the 19 first."; by 2026-12-18 19:58:00Z: "Narrow the rule to EUR and basket coins, and register a topic for the Tier 6's second batch"; on 2026-12-19, after #1014 merged: "start the second batch"; and by 2026-12-19 22:20:32Z, asked how a rebuild is chosen, the owner picked "Declared candidates, unique match (Recommended)", whose text reads: "The spec lists each gap's few candidates from the tree before any run. A record gets a Tier 6 reading only if exactly ONE combination reproduces all its stored figures at the old cost; two or none leaves it unread. Uniqueness matters because a cost formula can agree at the old fee and split at Tier 6. Up to all 24." By 2026-12-19 23:08:10Z, asked the two cases that ruling leaves open, the owner picked "Read if they agree at Tier 6 (Recommended)" and "Report, don't gate (Recommended)", and approved this spec: "Approve" (the section *The owner's rulings on the two open cases*). Tier 6 is the owner's assumption, as in spec 00181. Spec 00181's D3, D4, D5, D6 and D9 bind this spec; it cites them and does not restate them.
## The measured basis
Measured 2026-12-20 on `feat/iter-233-tier6-second-batch` at `6e674d80d`, whose code is `23df40db7`'s, by the program below, saved as `.tmp/fixer/basis.py` and run from the worktree root with `uv run python .tmp/fixer/basis.py > .tmp/fixer/basis.out 2>&1`, its output pasted below whole. It reads the registry, the reading ledger, the code by import and by AST, git history, the tree by `git grep`, and from the main checkout's `data/ohlc-full` each file's timestamps and the lengths, first and last stamps and closes that the records' weak `dataset_hash` digests. It computes no return, Sharpe, p-value or DSR over any data set: its DSR and p-value lines take registry figures alone, item 6 runs the two books on a synthetic random walk, and item 15 runs record 35's B sleeve and its weights on synthetic ones. Below, `06:`, `07:`, `09:`, `10:` and `13:` cite lines of `docs/research/06.phase4-a1-results.md`, `docs/research/07.phase4-a1-cost-reality.md`, `docs/research/09.phase4-a2-results.md`, `docs/research/10.phase4-decisions.md` and `docs/research/13.phase5-decisions.md`, and `00033:` and `00037:` lines of those specs, 00037 as it stood at `93d5e8a4d`; item 8 prints each cited line.
```python
"""Spec 00183's measured basis: the registry, the tree, git history and the main checkout's ohlc-full timestamps and weak
digests read; no return, Sharpe, p-value or DSR computed over real data. The DSR and p-value lines take registry figures
alone as input; items 6 and 15 run on synthetic random walks."""

import ast
import hashlib
import json
import math
import random
import statistics
import subprocess
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import polars as pl

from cli.alpha.a1 import A1Config, a1_book_returns
from cli.alpha.a2 import A2Config, a2_book_returns
from cli.portfolio.record43_book import record34_var_trials
from cli.portfolio.record44_legs import a1_family_var_trials_4h
from cli.validation import deflated_sharpe_ratio

print("start", datetime.now(UTC).isoformat(timespec="seconds"))
REPO = Path.cwd()
DATA = Path("/home/zhaow/Projects/zcrypto-kraken/data/ohlc-full")
ASSETS = ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP")
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
V = [":!*vault.yml", ":!*.vault", ":!*.sops.*", ":!*vault-password", ":!*vault-password.*", ":!infra/ansible/files/*_ed25519"]
records = {json.loads(line)["trial_id"]: json.loads(line) for line in (REPO / "docs/reference/trial-registry.jsonl").read_text().splitlines()}
SCOPE = (*range(17, 33), *range(35, 43))
GROUPS = {"A": range(17, 25), "B": range(25, 33), "C": (35,), "D": range(36, 40), "E": range(40, 43)}

print("1. HEAD", git("rev-parse", "HEAD").strip(), "| registry records", len(records), "| ledger readings", len((REPO / "docs/reference/reading-ledger.jsonl").read_text().splitlines()))

print("2. the spec each record's spec_hash names")
for group, ids in GROUPS.items():
    for t in ids:
        r = records[t]
        print(f"   {group} {t}: {r['family']} n {r['n_trials_in_family']} {r['verdict']} {r['iteration']} seeds {r['seeds']} | run_ref {r['run_ref'][:70]}")
specs = {hashlib.sha256(p.read_bytes()).hexdigest(): p.name for p in (REPO / "docs/specs").glob("*.md")}
for rev in git("log", "--format=%h", "--", "docs/specs/00037-two-sleeve-system-design.md").split():
    blob = subprocess.run(["git", "show", f"{rev}:docs/specs/00037-two-sleeve-system-design.md"], capture_output=True, check=True).stdout
    specs.setdefault(hashlib.sha256(blob).hexdigest(), f"00037-two-sleeve-system-design.md at {rev} (not at HEAD)")
for h in sorted({records[t]["spec_hash"] for t in SCOPE}):
    print(f"   {h[:12]} -> {specs.get(h, 'NO FILE')} | records {[t for t in SCOPE if records[t]['spec_hash'] == h]}")

print("3. the data: the weak digest of tests/test_legacy_dataset_pins.py:_legacy_manifest over the main checkout's ohlc-full")
frames = {iv: {a: pl.read_parquet(DATA / a / "EUR" / f"{iv}.parquet", columns=["ts", "close"]) for a in ASSETS} for iv in (1440, 240)}
digests = {}
for iv, fr in frames.items():
    parts = [f"{a}:{len(f)}:{f['ts'][0]}:{f['ts'][-1]}:{f['close'][0]}:{f['close'][-1]}" for a, f in fr.items()]
    digests[iv] = hashlib.sha256("|".join(sorted(parts)).encode()).hexdigest()
    cited = [t for t in SCOPE if records[t]["dataset_hash"] == digests[iv]]
    print(f"   {iv}: {digests[iv][:12]} cited by {cited}")
print("   records whose dataset_hash matches neither:", [t for t in SCOPE if records[t]["dataset_hash"] not in digests.values()])
for iv, fr in frames.items():
    union = sorted(set().union(*[set(f["ts"].to_list()) for f in fr.values()]))
    last = {a: f["ts"].max() for a, f in fr.items()}
    btc = set(fr["BTC"]["ts"].to_list())
    missing = [t for t in union if t not in btc and t > min(btc)]
    by_start = Counter(t.year for t in union[:-1])
    by_close = Counter(t.year for t in union[1:])
    print(f"   {iv}: union stamps {len(union)}, returns {len(union) - 1}, first {union[0]}, last {union[-1]}; latest stamp of any asset {max(last.values())}; any stamp on or after 2026-04-01: {any(v >= datetime(2026, 4, 1, tzinfo=v.tzinfo) for v in last.values())}")
    print(f"      returns by bar-start year: 2013 {by_start[2013]}, 2026 {by_start[2026]}; by bar-close year: 2013 {by_close[2013]}, 2026 {by_close[2026]}")
    print(f"      BTC absent at {len(missing)} union stamps after its first bar: {[str(t) for t in missing][:8]}")
    print(f"      the first union stamp each asset holds: {sorted((str(f['ts'].min())[:10], a) for a, f in fr.items())[:3]} ...")

print("4. the code each driver ran against HEAD: docstring-stripped AST, at each iteration's commit")


def stripped(src: str, name: str | None = None) -> str:
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module, ast.AsyncFunctionDef)) and node.body and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant) and isinstance(node.body[0].value.value, str):
            node.body = node.body[1:] or [ast.Pass()]
    if name is not None:
        tree = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.dump(tree)


MODULES = ("cli/alpha/a1.py", "cli/alpha/a2.py", "cli/alpha/killbar.py", "cli/validation/dsr.py", "cli/validation/spa.py", "cli/validation/bootstrap.py", "cli/validation/metrics.py", "cli/benchmark/strategies.py", "cli/backtest/engine.py", "cli/costs/margin.py", "cli/risk/governor.py", "cli/risk/limits.py", "cli/portfolio/builder.py")
ITER = {"iter-047 (A)": "3dba9360b", "iter-053 (B)": "cb0fe0925", "iter-072 (C)": "43159df2a", "iter-074 (D)": "bc56cfb4e", "iter-075 (E)": "86d9c6aae"}
for label, rev in ITER.items():
    row = {}
    for path in MODULES:
        old = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True)
        row[path.split("/")[-1]] = "absent" if old.returncode else ("same" if stripped(old.stdout) == stripped((REPO / path).read_text()) else "DIFF")
    print(f"   {label} {rev}: {row}")
old_bar = git("show", "3dba9360b:cli/alpha/killbar.py")
print("   a1_kill_bar at 3dba9360b == at cb0fe0925:", stripped(old_bar, "a1_kill_bar") == stripped(git("show", "cb0fe0925:cli/alpha/killbar.py"), "a1_kill_bar"))
print("   a1_kill_bar at 43159df2a == HEAD:", stripped(git("show", "43159df2a:cli/alpha/killbar.py"), "a1_kill_bar") == stripped((REPO / "cli/alpha/killbar.py").read_text(), "a1_kill_bar"))
print("   net_of_cost_verdict at cb0fe0925 == HEAD:", stripped(git("show", "cb0fe0925:cli/alpha/killbar.py"), "net_of_cost_verdict") == stripped((REPO / "cli/alpha/killbar.py").read_text(), "net_of_cost_verdict"))
print("   limits.py apply_position_caps at 43159df2a == HEAD:", stripped(git("show", "43159df2a:cli/risk/limits.py"), "apply_position_caps") == stripped((REPO / "cli/risk/limits.py").read_text(), "apply_position_caps"))
print("   3dba9360b:cli/alpha/killbar.py lines:", {n: line.strip() for n, line in enumerate(old_bar.splitlines(), 1) if n in (11, 14, 65, 66, 71, 74, 75, 78, 85, 92)})
old_fn = next(n for n in ast.parse(old_bar).body if isinstance(n, ast.FunctionDef) and n.name == "a1_kill_bar")
print("   3dba9360b:cli/alpha/killbar.py a1_kill_bar spans lines", old_fn.lineno, "to", old_fn.end_lineno)
print("   reality_check_pvalue's default n_resamples at 3dba9360b:", [line.strip() for line in git("show", "3dba9360b:cli/validation/spa.py").splitlines() if line.startswith("def reality_check_pvalue") or '"p_value":' in line])

print("5. BTC's coverage check at each iteration's commit, and A2's call of it")
for label, rev in ITER.items():
    a1 = git("show", f"{rev}:cli/alpha/a1.py").splitlines()
    a2 = subprocess.run(["git", "show", f"{rev}:cli/alpha/a2.py"], capture_output=True, text=True).stdout.splitlines()
    print(f"   {label}: a1.py {[(n, l.strip()) for n, l in enumerate(a1, 1) if 'no None gaps' in l]} | a2.py {[(n, l.strip()) for n, l in enumerate(a2, 1) if l.strip().startswith('_validate_prices_by_asset(')] or 'absent'}")

print("6. synthetic: a 10-asset random walk, BTC gap-free, the first position of each book")
rng = random.Random(7)
walk = {a: [100.0] for a in ASSETS}
for a in ASSETS:
    for _ in range(400):
        walk[a].append(walk[a][-1] * (1 + rng.gauss(0.0005, 0.03)))
a1 = a1_book_returns(walk, walk["BTC"], config=A1Config(base="equal_risk_basket", regime="ensemble", short="confirmed_bear", target_vol=0.10))
a2d = a2_book_returns(walk, config=A2Config(lookbacks=(10, 20, 40), short="on", target_vol=0.10))
print("   A1 bar-0 positions:", {a: a1["asset_positions"][a][0] for a in ASSETS[:3]}, "all zero:", all(a1["asset_positions"][a][0] == 0.0 for a in ASSETS), "| first nonzero bar:", min(k for k in range(400) if any(a1["asset_positions"][a][k] for a in ASSETS)))
print("   A2 bar-0 positions all zero:", all(a2d["asset_positions"][a][0] == 0.0 for a in ASSETS), "| first nonzero bar:", min(k for k in range(400) if any(a2d["asset_positions"][a][k] for a in ASSETS)))
gross = [sum(a2d["asset_positions"][a][k] * (walk[a][k + 1] / walk[a][k] - 1) for a in ASSETS) for k in range(400)]
print("   A2 max |sum pos*ret - net_returns| on the walk:", max(abs(g - n) for g, n in zip(gross, a2d["net_returns"])))

print("7. registry figures alone")
m = {t: records[t]["metrics"] for t in records}
for a, b in ((15, 17), (16, 18)):
    keys = sorted(set(m[a]) | set(m[b]))
    print(f"   record {b} vs {a}: keys differing {[k for k in keys if m[a].get(k) != m[b].get(k)]}; keys only in {b}: {sorted(set(m[b]) - set(m[a]))}")


def at_stored(value: float, stored: float) -> bool:
    """tests/test_record44_legs.py:34's rule."""
    return round(value, max(4, -Decimal(repr(stored)).as_tuple().exponent)) == stored


pp = {t: m[t]["per_period_sharpe"] for t in range(1, 33)}
for group, ids, total in (("A", range(17, 25), 24), ("B", range(25, 33), 32)):
    for vname, var in ((f"var({ids[0]}-{ids[-1]})", statistics.variance([pp[t] for t in ids])), (f"var(1-{ids[-1]})", statistics.variance([pp[t] for t in range(1, ids[-1] + 1)]))):
        for nname in ("own n", f"n {total}"):
            diffs = [abs(deflated_sharpe_ratio(pp[t], 4581, records[t]["n_trials_in_family"] if nname == "own n" else total, var) - m[t]["dsr"]) for t in ids]
            print(f"   {group} dsr, {nname}, {vname} = {var!r}: max |diff| {max(diffs):.3e}")
var33, var32 = 6 * a1_family_var_trials_4h(), record34_var_trials()
print(f"   var33 = 6 x a1_family_var_trials_4h() {var33!r}; var32 = record34_var_trials() {var32!r}")
for t in range(36, 40):
    out = {name: at_stored(deflated_sharpe_ratio(m[t]["per_period_sharpe_4h"], 27337, records[t]["n_trials_in_family"], v / 6), m[t]["dsr_corrected"]) for name, v in (("var33/6", var33), ("var32/6", var32))}
    print(f"   D {t} dsr_corrected {m[t]['dsr_corrected']} at n {records[t]['n_trials_in_family']}, sr the stored per_period_sharpe_4h: at stored precision {out}")
for t in range(40, 43):
    sr = m[t]["ann_sharpe_noc"] / math.sqrt(365)
    out = {name: (round(deflated_sharpe_ratio(sr, 4581, records[t]["n_trials_in_family"], v), 6), at_stored(deflated_sharpe_ratio(sr, 4581, records[t]["n_trials_in_family"], v), m[t]["dsr"])) for name, v in (("var33", var33), ("var32", var32))}
    print(f"   E {t} dsr {m[t]['dsr']} at n {records[t]['n_trials_in_family']}, sr ann/sqrt(365): {out}")
sr35, sr33 = m[35]["sharpe_full"] / math.sqrt(365), m[33]["sharpe_full"] / math.sqrt(365)
for name, v in (("var 0.0", 0.0), ("var(33, 35)", statistics.variance([sr33, sr35]))):
    print(f"   C 35 dsr {m[35]['dsr']} at n 2, sr sharpe_full/sqrt(365), {name}: {round(deflated_sharpe_ratio(sr35, 4581, 2, v), 7)}")
print("   A, B spa_p_value x 1001 integral:", all(abs(m[t]["spa_p_value"] * 1001 - round(m[t]["spa_p_value"] * 1001)) < 1e-9 for t in range(17, 33)), "| B net_of_cost_spa_p x 2001 integral:", all(abs(m[t]["net_of_cost_spa_p"] * 2001 - round(m[t]["net_of_cost_spa_p"] * 2001)) < 1e-9 for t in range(25, 33)))
for t in (35, *range(36, 43)):
    for key in sorted(k for k in m[t] if "spa_p" in k):
        stored = m[t][key]
        dp = max(4, -Decimal(repr(stored)).as_tuple().exponent)
        print(f"   {t} {key} {stored}: k/2001 rounding to it {[k for k in range(1, 2002) if round(k / 2001, dp) == stored]} | k/1001 {[k for k in range(1, 1002) if round(k / 1001, dp) == stored]}")

print("8. the lines the candidates cite, each found by git grep -n -F")
CITES = (
    ("docs/research/10.phase4-decisions.md", ("forward-fill BTC's single missing union day", "cost_stressed_returns = book_base_returns", "var_trials = statistics.variance of those 16", "calendar-year slices", "(2013-09-10→12-31, 109 periods)", "then re-run the kill bar's cost-stress leg", "Cost = per-asset net-position turnover x 1.5x Tier-1 maker (0.006) + short-leg margin carry", "the guarantee iter-053's per-asset turnover + margin-carry cost model rests on", "**n_trials=32 (chosen)**", "post-gate-warmup window (k>=200)", "where A2 books +6.26 annualized Sharpe over 109 periods", "the daily 17 was the same convention at n=4581", "var_4h = var_daily/6", "time-matched block (102 bars = 17 days)", "x1.5 cost stress, n_resamples=2000, seed 42", "mean_block=17 (the daily convention", "the 33 recorded per_period_sharpe rows", "Offset-AVERAGED (all C offsets), positions held between rebalances", "decides positions on each block's first day and HOLDS them", "drag 2.86->1.72%/yr at C=14", "halving the cost-stressed Sharpe (spot-only 0.81 → with-margin 0.40)", "**gated-B1 net-of-1.5×-cost Sharpe = 1.047**", "gated-B1 1.0708 vs A2 best 1.2322", "the 4 `short=\"on\"` arms -> **reject**", "Re-ran OFFSET-AVERAGED (mean over all block-start phases", "the run driver computes the margin cost", "gated-B1's 2014 per-period Sharpe is -0.1084")),
    ("docs/research/07.phase4-a1-cost-reality.md", ("= `|notional|·rate·7`", "full net-of-cost (offset mean [min–max])", "**averaged over all block-start phases**")),
    ("docs/research/06.phase4-a1-results.md", ("`position = sma_gate(BTC, 200) · vol_target(BTC_returns, 10 %/yr, 30d)`", "Results (full history 2013→2026, 4581 returns, zero-fee book vs zero-fee gated-B1)", "| base | regime | short | vol | annSharpe | maxDD |", "1.5× Tier-1 maker fee (0.60 %)")),
    ("docs/research/09.phase4-a2-results.md", ("| per-period Sharpe | **−0.108** |", "like the 89-period 2026", "`annSharpe` zero-fee; `netOfCostSh`", "zero-fee 1.2441 vs 1.244; net-of-cost 1.0471 vs 1.047", "| lookbacks | short | vol | annSharpe | maxDD | spotDrag %/yr | marginDrag %/yr |")),
    ("docs/specs/00033-a2-donchian-book-design.md", ("**Cost, charged from the first verdict**",)),
    ("docs/research/13.phase5-decisions.md", ("RATIFY k>=230 (post-warm-up under B3+vt-dynamic)", "rolling 30-bar inverse-vol on each sleeve's net-of-cost return series", "the governor on the capped book's own noc (feedback)", "ANY degenerate window falls back to 0.5/0.5", "x1.5/x2 cost stress, DSR (n=2 in P1", "each sleeve reproduces its frozen figures through this driver", "approximation: scaling a net return scales its cost component linearly", "same linear-cost overlay approximation as iter-058", "fees x1.5 (0.009/side) and x2 (0.012/side) applied to BOTH")),
    ("docs/specs/00181-tier6-rerun-design.md", ("**The spot 0.006.** Records 64", "the plan's worked example, 1.5 × 0.0012 = 0.0018")),
    ("cli/portfolio/record43_book.py", ("def btc_forward_filled", "def net_of_cost(", "def a1_offset_books", "return 0 if k < offset else offset", "def a1_offset_mean_positions", "def a1_offset_mean_book", "def record34_kill_bar", "stressed = [book[k] - statistics.mean(turnover[k] for turnover in turnovers) * stress_extra", "mean_block=17,", "def build_a2_sleeve", "net.append(out[\"net_returns\"][k] - turnover * cost_per_side)", "vols = [statistics.pstdev(", "def stressed_ungoverned", "both drivers wrote exactly this, then re-governed", "sleeve_nets = [net_of_cost(", "cap_breach_bars = sum(1 for k in range(n_4h)", "governed_net = [multipliers[k] * ungoverned_net[k]", "weight_stats = [", "\"spot_drag_pct_yr\": statistics.mean(turnover_series)", "QA_BUILDER_TOLERANCE = 1e-12", "regime_slices=calendar_year_slices(book, daily_ts),", "bench = build_combined_system(daily_prices, config=combined_config)", "h4_returns = asset_return_grid(h4_prices_ff)", "b_daily, b_daily_net = build_b_sleeve(daily_prices", "COST_PER_SIDE = 0.006", "A2_ARMS = {", "A1_CADENCE = 7", "QA_BENCH_DAILY = 1.2455", "QA_BENCH_4H = (1.2128, 1.2447)", "RECORD33_SHARPE = 1.3263", "def sleeve_weights", "if cost_per_side == COST_PER_SIDE:", "config = A1Config(base=\"equal_risk_basket\", regime=\"ensemble\", short=\"off\", target_vol=0.12)")),
    ("cli/portfolio/record44_legs.py", ("STUB_YEARS = ", "DECISIVE_START = 1380", "SPA_GRID = (", "def benchmark_4h_net_of_cost", "def a1_family_var_trials_4h", "def calendar_year_slices", "year = h4_ts[k + 1].year", "the end-of-move stamping the daily trials used")),
    ("cli/research/subjects_b1.py", ("var_trials=0.0,", "net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)", "\"spa_p_seed7\": grid[(30, 7)]", "\"spot_drag_pct_yr\": turnover_b / n * cost * PPY_4H", "\"max_drawdown\": max_drawdown(net_b)", "A stamp belongs to the year of its bar's start")),
    ("cli/research/subjects_tier6.py", ("def _keywords(", "def columns(", "_FIRST_UNREAD_BAR = ")),
    ("cli/research/subjects.py", ("**TIER6_SUBJECTS",)),
    ("tests/test_research_subjects_frozen.py", ("imports and the module docstring out",)),
    ("tests/test_portfolio_builder.py", ("def test_trial34_verdict_regression",)),
    ("tests/test_research_cost_keywords.py", ("\"build_a2_sleeve\"",)),
    ("cli/portfolio/builder.py", ("Governed cost is pre-governor cost times the multiplier", "bench_gross = [l3[k] * basket[k]", "g += p * (r if r is not None else 0.0)", "gov = drawdown_governor(capped_net_of_cost", "if any(bench_positions[a][k] > c.long_cap")),
    ("cli/portfolio/repricing.py", ("float(sharpe(build(stressed_config(basis, m)).governed_net",)),
    ("cli/alpha/a1.py", ("if t >= lookback:", "vol = statistics.stdev(window)", "BTC must have full coverage")),
    ("cli/alpha/a2.py", ("_validate_prices_by_asset(prices_by_asset)",)),
    ("cli/backtest/engine.py", ("net.append(positions[t] * asset_returns[t] - turnover * fee_rate)",)),
    ("cli/validation/metrics.py", ("def volatility(", "def max_drawdown(")),
    ("cli/benchmark/strategies.py", ("rv = statistics.stdev(returns[t - lookback : t])",)),
    ("tests/test_record44_legs.py", ("def at_stored_precision",)),
)
for path, patterns in CITES:
    for pattern in patterns:
        out = subprocess.run(["git", "grep", "-n", "-F", pattern, "--", path, *V], capture_output=True, text=True).stdout.splitlines()
        if not out:
            print(f"   MISSING {path}: {pattern}")
            continue
        for line in out[:2]:
            p, n, text = line.split(":", 2)
            i = text.find(pattern)
            print(f"   {p}:{n}: ...{text[max(0, i - 60): i + len(pattern) + 60].strip()}...")
spec37 = git("show", "93d5e8a4d:docs/specs/00037-two-sleeve-system-design.md").splitlines()
print("   93d5e8a4d:docs/specs/00037-two-sleeve-system-design.md:", {n: spec37[n - 1].strip()[:150] for n in (38, 39, 40, 41, 42, 44)})

print("9. the stored figures, every metric key and the notes, by group")
for group, ids in GROUPS.items():
    for t in ids:
        print(f"   {group} {t} n {records[t]['n_trials_in_family']} {records[t]['verdict']} seeds {records[t]['seeds']}: {json.dumps(m[t], sort_keys=True)}")
        print(f"      notes: {records[t]['notes']}")

print("10. registry identities and the drivers' clocks")
print("   17-32 max |ann_sharpe - per_period_sharpe*sqrt(365)|:", max(abs(m[t]["ann_sharpe"] - m[t]["per_period_sharpe"] * math.sqrt(365)) for t in range(17, 33)))
print("   36-39 dsr at var33 undivided (the notes' 'uncorrected run showed 0.91-0.95'):", [(t, round(deflated_sharpe_ratio(m[t]["per_period_sharpe_4h"], 27337, records[t]["n_trials_in_family"], var33), 4)) for t in range(36, 40)])
for group, ids in GROUPS.items():
    stamps = sorted(records[t]["timestamp"] for t in ids)
    print(f"   {group}: records written {stamps[0]} .. {stamps[-1]} | variants {sorted({records[t].get('variant', '-') for t in ids})}")
for label, rev in ITER.items():
    print(f"   {label} {rev} authored {git('log', '-1', '--format=%aI', rev).strip()}; killbar.py's last change at or before it: {git('log', '-1', '--format=%h %aI %s', rev, '--', 'cli/alpha/killbar.py').strip()[:90]}")

print("11. the costs: a spot column is CrossfreqSystemConfig's fee moved, its spread kept (00181 D3); the carry rate stays")
from dataclasses import replace
from cli.costs.margin import margin_carry, margin_rate
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.research.subjects_tier6 import SPOT_MAKER_FEE, SPOT_TAKER_FEE
reg = CrossfreqSystemConfig()
print("   registered fee", reg.fee_per_side, "spread", reg.spread_per_side, "cost", reg.cost_per_side)
for name, fee in (("maker", SPOT_MAKER_FEE), ("taker", SPOT_TAKER_FEE), ("registered", reg.fee_per_side)):
    c = replace(reg, fee_per_side=fee).cost_per_side
    print(f"   {name}: base {c!r} | x1.5 {1.5 * c!r} | x2 {2.0 * c!r} | half-base extra {0.5 * c!r} | spot drag factor vs 0.006 {c / reg.cost_per_side!r}")
print("   margin_rate(high):", {a: margin_rate(a, band="high") for a in ASSETS}, "| margin_carry(1.0, 24, r)/r:", margin_carry(1.0, 24, 1.0))

print("12. the frozen module: a new family's import and ** entry")
from tests.test_research_subjects_frozen import CEILING, FROZEN, _merged, _registered, _statements, _tree
tree = _tree(REPO / FROZEN)
print("   statements", len(_statements(tree)), "CEILING", CEILING, "| ** entries", _merged(tree), "| own keys", sorted(_registered(tree)))
from cli.research.subjects import SUBJECTS
print("   subjects named tier6-<id> for an id in scope:", [k for k in SUBJECTS if k.startswith("tier6-") and k[6:].isdigit() and int(k[6:]) in SCOPE])

print("13. the grids: each gap's candidates, a record's grid the product over the gaps one of its figures reads")
GAPS = {
    "A.gross": ("A", range(17, 25), ("sum_a pos*ret (= net_returns)", "book_base_returns")),
    "B.maxdd": ("B", range(25, 33), ("zero-fee", "net-of-cost")),
    "B.bench2014": ("B", range(25, 33), ("zero-fee", "net-of-cost")),
    "C.weights_A": ("C", (35,), ("net_of_cost(pos_A)", "a1_offset_mean_book")),
    "C.grid": ("C", (35,), ("BTC forward-filled", "raw, None as 0.0")),
    "C.governed": ("C", (35,), ("multiplier x capped net", "final positions recharged")),
    "C.stress": ("C", (35,), ("extra cost on the x1 book, re-governed", "rebuilt at the stressed cost")),
    "C.year": ("C", (35,), ("bar start", "bar close")),
    "D.maxdd": ("D", range(36, 40), ("net-of-cost", "zero-fee")),
    "D.year": ("D", range(36, 40), ("bar start", "bar close")),
    "D.seed_block": ("D", range(37, 40), ("30", "102")),
    "E.series": ("E", range(40, 43), ("mean of the offsets' nets", "net of the offsets' mean positions")),
    "E.sharpe": ("E", range(40, 43), ("Sharpe of the series", "mean of the offsets' Sharpes")),
    "E.year": ("E", range(40, 43), ("bar start", "bar close")),
}
sizes = {}
for t in SCOPE:
    sizes[t] = math.prod(len(c) for _, ids, c in GAPS.values() if t in ids)
for group, ids in GROUPS.items():
    print(f"   {group}: gaps {[g for g, (grp, _, _) in GAPS.items() if grp == group]} | grid per record {[(t, sizes[t]) for t in ids]}")
print("   combinations over the 24 records:", sum(sizes.values()))

print("14. the configs the builds take")
print("  ", A1Config(base="equal_risk_basket", regime="ensemble", short="confirmed_bear", target_vol=0.10))
print("  ", A2Config(lookbacks=(20, 50, 100), short="off", target_vol=0.12))
print("15. synthetic: record 35's B-sleeve net and its weights' window vol, each one formula")
from cli.portfolio.builder import CombinedSystemConfig, build_combined_system
from cli.portfolio.record43_book import asset_return_grid, btc_forward_filled, build_b_sleeve, net_of_cost
rng = random.Random(11)
walk = {a: [100.0] for a in ASSETS}
for a in ASSETS:
    for _ in range(699):
        walk[a].append(walk[a][-1] * (1 + rng.gauss(0.0005, 0.03)))
listed = {a: 0 if a in ("BTC", "LTC") else 40 * (i + 1) for i, a in enumerate(ASSETS)}
raw = {a: [None if k < listed[a] else walk[a][k] for k in range(700)] for a in ASSETS}
raw["BTC"][400] = None
raw["ETH"][450] = None
print("   the set: 700 stamps;", sum(1 for v in listed.values() if v), "late listings; None at BTC 400 and ETH 450")
positions, _ = build_b_sleeve(raw, cost_per_side=0.006)
bench = build_combined_system(raw, config=CombinedSystemConfig(spot_fee_per_side=0.006)).benchmark_net_of_cost
grids = {
    "forward-filled": asset_return_grid(btc_forward_filled(raw)),
    "raw, None as 0.0": {a: [raw[a][k + 1] / raw[a][k] - 1 if raw[a][k] is not None and raw[a][k + 1] is not None else 0.0 for k in range(699)] for a in ASSETS},
}
for name, grid in grids.items():
    net = net_of_cost(positions, grid, 699, cost_per_side=0.006)[0]
    print(f"   B sleeve, {name} grid: max |net_of_cost(positions) - benchmark_net_of_cost| {max(abs(x - y) for x, y in zip(net, bench))!r} over {len(bench)} bars")
nets = [[rng.gauss(0.0004, s) for _ in range(1000)] for s in (0.01, 0.02)]
windows = [net[k - 30 : k] for net in nets for k in range(30, 1000)]
print("   max |stdev / pstdev - sqrt(30/29)| over every 30-bar window of two sleeves:", max(abs(statistics.stdev(w) / statistics.pstdev(w) - math.sqrt(30 / 29)) for w in windows))


def inverse_vol_weights(dispersion) -> list[float]:
    out = []
    for k in range(30, 1000):
        inverse = [1 / dispersion(net[k - 30 : k]) for net in nets]
        total = sum(inverse)
        out += [x / total for x in inverse]
    return out


print("   max |weight by stdev - weight by pstdev|, sleeve_weights' normalization:", max(abs(x - y) for x, y in zip(inverse_vol_weights(statistics.stdev), inverse_vol_weights(statistics.pstdev))))
print("end", datetime.now(UTC).isoformat(timespec="seconds"))
```
```text
start 2026-12-20T01:01:15+00:00
1. HEAD 6e674d80d96bcbb90841a0739484456758d9f2b7 | registry records 69 | ledger readings 38
2. the spec each record's spec_hash names
   A 17: A1 n 17 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 18: A1 n 18 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 19: A1 n 19 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 20: A1 n 20 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 21: A1 n 21 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 22: A1 n 22 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 23: A1 n 23 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   A 24: A1 n 24 park iter-047 seeds [42] | run_ref docs/research/07.phase4-a1-cost-reality.md
   B 25: A1 n 25 park iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 26: A1 n 26 park iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 27: A1 n 27 reject iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 28: A1 n 28 reject iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 29: A1 n 29 park iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 30: A1 n 30 park iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 31: A1 n 31 reject iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   B 32: A1 n 32 reject iter-053 seeds [42] | run_ref docs/research/09.phase4-a2-results.md
   C 35: P1 n 2 reject iter-072 seeds [42] | run_ref iter-072 trial35_two_sleeve.py (scratchpad); ratified bar via a1_kill_
   D 36: A1 n 34 reject iter-074 seeds [42, 7, 1234] | run_ref iter-074 a2_4h_run.py + a2_4h_verify.py + a2_4h_seeds.py (scratchpad)
   D 37: A1 n 35 adopt iter-074 seeds [42, 7, 1234] | run_ref iter-074 a2_4h_run.py + a2_4h_verify.py + a2_4h_seeds.py (scratchpad)
   D 38: A1 n 36 adopt iter-074 seeds [42, 7, 1234] | run_ref iter-074 a2_4h_run.py + a2_4h_verify.py + a2_4h_seeds.py (scratchpad)
   D 39: A1 n 37 adopt iter-074 seeds [42, 7, 1234] | run_ref iter-074 a2_4h_run.py + a2_4h_verify.py + a2_4h_seeds.py (scratchpad)
   E 40: A1 n 38 reject iter-075 seeds [42] | run_ref iter-075 a2_cadence_run.py + a2_cadence_write.py (scratchpad)
   E 41: A1 n 39 reject iter-075 seeds [42] | run_ref iter-075 a2_cadence_run.py + a2_cadence_write.py (scratchpad)
   E 42: A1 n 40 reject iter-075 seeds [42] | run_ref iter-075 a2_cadence_run.py + a2_cadence_write.py (scratchpad)
   305f6b005cdd -> 00031-a1-alpha-book-design.md | records [17, 18, 19, 20, 21, 22, 23, 24]
   a9a216be5c62 -> 00033-a2-donchian-book-design.md | records [25, 26, 27, 28, 29, 30, 31, 32, 36, 37, 38, 39, 40, 41, 42]
   d40b6af61a59 -> 00037-two-sleeve-system-design.md at 93d5e8a4d (not at HEAD) | records [35]
3. the data: the weak digest of tests/test_legacy_dataset_pins.py:_legacy_manifest over the main checkout's ohlc-full
   1440: ba47e37e2601 cited by [17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 35, 40, 41, 42]
   240: 81dc9b44f889 cited by [36, 37, 38, 39]
   records whose dataset_hash matches neither: []
   1440: union stamps 4582, returns 4581, first 2013-09-10 00:00:00+00:00, last 2026-03-31 00:00:00+00:00; latest stamp of any asset 2026-03-31 00:00:00+00:00; any stamp on or after 2026-04-01: False
      returns by bar-start year: 2013 109, 2026 89; by bar-close year: 2013 108, 2026 90
      BTC absent at 1 union stamps after its first bar: ['2018-01-12 00:00:00+00:00']
      the first union stamp each asset holds: [('2013-09-10', 'BTC'), ('2013-09-14', 'LTC'), ('2015-08-07', 'ETH')] ...
   240: union stamps 27338, returns 27337, first 2013-09-10 20:00:00+00:00, last 2026-03-31 20:00:00+00:00; latest stamp of any asset 2026-03-31 20:00:00+00:00; any stamp on or after 2026-04-01: False
      returns by bar-start year: 2013 510, 2026 539; by bar-close year: 2013 509, 2026 540
      BTC absent at 6 union stamps after its first bar: ['2013-09-14 08:00:00+00:00', '2013-09-29 04:00:00+00:00', '2013-11-03 08:00:00+00:00', '2013-11-16 04:00:00+00:00', '2018-01-12 00:00:00+00:00', '2018-01-12 16:00:00+00:00']
      the first union stamp each asset holds: [('2013-09-10', 'BTC'), ('2013-09-14', 'LTC'), ('2015-08-07', 'ETH')] ...
4. the code each driver ran against HEAD: docstring-stripped AST, at each iteration's commit
   iter-047 (A) 3dba9360b: {'a1.py': 'same', 'a2.py': 'absent', 'killbar.py': 'DIFF', 'dsr.py': 'same', 'spa.py': 'same', 'bootstrap.py': 'same', 'metrics.py': 'same', 'strategies.py': 'same', 'engine.py': 'same', 'margin.py': 'same', 'governor.py': 'absent', 'limits.py': 'absent', 'builder.py': 'absent'}
   iter-053 (B) cb0fe0925: {'a1.py': 'same', 'a2.py': 'same', 'killbar.py': 'DIFF', 'dsr.py': 'same', 'spa.py': 'same', 'bootstrap.py': 'same', 'metrics.py': 'same', 'strategies.py': 'same', 'engine.py': 'same', 'margin.py': 'same', 'governor.py': 'absent', 'limits.py': 'absent', 'builder.py': 'absent'}
   iter-072 (C) 43159df2a: {'a1.py': 'same', 'a2.py': 'same', 'killbar.py': 'same', 'dsr.py': 'same', 'spa.py': 'same', 'bootstrap.py': 'same', 'metrics.py': 'same', 'strategies.py': 'same', 'engine.py': 'same', 'margin.py': 'same', 'governor.py': 'same', 'limits.py': 'DIFF', 'builder.py': 'same'}
   iter-074 (D) bc56cfb4e: {'a1.py': 'same', 'a2.py': 'same', 'killbar.py': 'same', 'dsr.py': 'same', 'spa.py': 'same', 'bootstrap.py': 'same', 'metrics.py': 'same', 'strategies.py': 'same', 'engine.py': 'same', 'margin.py': 'same', 'governor.py': 'same', 'limits.py': 'DIFF', 'builder.py': 'same'}
   iter-075 (E) 86d9c6aae: {'a1.py': 'same', 'a2.py': 'same', 'killbar.py': 'same', 'dsr.py': 'same', 'spa.py': 'same', 'bootstrap.py': 'same', 'metrics.py': 'same', 'strategies.py': 'same', 'engine.py': 'same', 'margin.py': 'same', 'governor.py': 'same', 'limits.py': 'DIFF', 'builder.py': 'same'}
   a1_kill_bar at 3dba9360b == at cb0fe0925: True
   a1_kill_bar at 43159df2a == HEAD: True
   net_of_cost_verdict at cb0fe0925 == HEAD: True
   limits.py apply_position_caps at 43159df2a == HEAD: True
   3dba9360b:cli/alpha/killbar.py lines: {11: 'DSR_PASS_THRESHOLD = 0.5', 14: 'def a1_kill_bar(', 65: 'sr = sharpe(book_net_returns)', 66: 'dsr = deflated_sharpe_ratio(sr, n_obs, n_trials, var_trials)', 71: 'spa = reality_check_pvalue(outperformance, mean_block=mean_block, seed=seed)', 74: 'cost_stress_sharpe = sharpe(cost_stressed_returns)', 75: 'cost_stress_pass = cost_stress_sharpe > 0', 78: 'slice_sharpes = {name: sharpe(rets) for name, rets in regime_slices.items() if len(rets) >= 2 and min(rets) != max(rets)}', 85: 'worst_slice_pass = worst_slice_sharpe > 0', 92: 'passes = dsr_pass and spa_pass and cost_stress_pass and worst_slice_pass'}
   3dba9360b:cli/alpha/killbar.py a1_kill_bar spans lines 14 to 104
   reality_check_pvalue's default n_resamples at 3dba9360b: ['def reality_check_pvalue(perf_matrix: list[list[float]], *, mean_block: float, n_resamples: int = 1000, seed: int) -> dict:', '"p_value": (1 + count) / (n_resamples + 1),']
5. BTC's coverage check at each iteration's commit, and A2's call of it
   iter-047 (A): a1.py [(229, 'raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")')] | a2.py absent
   iter-053 (B): a1.py [(229, 'raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")')] | a2.py [(128, '_validate_prices_by_asset(prices_by_asset)')]
   iter-072 (C): a1.py [(233, 'raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")')] | a2.py [(132, '_validate_prices_by_asset(prices_by_asset)')]
   iter-074 (D): a1.py [(233, 'raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")')] | a2.py [(132, '_validate_prices_by_asset(prices_by_asset)')]
   iter-075 (E): a1.py [(233, 'raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")')] | a2.py [(132, '_validate_prices_by_asset(prices_by_asset)')]
6. synthetic: a 10-asset random walk, BTC gap-free, the first position of each book
   A1 bar-0 positions: {'ADA': 0.0, 'AVAX': 0.0, 'BTC': 0.0} all zero: True | first nonzero bar: 200
   A2 bar-0 positions all zero: True | first nonzero bar: 31
   A2 max |sum pos*ret - net_returns| on the walk: 5.204170427930421e-18
7. registry figures alone
   record 17 vs 15: keys differing ['dsr', 'margin_carry_drag_pct_yr', 'mean_outperf_bps', 'net_of_cost_sharpe', 'short_band']; keys only in 17: ['margin_carry_drag_pct_yr', 'net_of_cost_sharpe', 'short_band']
   record 18 vs 16: keys differing ['dsr', 'margin_carry_drag_pct_yr', 'mean_outperf_bps', 'net_of_cost_sharpe', 'short_band']; keys only in 18: ['margin_carry_drag_pct_yr', 'net_of_cost_sharpe', 'short_band']
   A dsr, own n, var(17-24) = 5.640189755121597e-06: max |diff| 4.825e-07
   A dsr, n 24, var(17-24) = 5.640189755121597e-06: max |diff| 0.000e+00
   A dsr, own n, var(1-24) = 4.60969942511366e-05: max |diff| 1.063e-04
   A dsr, n 24, var(1-24) = 4.60969942511366e-05: max |diff| 1.102e-04
   B dsr, own n, var(25-32) = 1.3766642466114997e-05: max |diff| 3.726e-08
   B dsr, n 32, var(25-32) = 1.3766642466114997e-05: max |diff| 0.000e+00
   B dsr, own n, var(1-32) = 8.086366424178572e-05: max |diff| 2.551e-05
   B dsr, n 32, var(1-32) = 8.086366424178572e-05: max |diff| 2.551e-05
   var33 = 6 x a1_family_var_trials_4h() 7.834858015252115e-05; var32 = record34_var_trials() 8.086366424178572e-05
   D 36 dsr_corrected 0.99927 at n 34, sr the stored per_period_sharpe_4h: at stored precision {'var33/6': True, 'var32/6': False}
   D 37 dsr_corrected 0.99968 at n 35, sr the stored per_period_sharpe_4h: at stored precision {'var33/6': True, 'var32/6': False}
   D 38 dsr_corrected 0.99954 at n 36, sr the stored per_period_sharpe_4h: at stored precision {'var33/6': True, 'var32/6': False}
   D 39 dsr_corrected 0.99978 at n 37, sr the stored per_period_sharpe_4h: at stored precision {'var33/6': True, 'var32/6': False}
   E 40 dsr 0.99851 at n 38, sr ann/sqrt(365): {'var33': (0.998515, True), 'var32': (0.998412, False)}
   E 41 dsr 0.99975 at n 39, sr ann/sqrt(365): {'var33': (0.999747, True), 'var32': (0.999727, False)}
   E 42 dsr 0.99992 at n 40, sr ann/sqrt(365): {'var33': (0.999917, True), 'var32': (0.99991, False)}
   C 35 dsr 0.9999982 at n 2, sr sharpe_full/sqrt(365), var 0.0: 0.9999983
   C 35 dsr 0.9999982 at n 2, sr sharpe_full/sqrt(365), var(33, 35): 0.9999982
   A, B spa_p_value x 1001 integral: True | B net_of_cost_spa_p x 2001 integral: True
   35 spa_p_value_decisive 0.2874: k/2001 rounding to it [575] | k/1001 []
   35 spa_p_value_full 0.2779: k/2001 rounding to it [556] | k/1001 []
   35 spa_pass 0: k/2001 rounding to it [] | k/1001 []
   36 spa_p_decisive_b102 0.0655: k/2001 rounding to it [131] | k/1001 []
   36 spa_p_decisive_b30 0.062: k/2001 rounding to it [124] | k/1001 []
   36 spa_pass 0: k/2001 rounding to it [] | k/1001 []
   37 spa_p_decisive_b102 0.011: k/2001 rounding to it [22] | k/1001 [11]
   37 spa_p_decisive_b30 0.0135: k/2001 rounding to it [27] | k/1001 []
   37 spa_p_seed1234 0.0175: k/2001 rounding to it [35] | k/1001 []
   37 spa_p_seed7 0.016: k/2001 rounding to it [32] | k/1001 [16]
   37 spa_pass 1: k/2001 rounding to it [2001] | k/1001 [1001]
   38 spa_p_decisive_b102 0.04: k/2001 rounding to it [80] | k/1001 [40]
   38 spa_p_decisive_b30 0.044: k/2001 rounding to it [88] | k/1001 [44]
   38 spa_p_seed1234 0.044: k/2001 rounding to it [88] | k/1001 [44]
   38 spa_p_seed7 0.041: k/2001 rounding to it [82] | k/1001 [41]
   38 spa_pass 1: k/2001 rounding to it [2001] | k/1001 [1001]
   39 spa_p_decisive_b102 0.011: k/2001 rounding to it [22] | k/1001 [11]
   39 spa_p_decisive_b30 0.0065: k/2001 rounding to it [13] | k/1001 []
   39 spa_p_seed1234 0.01: k/2001 rounding to it [20] | k/1001 [10]
   39 spa_p_seed7 0.0095: k/2001 rounding to it [19] | k/1001 []
   39 spa_pass 1: k/2001 rounding to it [2001] | k/1001 [1001]
   40 spa_p_decisive 0.0545: k/2001 rounding to it [109] | k/1001 []
   40 spa_p_full 0.0275: k/2001 rounding to it [55] | k/1001 []
   40 spa_pass 0: k/2001 rounding to it [] | k/1001 []
   41 spa_p_decisive 0.0385: k/2001 rounding to it [77] | k/1001 []
   41 spa_p_full 0.022: k/2001 rounding to it [44] | k/1001 [22]
   41 spa_pass 1: k/2001 rounding to it [2001] | k/1001 [1001]
   42 spa_p_decisive 0.0165: k/2001 rounding to it [33] | k/1001 []
   42 spa_p_full 0.0105: k/2001 rounding to it [21] | k/1001 []
   42 spa_pass 1: k/2001 rounding to it [2001] | k/1001 [1001]
8. the lines the candidates cite, each found by git grep -n -F
   docs/research/10.phase4-decisions.md:48: ...) relax the validation to "BTC agrees where present"; (b) **forward-fill BTC's single missing union day (chosen)** — carry 2018-01-11's close to 2018-01-12 so pric...
   docs/research/10.phase4-decisions.md:49: ...ahead-free extension + TDD + review, iter-046 Task A), then cost_stressed_returns = book_base_returns − per-period turnover·fee. The honest, neither-over-nor-und...
   docs/research/10.phase4-decisions.md:50: ...s: run all 16 variants → collect their per-period Sharpes → var_trials = statistics.variance of those 16 → re-run a1_kill_bar per variant with that shared var_trial...
   docs/research/10.phase4-decisions.md:51: ...gime slices for the "worst slice not disqualifying" leg — **calendar-year slices** (the same slicing the Phase-3 exit-bar regime work used,...
   docs/research/10.phase4-decisions.md:56: ...hich raises on zero variance. The leading partial year 2013 (2013-09-10→12-31, 109 periods) sits ENTIRELY inside the 200-day gate warm-up (both sma_gat...
   docs/research/10.phase4-decisions.md:68: ...model, `cli/costs/`) on top of the 1.5×-spot-turnover cost, then re-run the kill bar's cost-stress leg. Question: does the survivor (equal_risk_basket/ensemble/co...
   docs/research/10.phase4-decisions.md:100: ...net-of-cost head-to-head vs gated-B1's net-of-cost series). Cost = per-asset net-position turnover x 1.5x Tier-1 maker (0.006) + short-leg margin carry (`margin_carry`, high band, 24h hold) — charged from the FI...
   docs/research/10.phase4-decisions.md:102: ...re-listing/gapped) asset, whose positions are exactly 0.0 — the guarantee iter-053's per-asset turnover + margin-carry cost model rests on. 827 tests....
   docs/research/10.phase4-decisions.md:106: ...ignores that 24 A-family trials were already searched; (2) **n_trials=32 (chosen)** — the A-family's total trial count after this run, the hone...
   docs/research/10.phase4-decisions.md:116: ...benchmark cannot trade. Re-running on the apples-to-apples post-gate-warmup window (k>=200): gated-B1 1.0708 vs A2 best 1.2322 — A2 still beats on POIN...
   docs/research/10.phase4-decisions.md:116: ...RUCTURALLY FLAT for its first 199 periods (and all of 2013, where A2 books +6.26 annualized Sharpe over 109 periods). Comparing on the full window hands A2 a window in which t...
   docs/research/10.phase4-decisions.md:154: ...000, seed 42; mean_block = n^(1/3) ~ 30 for ~27.5k 4h bars (the daily 17 was the same convention at n=4581). var_trials = variance of the family's recorded per-period...
   docs/research/10.phase4-decisions.md:158: ...convert the family dispersion to the trial's periodicity — var_4h = var_daily/6 (pp scales 1/sqrt(6)) — and recompute DSR standalone (other...
   docs/research/10.phase4-decisions.md:159: ...PA holds (p<0.05) at BOTH the convention block (30) and the time-matched block (102 bars = 17 days); if the time-matched block kills significance, the arm is P...
   docs/research/10.phase4-decisions.md:154: ...3/2026 stubs excluded, DSR>0.95 at the family's true count, x1.5 cost stress, n_resamples=2000, seed 42; mean_block = n^(1/3) ~ 30 for ~27.5k 4h bars (the daily 17...
   docs/research/10.phase4-decisions.md:168: ...1 decisive k>=230 — QA must reproduce), decisive_start=230, mean_block=17 (the daily convention — no cross-frequency issue this time), n_resamples=2000; DS...
   docs/research/10.phase4-decisions.md:168: ...ith var_trials in native daily units (no conversion needed; the 33 recorded per_period_sharpe rows); adopt additionally requires seed stability (7/1234) on th...
   docs/research/10.phase4-decisions.md:167: ...rm (1.3265) and gets both cadences; (10,20,40) gets weekly. Offset-AVERAGED (all C offsets), positions held between rebalances — the iter-048 method exactly....
   docs/research/10.phase4-decisions.md:78: ...+ vol-target all recompute daily). A WEEKLY-rebalanced book decides positions on each block's first day and HOLDS them for the block — faithful + look-ahead-free (block-start ≤ k...
   docs/research/10.phase4-decisions.md:172: ...the bar, no post-hoc relitigation tonight. Engagement held (drag 2.86->1.72%/yr at C=14 — the mechanism worked; the tail risk it creates is why the...
   docs/research/10.phase4-decisions.md:71: ...the drag is LARGE (4.94 %/yr at 10 % vol, 5.90 % at 12 %), halving the cost-stressed Sharpe (spot-only 0.81 → with-margin 0.40). (b) Short-band sweep: band=0.05 improves all three margins...
   docs/research/10.phase4-decisions.md:72: ...y-correct comparison the pre-registered bar does NOT make): **gated-B1 net-of-1.5×-cost Sharpe = 1.047** (zero-fee 1.244; turnover drag only 1.74 %/yr — BTC-only, l...
   docs/research/10.phase4-decisions.md:116: ...g on the apples-to-apples post-gate-warmup window (k>=200): gated-B1 1.0708 vs A2 best 1.2322 — A2 still beats on POINT ESTIMATE in every window, but the...
   docs/research/10.phase4-decisions.md:118: ...A1", n_trials_in_family 25..32, notes variant=A2-donchian): the 4 `short="on"` arms -> **reject** (decisively cost-killed); the 4 `short="off"` arms -> **par...
   docs/research/10.phase4-decisions.md:79: ...and the sub-claim "spot-only never clears 1.047" was FALSE. Re-ran OFFSET-AVERAGED (mean over all block-start phases, calendar-day cadences 7/14/30). Defensible picture: (a) WI...
   docs/research/10.phase4-decisions.md:70: ...ositions (iter-046) + cli.costs.margin_carry + a1_kill_bar; the run driver computes the margin cost. Instrument QA carried over (gated-B1=1.244, engagement). A...
   docs/research/10.phase4-decisions.md:114: ...Sharpe > 0") and **the frozen benchmark itself FAILS it** — gated-B1's 2014 per-period Sharpe is -0.1084 (annualized -2.07), and it has FIVE negative years (2014, 2...
   docs/research/07.phase4-a1-cost-reality.md:28: ...asset pays `margin_carry(|notional|, 24h, high-band rate)` = `|notional|·rate·7` (1 open + 6 four-hourly rollovers), `cli/costs/` — on top o...
   docs/research/07.phase4-a1-cost-reality.md:69: ...| vol | cadence | full net-of-cost (offset mean [min–max]) | spot-only, margin-waived (mean [min–max]) | margin drag |...
   docs/research/07.phase4-a1-cost-reality.md:67: ...(faithful + look-ahead-free) and recomputing net-of-cost — **averaged over all block-start phases** (a single phase is noisy: ±0.2–0.45 Sharpe swing from the p...
   docs/research/06.phase4-a1-results.md:27: ...- **Frozen benchmark — gated-B1**: `position = sma_gate(BTC, 200) · vol_target(BTC_returns, 10 %/yr, 30d)`, applied to BTC returns, zero-fee. Reproduced here at **Sha...
   docs/research/06.phase4-a1-results.md:7: ...- [Results (full history 2013→2026, 4581 returns, zero-fee book vs zero-fee gated-B1)](#results-full-history-2013%E2%86%922026-4581-returns-zero-...
   docs/research/06.phase4-a1-results.md:32: ...## Results (full history 2013→2026, 4581 returns, zero-fee book vs zero-fee gated-B1)<a name="results-full-history-2013%E2%86%922026-4581-returns...
   docs/research/06.phase4-a1-results.md:36: ...| base | regime | short | vol | annSharpe | maxDD | DSR | SPA_p | cost | worst-yr | +bps/day | verdict |...
   docs/research/06.phase4-a1-results.md:30: ...honest **per-asset net-position turnover** each period × **1.5× Tier-1 maker fee (0.60 %)** — not a book-level under-count. **Regime slices**: calend...
   docs/research/09.phase4-a2-results.md:36: ...| per-period Sharpe | **−0.108** | −0.076 | −0.002 | −0.081 | −0.027 |...
   docs/research/09.phase4-a2-results.md:44: ...elative (or drawdown-based, or excluding partial-year stubs like the 89-period 2026) is a change to the **pre-registered protocol** — a human P...
   docs/research/09.phase4-a2-results.md:85: ...`annSharpe` zero-fee; `netOfCostSh` = book net of 1.5× spot turnover **+ short margin carry**,...
   docs/research/09.phase4-a2-results.md:102: ...gated-B1 reproduces **both** frozen figures (zero-fee 1.2441 vs 1.244; net-of-cost 1.0471 vs 1.047). Reconstruct identity on **real** data: `max_k |Σ_a pos·re...
   docs/research/09.phase4-a2-results.md:87: ...| lookbacks | short | vol | annSharpe | maxDD | spotDrag %/yr | marginDrag %/yr | SPA_p | KILLBAR | netOfCostSh | verdict |...
   docs/specs/00033-a2-donchian-book-design.md:36: ...**Cost, charged from the first verdict**: per-asset net-position turnover × 1.5× Tier-1 maker (0.006...
   docs/research/13.phase5-decisions.md:68: ...2. Evaluation window (Decision: 1 of 3) — RATIFY k>=230 (post-warm-up under B3+vt-dynamic) as the DECISIVE window for SPA/head-to-head legs; both wind...
   docs/research/13.phase5-decisions.md:78: ...) — §12's default "inverse-vol of sleeves" instantiated as: rolling 30-bar inverse-vol on each sleeve's net-of-cost return series (consistent with every other lookback), normalized to sum 1...
   docs/research/13.phase5-decisions.md:79: ...out — more accurate than the iter-058 linear overlay), then the governor on the capped book's own noc (feedback). This is the full construction, not the overlay approximati...
   docs/research/13.phase5-decisions.md:83: ...nded: inverse-vol only when BOTH windows have positive vol; ANY degenerate window falls back to 0.5/0.5 (symmetric, matches the k<30 warm-up rule, keeps the live s...
   docs/research/13.phase5-decisions.md:80: ...ws shown), benchmark-relative worst-slice (stubs excluded), x1.5/x2 cost stress, DSR (n=2 in P1, deflation noted)....
   docs/research/13.phase5-decisions.md:80: ...opt criteria for the P1 trial (before any number): (a) QA — each sleeve reproduces its frozen figures through this driver (bench 1.2455; A1-lf 1.3798) and cap/governor engagement ev...
   docs/research/13.phase5-decisions.md:7: ...decided from the governed path through t-1 (no look-ahead); approximation: scaling a net return scales its cost component linearly (turnover scales with exposure — acceptable at daily bars)....
   docs/research/13.phase5-decisions.md:27: ...governor runs on the CAPPED book's own net-of-cost series (same linear-cost overlay approximation as iter-058, logged there)....
   docs/research/13.phase5-decisions.md:63: ...trial spend; protocol pre-set: same iter-069 construction, fees x1.5 (0.009/side) and x2 (0.012/side) applied to BOTH the book's and the bar's turnover; report Sharpes + head-to...
   docs/specs/00181-tier6-rerun-design.md:419: ...- **The spot 0.006.** Records 64's and 67's own specs split it as 0.0040 of maker fee and 0....
   docs/specs/00181-tier6-rerun-design.md:423: ...- **Rejected:** the plan's worked example, 1.5 × 0.0012 = 0.0018 (0.00375 at the taker fee, item 4). It reads the 0.006 as a...
   cli/portfolio/record43_book.py:184: ...def btc_forward_filled(prices: dict[str, list[float | None]]) -> dict[str, list[fl...
   cli/portfolio/record43_book.py:207: ...def net_of_cost(...
   cli/portfolio/record43_book.py:286: ...def a1_offset_books(daily_prices_ff: dict[str, list[float | None]]) -> list[dic...
   cli/portfolio/record43_book.py:297: ...return 0 if k < offset else offset + A1_CADENCE * ((k - offset) // A1_CADENCE)...
   cli/portfolio/record43_book.py:302: ...def a1_offset_mean_positions(offset_books: list[dict[str, list[float]]], n: int) -> dict...
   cli/portfolio/record43_book.py:307: ...def a1_offset_mean_book(...
   cli/portfolio/record43_book.py:323: ...def record34_kill_bar(...
   cli/portfolio/record43_book.py:347: ...stressed = [book[k] - statistics.mean(turnover[k] for turnover in turnovers) * stress_extra for k in range(n)]...
   cli/portfolio/record43_book.py:354: ...mean_block=17,...
   cli/portfolio/record43_book.py:393: ...def build_a2_sleeve(...
   cli/portfolio/record43_book.py:423: ...net.append(out["net_returns"][k] - turnover * cost_per_side)...
   cli/portfolio/record43_book.py:452: ...vols = [statistics.pstdev(net[k - WEIGHT_WINDOW : k]) for net in sleeve_nets]...
   cli/portfolio/record43_book.py:476: ...def stressed_ungoverned(...
   cli/portfolio/record43_book.py:483: ...`cost_stress_*` figures mean (both drivers wrote exactly this, then re-governed), and for the...
   cli/portfolio/record43_book.py:774: ...sleeve_nets = [net_of_cost(pos, h4_returns, n_4h, cost_per_side=cost_per_side)[0] for p...
   cli/portfolio/record43_book.py:792: ...cap_breach_bars = sum(1 for k in range(n_4h) if any(abs(capped[a][k] - combined[a][k]) > 1e-15 for a in...
   cli/portfolio/record43_book.py:797: ...governed_net = [multipliers[k] * ungoverned_net[k] for k in range(n_4h)]...
   cli/portfolio/record43_book.py:804: ...weight_stats = [{"min": min(w), "max": max(w), "mean": statistics.mean(w)} f...
   cli/portfolio/record43_book.py:823: ..."spot_drag_pct_yr": statistics.mean(turnover_series) * cost_per_side * PPY_4H,...
   cli/portfolio/record43_book.py:154: ...QA_BUILDER_TOLERANCE = 1e-12...
   cli/portfolio/record43_book.py:357: ...regime_slices=calendar_year_slices(book, daily_ts),...
   cli/portfolio/record43_book.py:348: ...bench = build_combined_system(daily_prices, config=combined_config).benchmark_net_of_cost...
   cli/portfolio/record43_book.py:718: ...h4_returns = asset_return_grid(h4_prices_ff)...
   cli/portfolio/record43_book.py:721: ...b_daily, b_daily_net = build_b_sleeve(daily_prices, cost_per_side=cost_per_side)...
   cli/portfolio/record43_book.py:124: ...COST_PER_SIDE = 0.006...
   cli/portfolio/record43_book.py:141: ...A2_ARMS = {...
   cli/portfolio/record43_book.py:138: ...A1_CADENCE = 7  # weekly rebalance, held across the block; the sleeve is t...
   cli/portfolio/record43_book.py:150: ...QA_BENCH_DAILY = 1.2455...
   cli/portfolio/record43_book.py:152: ...QA_BENCH_4H = (1.2128, 1.2447)  # full / decisive...
   cli/portfolio/record43_book.py:178: ...RECORD33_SHARPE = 1.3263...
   cli/portfolio/record43_book.py:435: ...def sleeve_weights(sleeve_nets: list[list[float]]) -> tuple[list[tuple[float,...
   cli/portfolio/record43_book.py:425: ...if cost_per_side == COST_PER_SIDE:...
   cli/portfolio/record43_book.py:728: ...if cost_per_side == COST_PER_SIDE:...
   cli/portfolio/record43_book.py:293: ...config = A1Config(base="equal_risk_basket", regime="ensemble", short="off", target_vol=0.12)...
   cli/portfolio/record44_legs.py:32: ...STUB_YEARS = (2013, 2026)  # partial-year slices, excluded from the worst...
   cli/portfolio/record44_legs.py:29: ...DECISIVE_START = 1380  # benchmark warm-up analog: 1200 gate + 180 vol bars...
   cli/portfolio/record44_legs.py:46: ...SPA_GRID = ((30, 7), (30, 1234), (102, 42), (102, 7), (102, 1234))...
   cli/portfolio/record44_legs.py:65: ...def benchmark_4h_net_of_cost(h4_prices: dict[str, list[float | None]], *, cost_per_side:...
   cli/portfolio/record44_legs.py:96: ...def a1_family_var_trials_4h(*, registry_path: Path = REGISTRY_PATH) -> float:...
   cli/portfolio/record44_legs.py:109: ...def calendar_year_slices(returns: list[float], h4_ts: list[datetime]) -> dict[str, l...
   cli/portfolio/record44_legs.py:116: ...year = h4_ts[k + 1].year...
   cli/portfolio/record44_legs.py:111: ...`h4_ts[k + 1]` — the end-of-move stamping the daily trials used. Spec 00038 pins neither series nor window for the...
   cli/research/subjects_b1.py:156: ...var_trials=0.0,...
   cli/research/subjects_b1.py:150: ...net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)...
   cli/research/subjects_b1.py:194: ..."spa_p_seed7": grid[(30, 7)],...
   cli/research/subjects_b1.py:201: ..."spot_drag_pct_yr": turnover_b / n * cost * PPY_4H,...
   cli/research/subjects_b1.py:199: ..."max_drawdown": max_drawdown(net_b),...
   cli/research/subjects_b1.py:501: ..."max_drawdown": max_drawdown(net_b),...
   cli/research/subjects_b1.py:170: ...# A stamp belongs to the year of its bar's start, ts[k], as the decisions log's [iter-086] fold-assignment e...
   cli/research/subjects_tier6.py:117: ...def _keywords(record_id: int, fee: float) -> dict:...
   cli/research/subjects_tier6.py:143: ...def columns(record_id: int) -> tuple[Column, ...]:...
   cli/research/subjects_tier6.py:54: ..._FIRST_UNREAD_BAR = datetime(2026, 4, 1, tzinfo=UTC)...
   cli/research/subjects.py:450: ...**TIER6_SUBJECTS,...
   tests/test_research_subjects_frozen.py:28: ...# Its top-level statements, imports and the module docstring out, at the freeze: a move out lowers it, nothing raises it....
   tests/test_portfolio_builder.py:140: ...def test_trial34_verdict_regression():...
   tests/test_research_cost_keywords.py:292: ...monkeypatch.setattr(record43_book, "build_a2_sleeve", a2_sleeve)...
   cli/portfolio/builder.py:3: ...Governed cost is pre-governor cost times the multiplier — an approximation (docs/research/13.phase5-decisions.md, i...
   cli/portfolio/builder.py:98: ...bench_gross = [l3[k] * basket[k] for k in range(n)]...
   cli/portfolio/builder.py:109: ...g += p * (r if r is not None else 0.0)...
   cli/portfolio/builder.py:113: ...gov = drawdown_governor(capped_net_of_cost, config=c.governor)...
   cli/portfolio/builder.py:118: ...if any(bench_positions[a][k] > c.long_cap or bench_positions[a][k] < -c.short_cap for a in bench_posi...
   cli/portfolio/repricing.py:156: ...float(sharpe(build(stressed_config(basis, m)).governed_net, periods_per_year=PPY_4H)) for m in STRESS_MULTIPLIERS...
   cli/alpha/a1.py:174: ...if t >= lookback:...
   cli/alpha/a1.py:181: ...vol = statistics.stdev(window)...
   cli/alpha/a1.py:208: ...raise AlphaError("BTC must have full coverage on the union calendar (no None gaps)")...
   cli/alpha/a2.py:118: ..._validate_prices_by_asset(prices_by_asset)...
   cli/backtest/engine.py:32: ...net.append(positions[t] * asset_returns[t] - turnover * fee_rate)...
   cli/validation/metrics.py:43: ...def volatility(returns: list[float], *, periods_per_year: int | None = None...
   cli/validation/metrics.py:66: ...def max_drawdown(returns: list[float]) -> float:...
   cli/benchmark/strategies.py:38: ...rv = statistics.stdev(returns[t - lookback : t])...
   tests/test_record44_legs.py:34: ...def at_stored_precision(value: float | int, stored: float | int) -> bool:...
   93d5e8a4d:docs/specs/00037-two-sleeve-system-design.md: {38: "1. Sleeve position sets on the union calendar: `pos_B_a[k]` = the benchmark sleeve's per-asset positions (`w·l3`); `pos_A_a[k]` = the A1-lf weekly **o", 39: "2. Sleeve weights `w_B[k], w_A[k]`: rolling 30-bar inverse-vol on each sleeve's net-of-cost returns through k−1, normalized; 0.5/0.5 for k < 30.", 40: '3. Combined per-asset positions `c_a[k] = w_B[k]·pos_B_a[k] + w_A[k]·pos_A_a[k]` → `apply_position_caps` (20 %/10 %).', 41: '4. **Per-asset net-of-cost on the final capped book** (turnover of `c` × 0.006/side; no shorts → no carry). Internal crossings between sleeves net out', 42: "5. `drawdown_governor` (D1 defaults) on the capped book's own net-of-cost series; final positions = multiplier × capped.", 44: '**Pre-registered adopt criteria (fixed before any number):** (a) QA — each sleeve reproduces its frozen figures through this driver; cap + governor en'}
9. the stored figures, every metric key and the notes, by group
   A 17 n 17 park seeds [42]: {"ann_sharpe": 1.3447756259287742, "cost_pass": 1, "dsr": 0.9999955003213208, "dsr_pass": 1, "margin_carry_drag_pct_yr": 4.943675541042184, "max_drawdown": 0.13938658917850066, "net_of_cost_sharpe": 0.4003082075020854, "passes": 1, "per_period_sharpe": 0.0703887733127349, "short_band": 0.0, "spa_p_value": 0.03296703296703297, "spa_pass": 1, "target_vol": 0.1, "worst_slice_pass": 1, "worst_slice_sharpe": 0.0022088025250084006}
      notes: band-sweep robustness; band=0.0 vol=0.1; passes literal bar but net-of-cost 0.400 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 18 n 18 park seeds [42]: {"ann_sharpe": 1.3608062550353255, "cost_pass": 1, "dsr": 0.999996545924542, "dsr_pass": 1, "margin_carry_drag_pct_yr": 5.903419983333478, "max_drawdown": 0.15667602681310444, "net_of_cost_sharpe": 0.41715281275039623, "passes": 1, "per_period_sharpe": 0.07122785478958889, "short_band": 0.0, "spa_p_value": 0.008991008991008992, "spa_pass": 1, "target_vol": 0.12, "worst_slice_pass": 1, "worst_slice_sharpe": 0.0053743472546772045}
      notes: band-sweep robustness; band=0.0 vol=0.12; passes literal bar but net-of-cost 0.417 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 19 n 19 park seeds [42]: {"ann_sharpe": 1.3619382150099655, "cost_pass": 1, "dsr": 0.9999966102169949, "dsr_pass": 1, "margin_carry_drag_pct_yr": 4.617318840104397, "max_drawdown": 0.1760886990441083, "net_of_cost_sharpe": 0.4440944147546386, "passes": 1, "per_period_sharpe": 0.071287104282603, "short_band": 0.03, "spa_p_value": 0.03396603396603397, "spa_pass": 1, "target_vol": 0.1, "worst_slice_pass": 1, "worst_slice_sharpe": 0.014659623789993683}
      notes: band-sweep robustness; band=0.03 vol=0.1; passes literal bar but net-of-cost 0.444 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 20 n 20 park seeds [42]: {"ann_sharpe": 1.376978496071922, "cost_pass": 1, "dsr": 0.9999973629169704, "dsr_pass": 1, "margin_carry_drag_pct_yr": 5.510597951801153, "max_drawdown": 0.20200504181166745, "net_of_cost_sharpe": 0.4606269876476543, "passes": 1, "per_period_sharpe": 0.07207434857363386, "short_band": 0.03, "spa_p_value": 0.007992007992007992, "spa_pass": 1, "target_vol": 0.12, "worst_slice_pass": 1, "worst_slice_sharpe": 0.01726072338243671}
      notes: band-sweep robustness; band=0.03 vol=0.12; passes literal bar but net-of-cost 0.461 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 21 n 21 park seeds [42]: {"ann_sharpe": 1.4170516066949308, "cost_pass": 1, "dsr": 0.9999986668618981, "dsr_pass": 1, "margin_carry_drag_pct_yr": 4.306530089528841, "max_drawdown": 0.11483276159275357, "net_of_cost_sharpe": 0.5353663871147496, "passes": 1, "per_period_sharpe": 0.07417187104890255, "short_band": 0.05, "spa_p_value": 0.017982017982017984, "spa_pass": 1, "target_vol": 0.1, "worst_slice_pass": 1, "worst_slice_sharpe": 0.016352987843901653}
      notes: band-sweep robustness; band=0.05 vol=0.1; passes literal bar but net-of-cost 0.535 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 22 n 22 park seeds [42]: {"ann_sharpe": 1.4273547693896391, "cost_pass": 1, "dsr": 0.9999988847659375, "dsr_pass": 1, "margin_carry_drag_pct_yr": 5.135412177894093, "max_drawdown": 0.14187978461965134, "net_of_cost_sharpe": 0.5486505049963389, "passes": 1, "per_period_sharpe": 0.07471116323217748, "short_band": 0.05, "spa_p_value": 0.004995004995004995, "spa_pass": 1, "target_vol": 0.12, "worst_slice_pass": 1, "worst_slice_sharpe": 0.01764676274807833}
      notes: band-sweep robustness; band=0.05 vol=0.12; passes literal bar but net-of-cost 0.549 < gated-B1 1.047 -> parked pending cost-optimized redesign
   A 23 n 23 park seeds [42]: {"ann_sharpe": 1.2946144929475394, "cost_pass": 1, "dsr": 0.9999899075732128, "dsr_pass": 1, "margin_carry_drag_pct_yr": 3.707275190659602, "max_drawdown": 0.17714279914429154, "net_of_cost_sharpe": 0.4740078277799911, "passes": 0, "per_period_sharpe": 0.06776321961407417, "short_band": 0.1, "spa_p_value": 0.04995004995004995, "spa_pass": 1, "target_vol": 0.1, "worst_slice_pass": 0, "worst_slice_sharpe": -0.010397969755401873}
      notes: band-sweep robustness; band=0.1 vol=0.1; FAILS literal bar (band over-suppresses the short, negative 2014 worst-slice) and net-of-cost 0.474 < gated-B1 1.047 -> parked
   A 24 n 24 park seeds [42]: {"ann_sharpe": 1.3167477528716416, "cost_pass": 1, "dsr": 0.9999929074926712, "dsr_pass": 1, "margin_carry_drag_pct_yr": 4.407086221693309, "max_drawdown": 0.19741264727379304, "net_of_cost_sharpe": 0.4928698201181272, "passes": 0, "per_period_sharpe": 0.0689217273869924, "short_band": 0.1, "spa_p_value": 0.00999000999000999, "spa_pass": 1, "target_vol": 0.12, "worst_slice_pass": 0, "worst_slice_sharpe": -0.011301201899526866}
      notes: band-sweep robustness; band=0.1 vol=0.12; FAILS literal bar (band over-suppresses the short, negative 2014 worst-slice) and net-of-cost 0.493 < gated-B1 1.047 -> parked
   B 25 n 25 park seeds [42]: {"ann_sharpe": 1.61128474544709, "cost_pass": 1, "dsr": 0.9999998837036457, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 40, "lb_mid": 20, "lb_min": 10, "margin_drag_pct_yr": 0.0, "max_drawdown": 0.17329119237593626, "net_of_cost_beats": 1, "net_of_cost_sharpe": 1.233393620189578, "net_of_cost_sharpe_postwarmup": 1.1844640063881382, "net_of_cost_spa_p": 0.04447776111944028, "per_period_sharpe": 0.08433849818716899, "short_on": 0, "spa_p_value": 0.004995004995004995, "spa_pass": 1, "spot_drag_pct_yr": 4.808094736963263, "target_vol": 0.1, "worst_slice_pass": 0, "worst_slice_sharpe": -0.14199061637598343}
      notes: variant=A2-donchian; lookbacks=(10, 20, 40) short=off vol=0.1; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples)
   B 26 n 26 park seeds [42]: {"ann_sharpe": 1.649111202876918, "cost_pass": 1, "dsr": 0.9999999435123001, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 40, "lb_mid": 20, "lb_min": 10, "margin_drag_pct_yr": 0.0, "max_drawdown": 0.20518521140417423, "net_of_cost_beats": 1, "net_of_cost_sharpe": 1.2868201376797137, "net_of_cost_sharpe_postwarmup": 1.2321554143666134, "net_of_cost_spa_p": 0.014492753623188406, "per_period_sharpe": 0.08631842545973022, "short_on": 0, "spa_p_value": 0.000999000999000999, "spa_pass": 1, "spot_drag_pct_yr": 5.301329997199391, "target_vol": 0.12, "worst_slice_pass": 0, "worst_slice_sharpe": -0.1629278780756194}
      notes: variant=A2-donchian; lookbacks=(10, 20, 40) short=off vol=0.12; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples)
   B 27 n 27 reject seeds [42]: {"ann_sharpe": 1.666426643350812, "cost_pass": 1, "dsr": 0.9999999596426246, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 40, "lb_mid": 20, "lb_min": 10, "margin_drag_pct_yr": 6.241312280982844, "max_drawdown": 0.14354166097961163, "net_of_cost_beats": 0, "net_of_cost_sharpe": 0.7019256919792346, "net_of_cost_sharpe_postwarmup": 0.5748922872780762, "net_of_cost_spa_p": 0.5317341329335332, "per_period_sharpe": 0.0872247570371525, "short_on": 1, "spa_p_value": 0.003996003996003996, "spa_pass": 1, "spot_drag_pct_yr": 5.920654967305521, "target_vol": 0.1, "worst_slice_pass": 0, "worst_slice_sharpe": -0.043460062618226936}
      notes: variant=A2-donchian; lookbacks=(10, 20, 40) short=on vol=0.1; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples); short margin carry 6.24%/yr collapses net-of-cost Sharpe to 0.702
   B 28 n 28 reject seeds [42]: {"ann_sharpe": 1.656393943616524, "cost_pass": 1, "dsr": 0.9999999509404492, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 40, "lb_mid": 20, "lb_min": 10, "margin_drag_pct_yr": 7.4228515532599415, "max_drawdown": 0.1687144021911755, "net_of_cost_beats": 0, "net_of_cost_sharpe": 0.6981950152928106, "net_of_cost_sharpe_postwarmup": 0.5698796792008018, "net_of_cost_spa_p": 0.36731634182908546, "per_period_sharpe": 0.08669962153224343, "short_on": 1, "spa_p_value": 0.000999000999000999, "spa_pass": 1, "spot_drag_pct_yr": 6.956021770081003, "target_vol": 0.12, "worst_slice_pass": 0, "worst_slice_sharpe": -0.04346006261822694}
      notes: variant=A2-donchian; lookbacks=(10, 20, 40) short=on vol=0.12; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples); short margin carry 7.42%/yr collapses net-of-cost Sharpe to 0.698
   B 29 n 29 park seeds [42]: {"ann_sharpe": 1.5090599939711313, "cost_pass": 1, "dsr": 0.9999992482890208, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 100, "lb_mid": 50, "lb_min": 20, "margin_drag_pct_yr": 0.0, "max_drawdown": 0.220303028219615, "net_of_cost_beats": 0, "net_of_cost_sharpe": 1.2759609950979773, "net_of_cost_sharpe_postwarmup": 1.1404729096011155, "net_of_cost_spa_p": 0.06196901549225387, "per_period_sharpe": 0.07898781014683338, "short_on": 0, "spa_p_value": 0.030969030969030968, "spa_pass": 1, "spot_drag_pct_yr": 2.6242594579952216, "target_vol": 0.1, "worst_slice_pass": 0, "worst_slice_sharpe": -0.19117534629648517}
      notes: variant=A2-donchian; lookbacks=(20, 50, 100) short=off vol=0.1; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples)
   B 30 n 30 park seeds [42]: {"ann_sharpe": 1.5485362412698223, "cost_pass": 1, "dsr": 0.99999962891693, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 100, "lb_mid": 50, "lb_min": 20, "margin_drag_pct_yr": 0.0, "max_drawdown": 0.2536003719950892, "net_of_cost_beats": 1, "net_of_cost_sharpe": 1.3265037850366979, "net_of_cost_sharpe_postwarmup": 1.191308554559061, "net_of_cost_spa_p": 0.02048975512243878, "per_period_sharpe": 0.0810540913678556, "short_on": 0, "spa_p_value": 0.011988011988011988, "spa_pass": 1, "spot_drag_pct_yr": 2.858157609355709, "target_vol": 0.12, "worst_slice_pass": 0, "worst_slice_sharpe": -0.19117534629648517}
      notes: variant=A2-donchian; lookbacks=(20, 50, 100) short=off vol=0.12; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples)
   B 31 n 31 reject seeds [42]: {"ann_sharpe": 1.5139826484612164, "cost_pass": 1, "dsr": 0.9999993109348009, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 100, "lb_mid": 50, "lb_min": 20, "margin_drag_pct_yr": 7.333779624760344, "max_drawdown": 0.23116608223088608, "net_of_cost_beats": 0, "net_of_cost_sharpe": 0.6139860613166647, "net_of_cost_sharpe_postwarmup": 0.4536253306189339, "net_of_cost_spa_p": 0.6531734132933533, "per_period_sharpe": 0.07924547365910906, "short_on": 1, "spa_p_value": 0.01898101898101898, "spa_pass": 1, "spot_drag_pct_yr": 3.980514008049045, "target_vol": 0.1, "worst_slice_pass": 0, "worst_slice_sharpe": -0.033454979306105886}
      notes: variant=A2-donchian; lookbacks=(20, 50, 100) short=on vol=0.1; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples); short margin carry 7.33%/yr collapses net-of-cost Sharpe to 0.614
   B 32 n 32 reject seeds [42]: {"ann_sharpe": 1.5039968491909415, "cost_pass": 1, "dsr": 0.9999991781560789, "dsr_pass": 1, "killbar_passes": 0, "lb_max": 100, "lb_mid": 50, "lb_min": 20, "margin_drag_pct_yr": 8.498375820395397, "max_drawdown": 0.26529156424953715, "net_of_cost_beats": 0, "net_of_cost_sharpe": 0.6228600655823302, "net_of_cost_sharpe_postwarmup": 0.4597230978436043, "net_of_cost_spa_p": 0.496751624187906, "per_period_sharpe": 0.07872279303668447, "short_on": 1, "spa_p_value": 0.003996003996003996, "spa_pass": 1, "spot_drag_pct_yr": 4.489569213864013, "target_vol": 0.12, "worst_slice_pass": 0, "worst_slice_sharpe": -0.031840911958192004}
      notes: variant=A2-donchian; lookbacks=(20, 50, 100) short=on vol=0.12; killbar worst-slice leg FAILS the frozen benchmark itself (gated-B1 2014 pp-Sharpe -0.1084) so its 0/8 is uninformative; net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup (not significant apples-to-apples); short margin carry 8.50%/yr collapses net-of-cost Sharpe to 0.623
   C 35 n 2 reject seeds [42]: {"ann_vol": 0.0853, "cap_breach_bars": 156, "cost_stress_1_5x_sharpe_ann": 1.2353, "cost_stress_2x_sharpe_ann": 1.2174, "cost_stress_pass": 1, "criterion_b_maxdd_le_15pct": 1, "criterion_c_sharpe_ge_record33": 0, "decisive_start": 230, "dsr": 0.9999982, "dsr_pass": 1, "governor_occupancy": {"0.25": 113, "0.5": 1510, "1.0": 2958}, "max_drawdown": 0.1247, "mean_w_A": 0.465, "n_resamples": 2000, "n_slices_compared": 11, "passes": 0, "record33_max_drawdown": 0.1449, "record33_sharpe_full": 1.3263, "sharpe_full": 1.3135, "sharpe_post_warmup": 1.348, "spa_p_value_decisive": 0.2874, "spa_p_value_full": 0.2779, "spa_pass": 0, "worst_slice_relative_pass": 1}
      notes: The §12 two-sleeve combination (B3+vt-dynamic + the admitted A1-lf weekly v0.12, trial 34), weight-level construction with full per-asset costing: rolling 30-bar inverse-vol sleeve weights (degenerate windows -> 0.5/0.5 — the convention decided after an instrument bug was caught pre-verdict: the driver and its diagnostic disagreed on the same book, bisected to the under-specified flat-window branch; decisions log [iter-072]), §10 cap on combined per-asset positions, governor on the capped book. REJECT per the pre-registered criteria (fixed before any number): Sharpe 1.3135 < record 33's 1.3263 (criterion c); SPA vs the frozen benchmark n.s. Honest note: NOT dominated — maxDD 12.47% < record 33's 14.49% and every other leg passes; a DD-primary reading is a separate future human decision, not tonight's pre-registration. The deployable system and the holdout look's subject remain record 33.
   D 36 n 34 reject seeds [42, 7, 1234]: {"ann_sharpe_noc": 1.2597, "ann_sharpe_noc_decisive": 1.2224, "cost_stress_pass": 1, "decisive_start": 1380, "dsr_corrected": 0.99927, "dsr_pass": 1, "max_drawdown": 0.2357, "n_resamples": 2000, "passes": 0, "per_period_sharpe_4h": 0.02692, "spa_p_decisive_b102": 0.0655, "spa_p_decisive_b30": 0.062, "spa_pass": 0, "spot_drag_pct_yr": 0.103, "worst_slice_relative_pass": 1}
      notes: REJECT on the SPA leg at both block lengths (0.0620/0.0655) — the only failing leg after the DSR units correction. A2 at its native 4h band (T0011 item 1) vs the frozen benchmark REBUILT AT 4h, time-preserving mapping (basket 180 bars/gate 1200/vt 10%yr ppy 2190; bench noc 1.2128 full / 1.2447 decisive k>=1380, maxDD 19.4%, engaged). Ratified bar; mean_block 30 (n^(1/3)); dataset_hash = the 4h (240) canonical manifest (daily manifest verified vs record 1 separately). Two instrument holds resolved pre-verdict (decisions log [iter-074]): DSR var_trials converted daily->4h units (var/6; the uncorrected run showed 0.91-0.95 on all arms — an artifact); SPA robustness pre-registered and held at the time-matched block 102 AND seeds 42/7/1234. Family K=4 reality check p=0.0145/0.0165 (blocks 30/102) — the first multiplicity-corrected family-level beat of the frozen bar in the A family.
   D 37 n 35 adopt seeds [42, 7, 1234]: {"ann_sharpe_noc": 1.3274, "ann_sharpe_noc_decisive": 1.2892, "cost_stress_pass": 1, "decisive_start": 1380, "dsr_corrected": 0.99968, "dsr_pass": 1, "max_drawdown": 0.2548, "n_resamples": 2000, "passes": 1, "per_period_sharpe_4h": 0.02836, "spa_p_decisive_b102": 0.011, "spa_p_decisive_b30": 0.0135, "spa_p_seed1234": 0.0175, "spa_p_seed7": 0.016, "spa_pass": 1, "spot_drag_pct_yr": 0.1163, "worst_slice_relative_pass": 1}
      notes: ADOPT — every ratified leg passes; SPA seed- and block-stable. A2 at its native 4h band (T0011 item 1) vs the frozen benchmark REBUILT AT 4h, time-preserving mapping (basket 180 bars/gate 1200/vt 10%yr ppy 2190; bench noc 1.2128 full / 1.2447 decisive k>=1380, maxDD 19.4%, engaged). Ratified bar; mean_block 30 (n^(1/3)); dataset_hash = the 4h (240) canonical manifest (daily manifest verified vs record 1 separately). Two instrument holds resolved pre-verdict (decisions log [iter-074]): DSR var_trials converted daily->4h units (var/6; the uncorrected run showed 0.91-0.95 on all arms — an artifact); SPA robustness pre-registered and held at the time-matched block 102 AND seeds 42/7/1234. Family K=4 reality check p=0.0145/0.0165 (blocks 30/102) — the first multiplicity-corrected family-level beat of the frozen bar in the A family.
   D 38 n 36 adopt seeds [42, 7, 1234]: {"ann_sharpe_noc": 1.3017, "ann_sharpe_noc_decisive": 1.281, "cost_stress_pass": 1, "decisive_start": 1380, "dsr_corrected": 0.99954, "dsr_pass": 1, "max_drawdown": 0.2095, "n_resamples": 2000, "passes": 1, "per_period_sharpe_4h": 0.02781, "spa_p_decisive_b102": 0.04, "spa_p_decisive_b30": 0.044, "spa_p_seed1234": 0.044, "spa_p_seed7": 0.041, "spa_pass": 1, "spot_drag_pct_yr": 0.0469, "worst_slice_relative_pass": 1}
      notes: ADOPT — narrowest SPA margin of the three (0.040-0.044 across seeds/blocks), passing at every one; the cheapest arm (spot drag 4.7%/yr). A2 at its native 4h band (T0011 item 1) vs the frozen benchmark REBUILT AT 4h, time-preserving mapping (basket 180 bars/gate 1200/vt 10%yr ppy 2190; bench noc 1.2128 full / 1.2447 decisive k>=1380, maxDD 19.4%, engaged). Ratified bar; mean_block 30 (n^(1/3)); dataset_hash = the 4h (240) canonical manifest (daily manifest verified vs record 1 separately). Two instrument holds resolved pre-verdict (decisions log [iter-074]): DSR var_trials converted daily->4h units (var/6; the uncorrected run showed 0.91-0.95 on all arms — an artifact); SPA robustness pre-registered and held at the time-matched block 102 AND seeds 42/7/1234. Family K=4 reality check p=0.0145/0.0165 (blocks 30/102) — the first multiplicity-corrected family-level beat of the frozen bar in the A family.
   D 39 n 37 adopt seeds [42, 7, 1234]: {"ann_sharpe_noc": 1.3585, "ann_sharpe_noc_decisive": 1.3317, "cost_stress_pass": 1, "decisive_start": 1380, "dsr_corrected": 0.99978, "dsr_pass": 1, "max_drawdown": 0.2412, "n_resamples": 2000, "passes": 1, "per_period_sharpe_4h": 0.02903, "spa_p_decisive_b102": 0.011, "spa_p_decisive_b30": 0.0065, "spa_p_seed1234": 0.01, "spa_p_seed7": 0.0095, "spa_pass": 1, "spot_drag_pct_yr": 0.0517, "worst_slice_relative_pass": 1}
      notes: ADOPT — the strongest arm (1.3585 full / 1.3317 decisive; p 0.0065-0.0110). A2 at its native 4h band (T0011 item 1) vs the frozen benchmark REBUILT AT 4h, time-preserving mapping (basket 180 bars/gate 1200/vt 10%yr ppy 2190; bench noc 1.2128 full / 1.2447 decisive k>=1380, maxDD 19.4%, engaged). Ratified bar; mean_block 30 (n^(1/3)); dataset_hash = the 4h (240) canonical manifest (daily manifest verified vs record 1 separately). Two instrument holds resolved pre-verdict (decisions log [iter-074]): DSR var_trials converted daily->4h units (var/6; the uncorrected run showed 0.91-0.95 on all arms — an artifact); SPA robustness pre-registered and held at the time-matched block 102 AND seeds 42/7/1234. Family K=4 reality check p=0.0145/0.0165 (blocks 30/102) — the first multiplicity-corrected family-level beat of the frozen bar in the A family.
   E 40 n 38 reject seeds [42]: {"ann_sharpe_noc": 1.2063, "ann_sharpe_noc_decisive": 1.1099, "cost_stress_pass": 1, "decisive_start": 230, "dsr": 0.99851, "dsr_pass": 1, "n_resamples": 2000, "passes": 0, "spa_p_decisive": 0.0545, "spa_p_full": 0.0275, "spa_pass": 0, "spot_drag_pct_yr": 0.0386, "worst_slice_relative_pass": 1}
      notes: REJECT on the SPA leg (decisive 0.0545); the fast grid loses its edge when held weekly (decisive 1.1099 < bench 1.2781). worst-slice relative detail: beats_benchmark_worst=True, book worst 2018=-0.0738 vs bench worst 2022=-0.0893, delta 0.0155, book smaller DD 1/11. Breakout-hold sweep (T0011 item 2, iter-048 offset-averaged method) on the daily long/flat arms under the ratified bar vs the daily frozen benchmark (QA 1.2455 reproduced); engagement held (drag reduced vs cadence-1). THE A-FAMILY BUDGET IS NOW FULLY SPENT (40/40); its survivors are the three 4h arms (trials 37-39) and A1-lf weekly v0.12 (trial 34).
   E 41 n 39 reject seeds [42]: {"ann_sharpe_noc": 1.3516, "ann_sharpe_noc_decisive": 1.2422, "cost_stress_pass": 1, "decisive_start": 230, "dsr": 0.99975, "dsr_pass": 1, "n_resamples": 2000, "passes": 0, "spa_p_decisive": 0.0385, "spa_p_full": 0.022, "spa_pass": 1, "spot_drag_pct_yr": 0.0216, "worst_slice_relative_pass": 0}
      notes: REJECT on the ratified benchmark-relative worst-slice leg (SPA/DSR/stress all pass). worst-slice relative detail: beats_benchmark_worst=False, book worst 2018=-0.1451 vs bench worst 2022=-0.0893, delta -0.0558, book smaller DD 1/11. Breakout-hold sweep (T0011 item 2, iter-048 offset-averaged method) on the daily long/flat arms under the ratified bar vs the daily frozen benchmark (QA 1.2455 reproduced); engagement held (drag reduced vs cadence-1). THE A-FAMILY BUDGET IS NOW FULLY SPENT (40/40); its survivors are the three 4h arms (trials 37-39) and A1-lf weekly v0.12 (trial 34).
   E 42 n 40 reject seeds [42]: {"ann_sharpe_noc": 1.4348, "ann_sharpe_noc_decisive": 1.3211, "cost_stress_pass": 1, "decisive_start": 230, "dsr": 0.99992, "dsr_pass": 1, "n_resamples": 2000, "passes": 0, "spa_p_decisive": 0.0165, "spa_p_full": 0.0105, "spa_pass": 1, "spot_drag_pct_yr": 0.0172, "worst_slice_relative_pass": 0}
      notes: REJECT on the ratified benchmark-relative worst-slice leg despite the project's highest recorded net-of-cost Sharpe (1.4348 full) — the bar is the bar. worst-slice relative detail: beats_benchmark_worst=False, book worst 2018=-0.1375 vs bench worst 2022=-0.0893, delta -0.0482, book smaller DD 2/11. Breakout-hold sweep (T0011 item 2, iter-048 offset-averaged method) on the daily long/flat arms under the ratified bar vs the daily frozen benchmark (QA 1.2455 reproduced); engagement held (drag reduced vs cadence-1). THE A-FAMILY BUDGET IS NOW FULLY SPENT (40/40); its survivors are the three 4h arms (trials 37-39) and A1-lf weekly v0.12 (trial 34).
10. registry identities and the drivers' clocks
   17-32 max |ann_sharpe - per_period_sharpe*sqrt(365)|: 0.0
   36-39 dsr at var33 undivided (the notes' 'uncorrected run showed 0.91-0.95'): [(36, 0.9101), (37, 0.9409), (38, 0.9271), (39, 0.9495)]
   A: records written 2026-07-09T03:14:12.769366+00:00 .. 2026-07-09T03:14:12.814309+00:00 | variants ['-']
   B: records written 2026-07-09T11:43:27.779547+00:00 .. 2026-07-09T11:43:27.827016+00:00 | variants ['-']
   C: records written 2026-07-09T22:52:11.239343+00:00 .. 2026-07-09T22:52:11.239343+00:00 | variants ['B3vtdyn+A1lf-w012+gov+cap']
   D: records written 2026-07-10T02:56:00.749777+00:00 .. 2026-07-10T02:56:00.785652+00:00 | variants ['A2-donchian-4h-20-50-100-v010', 'A2-donchian-4h-20-50-100-v012', 'A2-donchian-4h-60-120-240-v010', 'A2-donchian-4h-60-120-240-v012']
   E: records written 2026-07-10T03:16:04.979240+00:00 .. 2026-07-10T03:16:10.285476+00:00 | variants ['A2-donchian-hold-C14-20-50-100-v012', 'A2-donchian-hold-C7-10-20-40-v012', 'A2-donchian-hold-C7-20-50-100-v012']
   iter-047 (A) 3dba9360b authored 2026-07-09T05:24:45+02:00; killbar.py's last change at or before it: 37620ad74 2026-07-09T04:02:50+02:00 fix(alpha): skip zero-variance regime slices in the ki
   iter-053 (B) cb0fe0925 authored 2026-07-09T13:44:26+02:00; killbar.py's last change at or before it: 3184a18a0 2026-07-09T06:44:09+02:00 feat(alpha): add net-of-cost head-to-head verdict help
   iter-072 (C) 43159df2a authored 2026-07-10T00:55:35+02:00; killbar.py's last change at or before it: 482df3c0d 2026-07-10T00:29:09+02:00 fix(alpha): expose n_resamples on a1_kill_bar + review
   iter-074 (D) bc56cfb4e authored 2026-07-10T05:08:05+02:00; killbar.py's last change at or before it: 482df3c0d 2026-07-10T00:29:09+02:00 fix(alpha): expose n_resamples on a1_kill_bar + review
   iter-075 (E) 86d9c6aae authored 2026-07-10T05:30:42+02:00; killbar.py's last change at or before it: 482df3c0d 2026-07-10T00:29:09+02:00 fix(alpha): expose n_resamples on a1_kill_bar + review
11. the costs: a spot column is CrossfreqSystemConfig's fee moved, its spread kept (00181 D3); the carry rate stays
   registered fee 0.004 spread 0.002 cost 0.006
   maker: base 0.0031999999999999997 | x1.5 0.0048 | x2 0.0063999999999999994 | half-base extra 0.0015999999999999999 | spot drag factor vs 0.006 0.5333333333333333
   taker: base 0.0045000000000000005 | x1.5 0.006750000000000001 | x2 0.009000000000000001 | half-base extra 0.0022500000000000003 | spot drag factor vs 0.006 0.7500000000000001
   registered: base 0.006 | x1.5 0.009000000000000001 | x2 0.012 | half-base extra 0.003 | spot drag factor vs 0.006 1.0
   margin_rate(high): {'ADA': 0.0004, 'AVAX': 0.0004, 'BTC': 0.0002, 'DOGE': 0.0004, 'DOT': 0.0004, 'ETH': 0.0004, 'LINK': 0.0004, 'LTC': 0.0004, 'SOL': 0.0004, 'XRP': 0.0004} | margin_carry(1.0, 24, r)/r: 7.0
12. the frozen module: a new family's import and ** entry
   statements 22 CEILING 22 | ** entries ['B1_SUBJECTS', 'B2_SUBJECTS', 'B3_SUBJECTS', 'B4_SUBJECTS', 'P1_SUBJECTS', 'S1_SUBJECTS', 'R1_SUBJECTS', 'C3_SUBJECTS', 'TIER6_SUBJECTS'] | own keys ['c1-maker-fill-reading', 'c2-lead-lag-reading', 'engine-cost-reading']
   subjects named tier6-<id> for an id in scope: []
13. the grids: each gap's candidates, a record's grid the product over the gaps one of its figures reads
   A: gaps ['A.gross'] | grid per record [(17, 2), (18, 2), (19, 2), (20, 2), (21, 2), (22, 2), (23, 2), (24, 2)]
   B: gaps ['B.maxdd', 'B.bench2014'] | grid per record [(25, 4), (26, 4), (27, 4), (28, 4), (29, 4), (30, 4), (31, 4), (32, 4)]
   C: gaps ['C.weights_A', 'C.grid', 'C.governed', 'C.stress', 'C.year'] | grid per record [(35, 32)]
   D: gaps ['D.maxdd', 'D.year', 'D.seed_block'] | grid per record [(36, 4), (37, 8), (38, 8), (39, 8)]
   E: gaps ['E.series', 'E.sharpe', 'E.year'] | grid per record [(40, 8), (41, 8), (42, 8)]
   combinations over the 24 records: 132
14. the configs the builds take
   A1Config(base='equal_risk_basket', regime='ensemble', short='confirmed_bear', target_vol=0.1, gate_window=200, vol_lookback=30, basket_lookback=30, trend_lookbacks=(20, 60, 120), short_exposure=0.5, short_band=0.0, max_leverage=1.0, periods_per_year=365)
   A2Config(lookbacks=(20, 50, 100), short='off', target_vol=0.12, band=1.0, short_exposure=0.5, vol_lookback=30, basket_lookback=30, max_leverage=1.0, periods_per_year=365)
15. synthetic: record 35's B-sleeve net and its weights' window vol, each one formula
   the set: 700 stamps; 8 late listings; None at BTC 400 and ETH 450
   B sleeve, forward-filled grid: max |net_of_cost(positions) - benchmark_net_of_cost| 3.469446951953614e-18 over 699 bars
   B sleeve, raw, None as 0.0 grid: max |net_of_cost(positions) - benchmark_net_of_cost| 3.469446951953614e-18 over 699 bars
   max |stdev / pstdev - sqrt(30/29)| over every 30-bar window of two sleeves: 2.220446049250313e-16
   max |weight by stdev - weight by pstdev|, sleeve_weights' normalization: 2.220446049250313e-16
end 2026-12-20T01:01:18+00:00
```
What the output settles, each line read from it:
- **Every record resolves to a spec and a set.** 17–24 name spec 00031, 25–32 and 36–42 spec 00033, and 35 spec 00037 as it stood at `93d5e8a4d`, before its one-line amendment (item 2). Every `dataset_hash` is the weak digest of the main checkout's `ohlc-full`: `ba47e37e2601` (daily) for 17–32, 35 and 40–42, `81dc9b44f889` (4h) for 36–39; none matches neither (item 3). For record 35 the digest is the set's alone: its pin row in `docs/reference/legacy-dataset-pins.jsonl` reads "what trials 33 and 35's drivers read is not established".
- **No set reaches 2026-04-01.** The daily set has 4582 union stamps, 4581 returns, from 2013-09-10 00:00 to 2026-03-31 00:00; the 4h set 27338 stamps, 27337 returns, from 2013-09-10 20:00 to 2026-03-31 20:00; no asset holds a later stamp (item 3).
- **The written year counts are bar-start counts.** By bar start the daily set has 109 returns in 2013 and 89 in 2026, by bar close 108 and 90 (item 3); 10:56 writes "(2013-09-10→12-31, 109 periods)" and 09:44 "the 89-period 2026" (item 8).
- **BTC's forward fill is forced.** BTC is absent at one daily union stamp, 2018-01-12, and at six 4h stamps (item 3); at every iteration's commit A1 raises on a None in BTC, and A2 calls the same check (item 5).
- **The code the drivers ran is at HEAD but for the kill bar.** At each iteration's commit every method module the books read has the AST it has at HEAD, but `killbar.py` at iter-047 and iter-053 and `limits.py` at iter-072 to iter-075, whose `apply_position_caps` is unchanged (item 4). The bar at iter-047 and iter-053 is one function, `3dba9360b:cli/alpha/killbar.py` lines 14 to 104, its DSR leg `dsr > 0.5`; the ratified bar at iter-072 equals HEAD's, and `net_of_cost_verdict` at iter-053 equals HEAD's (item 4). Each record was written after its commit's last change to `killbar.py` (item 10).
- **Every book starts flat.** On the synthetic walk the A1 and A2 books hold no position at bar 0, A1 none before bar 200 and A2 none before bar 31 (item 6), so a turnover counted from flat charges bar 0 nothing and the start convention is no gap.
- **17 and 18 are 15 and 16 with the carry.** They hold every key 15 and 16 hold, bit for bit, but `dsr`, and add `margin_carry_drag_pct_yr`, `net_of_cost_sharpe` and `short_band` (item 7).
- **The DSR conventions come from registry figures alone** (items 7 and 10): 17–24 at n 24 with the variance of their eight per-period Sharpes, 5.640189755121597e-06, max difference 0.000e+00, each record's own count off by up to 4.825e-07; 25–32 at n 32 with 1.3766642466114997e-05, exact; 36–39 at their own counts with `var33/6`, `var33` = 7.834858015252115e-05, and not with `var32/6`; 40–42 with `var33`, not `var32`; 35 at n 2 gives the stored 0.9999982 with the variance of records 33's and 35's per-period Sharpes and 0.9999983 with 0.0. In 17–32 `ann_sharpe` is `per_period_sharpe` × √365 to 0.0. The notes' "uncorrected run showed 0.91-0.95" is 36–39's DSR at `var33` undivided: 0.9101, 0.9409, 0.9271, 0.9495.
- **The p-values sit on their resample lattices.** Every `spa_p_value` of 17–32 is k/1001 and every `net_of_cost_spa_p` of 25–32 k/2001; every p-value of 35–42 rounds from exactly one k/2001 (item 7).
- **The Tier 6 costs** (item 11): a spot column is 0.0031999999999999997 at the maker fee and 0.0045000000000000005 at the taker fee, the registered fee 0.004 moved and the spread 0.002 kept; ×1.5 is 0.0048 \| 0.006750000000000001, ×2 0.0063999999999999994 \| 0.009000000000000001, half the base 0.0015999999999999999 \| 0.0022500000000000003; a spot drag scales by 0.5333333333333333 \| 0.7500000000000001. The carry is `margin_rate(asset, band="high")` × 7 for a 24 h hold.
- **The frozen module takes a new family without a raised guard.** It holds 22 statements at its `CEILING` 22, merges nine families by `**` entries, and no `tier6-<id>` subject exists for an id in scope (item 12).
- **The grids** (item 13): 2 per record in group A, 4 in B, 32 for 35 over the five gaps item 13 lists for it, 4 for 36 and 8 for 37–39, 8 in E; 132 combinations over the 24 records. Two of item 13's gaps, `C.weights_A` and `E.series`, are one formula each (D2's pruned list), so record 35's other four give 16 and each E record's grid is 4. D5's fifth gap, `C.stress_final`, which item 13 does not list, splits 4 of record 35's 16 in two, so its grid is 20 and the total 108.
- **Two of record 35's conventions are one formula each** (item 15). On a synthetic ten-asset set with 8 late listings and a None in BTC and in ETH, `net_of_cost` of the B sleeve's positions differs from the builder's `benchmark_net_of_cost` by at most 3.469446951953614e-18 on either grid. Over every 30-bar window the sample stdev is the population stdev × √(30/29) to 2.220446049250313e-16, and the inverse-vol weights the two give differ by at most 2.220446049250313e-16.
## Operating model
One machine, `zcrypto-ops`, and one session at a time. The plan's dispatched tasks run in the branch's worktree on synthetic series alone. The controller's runs read real data in the branch's worktree at a clean commit, through a plain symlink `data/ohlc-full` to the main checkout's set, which the code only reads, unlinked before the worktree goes and the main checkout's `data/` listing read after; no other set is linked, and `data/ohlc-holdout-*` never. Before the hash they are the proof of D10's moves alone, which reads only figures already registered and pinned. After the hash, in this order: the control script (D9), which first checks each interval's weak digest against the records' `dataset_hash` and refuses a mismatch, then builds every combination of every grid at the registered cost and prints, for each record and combination, each tested figure, its stored value and whether it matches at D2's precision, then each record's outcome; one commit that writes the matched combinations into the subjects module as a literal pasted from that output; the data-gated pin test of D9 at that commit; and the readings. Shared state, one writer: `docs/reference/reading-ledger.jsonl`, appended by `zcrypto research eval --reading` alone, once per read record, in record order, each line's `prev_hash` the line before's `record_hash`, so the readings are one chain from the ledger's next id (it holds 38 lines, item 1). A reading's unit is that one line, identified by its `reading_id` and `record_hash`; its subject `tier6-<id>` names the record it reads, its invocation the set and interval, its `commit` the tree, and its metrics, beside its figures, each gap's candidate number. Nothing is written to the registry. A process the controller starts is stopped before its step ends, by its PID.
## D1 — the scope: 24 records in five groups, one rebuild a group
Decides: records 17–32 and 35–42, a closed list, in five groups. A group's records share one construction and differ only in their configuration keys, so a group has one list of gaps and candidates, and each record's grid is the product over the gaps one of its tested figures reads (D2), record 35's but for `C.stress_final`, which enters only at `C.governed`'s (2) and `C.stress`'s (1) (D5). The table is the plan's fixture, one row a group; every row's set is `ohlc-full` and its registered cost 0.006 a side (D8).
| group | records | iteration, commit | spec | interval | book |
|---|---|---|---|---|---|
| A | 17–24 | iter-047, `3dba9360b` | 00031 | daily | A1 `equal_risk_basket` / `ensemble` / `confirmed_bear` at short band 0.0, 0.03, 0.05, 0.10 × target vol 0.10, 0.12, with short carry |
| B | 25–32 | iter-053, `cb0fe0925` | 00033 | daily | A2 Donchian (10,20,40) or (20,50,100) × short off or on × target vol 0.10 or 0.12, with short carry |
| C | 35 | iter-072, `43159df2a` | 00037 at `93d5e8a4d` | daily | two sleeves, record 33's benchmark sleeve and record 34's A1-lf weekly v0.12, combined, capped and governed |
| D | 36–39 | iter-074, `bc56cfb4e` | 00033 | 4h | A2 (20,50,100) or (60,120,240) × target vol 0.10 or 0.12, long/flat |
| E | 40–42 | iter-075, `86d9c6aae` | 00033 | daily | A2 long/flat held at cadence 7 or 14, averaged over the offsets |
- **Records 15 and 16 get no reading**, for 00181 D2's reason for 1–16: their returns, SPA and DSR carry no fee and their cost check passes at the higher cost. They are 17's and 18's configurations at short band 0.0 without the carry (item 7), so 17's and 18's readings read those books at Tier 6.
- **Rejected:** one rebuild a record. A convention a group shares would be argued eight times and could fall differently a record, so one record's match would not be its group's.
- **Rejected:** leaving record 35 out for its grid of 20. The owner said "Up to all 24", and the grid is the tree's, not a choice.
## D2 — the rule, the figures it tests, and their precision
Decides:
- **The rule, as the owner gave it.** Every combination in a record's grid is built at the registered cost and its tested figures compared with the stored ones at the precision below. Exactly one combination reproduces every tested figure: the record is read at Tier 6 through that combination. Two or more do: each of them is also built at Tier 6; if they give the same value for every figure the reading stores at Tier 6, the record is read and its reading names every matching combination, and if any figure parts, the record is unread, recorded as ambiguous, the matching combinations named (the owner's ruling on ties). None does: the record is unread, recorded as an instrument finding, with each combination's missed figures and their values.
- **A candidate is a formula.** Two evaluation orders of one formula are one candidate: `Σ_a pos·ret` and a book's `net_returns` differ by 1.4e-17 on the real daily set (09:102) and by 5.204170427930421e-18 on the walk (item 6). A candidate is listed only with a citation in the tree, `path:line` from item 8 or `<sha>:path`.
- **A combination** takes one candidate from each gap of its group, and a record's grid holds only the gaps one of its tested figures reads.
- **The tested figures** are every metric key of the record and every figure its notes state about its own book or its benchmark at the registered cost; D3 to D7 list them, and item 9 prints every key and every note. A notes figure computed over several records of a group, group B's K=8 family SPA and group D's K=4 reality check, is not tested: it is recomputed at both columns by a method the plan names with its citation, and D12's second entry reports it with whether it matches its stored value at 0.006; a miss leaves no record unread (the owner's ruling on family figures).
- **Precision.** A float stored with 12 or more decimals, as 17–32 store their computed figures, matches within an absolute 1e-12, `QA_BUILDER_TOLERANCE` (`cli/portfolio/record43_book.py:154`), the tree's tolerance for a rebuilt series; a p-value among them matches exactly, being one plus a count over its resamples plus one. A float stored with fewer decimals, as 35–42 store every float, matches by `at_stored_precision` (`tests/test_record44_legs.py:34`): rounded to the larger of 4 and its stored decimals, equal. An int, a 0/1 flag, a count and a dict of counts match exactly. A notes figure matches at its own written decimals in its own unit ("maxDD 19.4%" is 0.194 at three decimals of a fraction, "6.24%/yr" is 6.24 at two decimals of a percent), and a written range "a-b" holds when each value it covers rounds into it.
- **Fixed by the hash.** The gaps, candidates and grids of D3 to D7 are fixed by this spec's sha256. A candidate found after the hash is a new spec and new readings, never an edit.
- **Pruned before the run** only by the tree or by registry figures: the A group's drawdown series and year stamp (D3), the B group's year stamp (D4), record 35's DSR variance 0.0 (D5), record 35's B-sleeve net and window vol (D5, item 15), and every group's DSR count and variance (items 7 and 10), each in the basis; and record 35's A-sleeve net (D5) and group E's book (D7), by the tree. Each of those two is the mean of held offsets' nets or the net of their mean positions, one formula: under D7's hold, the rule of record 34's seven offsets too (`cli/portfolio/record43_book.py:297`), every offset enters bar 0's position and after bar 0 one offset moves at a bar, so the offsets' mean turnover is the mean positions' turnover bar for bar, and the gross is linear in the positions.
- **Rejected:** a float of 17–32 at its stored precision, bit equality. Its 16 or 17 digits record one floating-point evaluation order of a driver no commit holds; every candidate, a formula, would miss for a reason that is no formula's, and all 16 records would be instrument findings by construction.
- **Rejected:** a loose tolerance such as `QA_SHARPE_TOLERANCE` 0.005: wide enough to pass two candidates the stored digits tell apart, which is the ambiguity the owner's rule exists to catch.
## D3 — group A, records 17–24 (iter-047): one gap, grid 2
The book is `a1_book_returns(prices_ff, prices_ff["BTC"], config=A1Config(base="equal_risk_basket", regime="ensemble", short="confirmed_bear", target_vol=…, short_band=…))`, each record's stored `target_vol` and `short_band` (10:68 names the configuration; item 14 the defaults), on the daily set's 4581 returns.
Decides, one candidate each:
- **The fill.** BTC forward-filled over 2018-01-12 (10:48); every other asset's absent bar contributes nothing.
- **The zero-fee figures** `ann_sharpe`, `per_period_sharpe`, `max_drawdown`, `dsr`, `spa_p_value`, `worst_slice_sharpe` and their flags are the zero-fee book's. Records 17 and 18 hold 15's and 16's values bit for bit (item 7), and iter-046's results table is "zero-fee book vs zero-fee gated-B1", maximum drawdown among its columns (06:32, 06:36).
- **The bar** is `3dba9360b:cli/alpha/killbar.py`'s `a1_kill_bar` (lines 14 to 104): `dsr > 0.5`, SPA p < 0.05 at `reality_check_pvalue`'s default 1000 resamples (every `spa_p_value` is k/1001, item 7), the cost leg `sharpe(cost_stressed_returns) > 0`, the absolute worst slice with a zero-variance slice skipped (item 4); `mean_block` 17 (10:154, "the daily 17 was the same convention at n=4581"); seed 42, each record's `seeds`. Its SPA benchmark is gated-B1 at zero fee (06:27, 06:32), built as D11 writes.
- **The DSR** at `n_trials` 24 with `var_trials` the variance of 17–24's `per_period_sharpe` (item 7).
- **The slices** are calendar years by bar start, the stub years kept: 10:56's 109 periods in 2013 is the bar-start count (item 3).
- **The cost** per period is the per-asset turnover from flat × 0.006 (06:30, 10:68), plus the carry: for each asset whose position is negative, `|position| · margin_rate(asset, band="high") · 7` (10:68, 07:28; item 11).
- **The cost leg reads the net of that cost**, 10:68's "re-run the kill bar's cost-stress leg", and `net_of_cost_sharpe` is that net's Sharpe × √365 (10:71: "halving the cost-stressed Sharpe (spot-only 0.81 → with-margin 0.40)", record 17's notes figure 0.400).
- **`margin_carry_drag_pct_yr`** is 100 × 365 × the mean carry per period.
The gap `A.gross`, the gross the cost is charged against:
- (1) `Σ_a pos_a·ret_a`, one formula with `a1_book_returns`' `net_returns` (10:102; 09:102; `cli/backtest/engine.py:32`);
- (2) `book_base_returns`, the book before its vol target, as 10:49 writes it: "cost_stressed_returns = book_base_returns − per-period turnover·fee".
It is read by `net_of_cost_sharpe`, `cost_pass`, `passes` and the notes' net-of-cost figure. Grid 2 a record.
Tested: the 15 keys of item 9 and two notes figures at three decimals, the record's "net-of-cost" (0.400, 0.417, 0.444, 0.461, 0.535, 0.549, 0.474, 0.493 for 17 to 24) and "gated-B1 1.047", gated-B1's net Sharpe at 0.006.
Rejected: a gap for the drawdown series or the year stamp. Records 15 and 16 fix the first and 10:56's count fixes the second, from the tree alone.
## D4 — group B, records 25–32 (iter-053): two gaps, grid 4
The book is `a2_book_returns(prices_ff, config=A2Config(lookbacks=(lb_min, lb_mid, lb_max), short="on" if short_on else "off", target_vol=target_vol))`, each record's stored keys at the daily defaults (item 14).
Decides, one candidate each:
- **The fill**, as group A's; A2 refuses a None in BTC (item 5).
- **The literal bar** is group A's function, identical at `cb0fe0925` (item 4), 00033's "pre-registered legs, unchanged", on the zero-fee book against zero-fee gated-B1: `ann_sharpe` is `per_period_sharpe` × √365 (item 10) and `dsr` reproduces from `per_period_sharpe` (item 7), so the bar's book is the zero-fee book. It gives `killbar_passes`, `dsr`, `dsr_pass`, `spa_p_value` (k/1001), `spa_pass`, `worst_slice_sharpe`, `worst_slice_pass` and, on the net of cost, `cost_pass`; `mean_block` 17, seed 42.
- **The DSR** at n 32 with the variance of 25–32's `per_period_sharpe` (10:106; item 7).
- **The slices** by bar start, the stubs kept: 09:44's "89-period 2026" and 10:116's "109 periods" are bar-start counts (item 3).
- **The cost**, turnover × 0.006 plus the carry (00033:36; 10:100).
- **The head-to-head** is `net_of_cost_verdict` (iter-053's equals HEAD's, item 4) of the net against gated-B1's net at 0.006, `mean_block` 17, seed 42, its default 2000 resamples (`net_of_cost_spa_p` is k/2001, item 7), giving `net_of_cost_spa_p` and `net_of_cost_beats`; `net_of_cost_sharpe` is the net's Sharpe × √365 and `net_of_cost_sharpe_postwarmup` the same over k ≥ 200 (10:116).
- **The drags are percents:** `spot_drag_pct_yr` = 100 × 365 × 0.006 × the mean turnover, `margin_drag_pct_yr` = 100 × 365 × the mean carry (09:87's `spotDrag %/yr` and `marginDrag %/yr`; 10:172 sets record 30's 2.86 %/yr beside record 42's stored fraction 0.0172).
The gaps:
- `B.maxdd`, the series of `max_drawdown`: (1) the zero-fee book, as group A's (06:36); (2) the net of cost, since 09's table marks only `annSharpe` "zero-fee" (09:85).
- `B.bench2014`, the series of the notes' "gated-B1 2014 pp-Sharpe -0.1084" (also 09:36 and 10:114): (1) gated-B1 at zero fee, the literal bar's benchmark; (2) gated-B1 net of 0.006.
Grid 4 a record.
Tested: the 22 keys of item 9; the notes' -0.1084 at four decimals; and for 27, 28, 31 and 32 their "short margin carry" (6.24, 7.42, 7.33, 8.50 %/yr) and "net-of-cost Sharpe to" (0.702, 0.698, 0.614, 0.623).
## D5 — group C, record 35 (iter-072): five gaps, grid 20
The construction is 00037's five steps at `93d5e8a4d` (lines 38 to 42, item 8) and 13:78–79.
Decides, one candidate each:
- **The B sleeve's positions** are record 33's benchmark positions `w·l3` from the raw prices, `build_combined_system`'s (00037:38; record 43's B sleeve and record 34's benchmark take the raw prices, `cli/portfolio/record43_book.py:721`, `:348`).
- **The A sleeve's positions** are the mean of record 34's seven held offsets, `a1_offset_books` then `a1_offset_mean_positions` (00037:38; `cli/portfolio/record43_book.py:286`, `:302`), on BTC forward-filled.
- **The weights** read the trailing 30 bars through k−1 and normalize the inverse vols; they are equal for k < 30 and whenever either window has no variance (00037:39; 13:78; 13:83). A window's vol is `statistics.pstdev`, as record 43's sleeve weights take it (`cli/portfolio/record43_book.py:452`). The books' own `statistics.stdev` (`cli/alpha/a1.py:181`, `cli/benchmark/strategies.py:38`) is it × √(30/29) in every window alike, a factor the normalization cancels, so the two are one formula (item 15).
- **The A sleeve's net**, which the weights read, is `net_of_cost` of the sleeve's positions on the grid `C.grid` names (00037:38–39; record 43's weights, `cli/portfolio/record43_book.py:774`). Record 34's registered book, the mean of the seven offsets' nets (`cli/portfolio/record43_book.py:307`), the figure 13:80's QA has each sleeve reproduce "through this driver", is the same formula (D2's pruned list).
- **The B sleeve's net** is the builder's `benchmark_net_of_cost` at the cost (`cli/portfolio/builder.py:98`). Its gross `l3[k] × basket[k]` is the B positions' `Σ_a pos_a·ret_a` in another order, so `net_of_cost` of those positions, on either grid of `C.grid`, is the same formula (item 15).
- **The combined positions** are capped at 20 % long and 10 % short (00037:40, `CombinedSystemConfig`'s caps); no position is short, so there is no carry (00037:41).
- **The governor** is `drawdown_governor` at its defaults on the capped book's own net (00037:42).
- **`cap_breach_bars`** counts the bars where a combined position exceeds its cap, one set whether counted as `cli/portfolio/builder.py:118` counts or as `cli/portfolio/record43_book.py:792` does; **`governor_occupancy`** counts the bars at each multiplier; **`mean_w_A`** is the mean over every bar (`cli/portfolio/record43_book.py:804`).
- **`sharpe_full`** is the final book's Sharpe × √365, **`sharpe_post_warmup`** the same over k ≥ 230 (13:68), **`ann_vol`** `volatility` at 365 (`cli/validation/metrics.py:43`), **`max_drawdown`** the final book's.
- **The bar** is the ratified `a1_kill_bar` (iter-072's equals HEAD's, item 4) against record 33's benchmark net (its QA figure 1.2455, `cli/portfolio/record43_book.py:150`): `mean_block` 17 (`cli/portfolio/record43_book.py:354`; 10:168), seed 42, decisive start 230, 2000 resamples (each p-value one k/2001, item 7), stub years dropped (13:80), the benchmark-relative worst slice; `cost_stress_pass` reads the ×1.5 series.
- **The DSR** at n 2 (13:80) with `var_trials` the variance of P1's two registered per-period Sharpes, records 33 and 35: from the stored figures it gives the stored 0.9999982. The tree's other candidate, `var_trials=0.0` (`cli/research/subjects_b1.py:156`), gives 0.9999983 (item 7) and is not in the grid.
- **The criteria** (00037:44): `criterion_b_maxdd_le_15pct` is `max_drawdown` ≤ 0.15, `criterion_c_sharpe_ge_record33` is `sharpe_full` ≥ 1.3263 (`RECORD33_SHARPE`, `cli/portfolio/record43_book.py:178`), and `passes` both; `record33_sharpe_full` and `record33_max_drawdown` are record 33's constants.
The gaps:
- `C.grid`, the per-asset returns every `net_of_cost` of the build reads: (1) BTC forward-filled, an absent bar 0.0, `asset_return_grid` of the filled prices as record 43 builds its daily and 4h grids (`cli/portfolio/record43_book.py:717`, `:718`); (2) the raw prices, None as 0.0 (`cli/portfolio/builder.py:109`).
- `C.governed`, the final book's net: (1) the multiplier × the capped book's net (`cli/portfolio/builder.py:113`, `cli/portfolio/record43_book.py:797`), which 13:7 and 13:27 call the linear-cost approximation; (2) the final positions, the multiplier × the capped positions (00037:42), charged their own turnover, the cost that approximation stands for.
- `C.stress`, the ×1.5 and ×2 rungs: (1) the capped book's ×1 net less the capped positions' turnover × the extra cost, its positions, weights and caps not rebuilt, governed again by `drawdown_governor` (`cli/portfolio/record43_book.py:476`, `:483`), the rung's final book by `C.stress_final`; (2) the whole book rebuilt at the stressed cost, its weights and governor with it, its final book by `C.governed` (`cli/portfolio/repricing.py:156`; 13:63, "fees x1.5 (0.009/side) and x2 (0.012/side) applied to BOTH").
- `C.stress_final`, the final book at a rung of `C.stress`'s (1), from the multipliers that rung's governor gives: (1) `C.governed`'s candidate on the stressed book, at its (1) those multipliers × the stressed net and at its (2) those multipliers × the capped positions, charged their own turnover at the rung's cost (00037:42, as `C.governed`'s (2) reads it); (2) those multipliers × the stressed net at either `C.governed`, record 43's stressed book (`23df40db7:cli/portfolio/record43_book.py`'s `stressed_governed_net`, lines 492 to 505; `:483`, "both drivers wrote exactly this, then re-governed"), whose stress axis holds the ungoverned net, its turnover and the day index and no position (line 831). At `C.governed`'s (1) the two are one formula, and at `C.stress`'s (2) no figure reads the gap, so each of those combinations takes (1) alone (D2): the gap splits only the 4 combinations at `C.governed`'s (2) and `C.stress`'s (1). The final book's own stressed net governed again is no candidate: the governor reads the capped book's own net (00037:42; 13:27), and record 43's stress the ×1 book's ungoverned one (`stressed_ungoverned`, `cli/portfolio/record43_book.py:476`).
- `C.year`, a bar's year: (1) its start (10:56 and 09:44 for the daily trials before it; `cli/research/subjects_b1.py:170`, the rule of B1's from-2016 cut, whose year slices go by close, `:160`); (2) its close (`cli/portfolio/record44_legs.py:116`, which record 34's pin slices through, `cli/portfolio/record43_book.py:357`).
Grid 20: the 16 of the other four gaps, the 4 at `C.governed`'s (2) and `C.stress`'s (1) each twice.
Tested: the 24 keys of item 9, `governor_occupancy`'s three counts among them; its notes repeat keys (1.3135, 1.3263, 12.47 %, 14.49 %), tested at their own decimals. `C.year` is read by `n_slices_compared` and `worst_slice_relative_pass` alone (D2's ruling on ties).
## D6 — group D, records 36–39 (iter-074): three gaps, grid 8, record 36's 4
The book is a 4h arm, `A2Config(lookbacks, short="off", target_vol, vol_lookback=180, basket_lookback=180, periods_per_year=2190)`, `build_a2_sleeve`'s configuration (`cli/portfolio/record43_book.py:393`), whose `A2_ARMS` (`:141`) are 37–39; record 36's arm is its variant's, (20,50,100) at 0.10 (item 10).
Decides, one candidate each:
- **The fill**: BTC forward-filled at its six absent 4h stamps (item 3).
- **The arm's net** is `net_returns` − turnover × 0.006 (`cli/portfolio/record43_book.py:423`); long/flat, no carry.
- **The benchmark** is `benchmark_4h_net_of_cost` (`cli/portfolio/record44_legs.py:65`), its QA figures 1.2128 and 1.2447 (`cli/portfolio/record43_book.py:152`).
- **The bar** is the ratified `a1_kill_bar`, `mean_block` 30, seed 42, decisive start 1380 (`cli/portfolio/record44_legs.py:29`), 2000 resamples, the stub years dropped (`cli/portfolio/record44_legs.py:32`; 10:154); its ×1.5 series is the arm net at 1.5 × the cost (10:154; `cli/research/subjects_b1.py:150`).
- **`dsr_corrected`** deflates at the record's own count with `var33/6` (10:158; item 7).
- **`spa_p_decisive_b30`** is the bar's decisive p; **`spa_p_decisive_b102`** the decisive outperformance at block 102, seed 42 (10:159; `cli/portfolio/record44_legs.py:46`).
- **`ann_sharpe_noc`**, **`ann_sharpe_noc_decisive`** (k ≥ 1380) and **`per_period_sharpe_4h`** read the arm's net; **`spot_drag_pct_yr`** is 0.006 × 2190 × the mean turnover, a fraction (`cli/research/subjects_b1.py:201`; record 38's notes "spot drag 4.7%/yr" beside its stored 0.0469).
The gaps:
- `D.maxdd`: (1) the arm's net (`cli/research/subjects_b1.py:199`, B1's later build of these same keys); (2) the zero-fee book (06:36, the A family's drawdown column before the ratified bar).
- `D.year`: (1) the bar's start (`cli/research/subjects_b1.py:170`, the rule of B1's from-2016 cut, whose year slices go by close, `:160`); (2) its close (`cli/portfolio/record44_legs.py:116`).
- `D.seed_block`, the block of `spa_p_seed7` and `spa_p_seed1234` on the decisive window: (1) 30 (`cli/research/subjects_b1.py:194`, B1's build of the same keys); (2) 102 (`cli/portfolio/record44_legs.py:46` holds (102, 7) and (102, 1234)). Record 36 stores neither key, so the gap is not in its grid.
Grid 4 for 36, 8 for 37–39.
Tested: the keys of item 9; the notes' benchmark "1.2128 full / 1.2447 decisive" at four decimals and "maxDD 19.4%" at three; "the uncorrected run showed 0.91-0.95", each arm's DSR at `var33` undivided, at two decimals; 36's "0.0620/0.0655", 38's "0.040-0.044" and "4.7%/yr", 39's "1.3585 full / 1.3317 decisive" and "0.0065-0.0110". `D.year` is read by `worst_slice_relative_pass` alone, 1 in all four (D2's ruling on ties).
## D7 — group E, records 40–42 (iter-075): two gaps, grid 4
The book is a daily arm, `A2Config(lookbacks, short="off", target_vol=0.12)` at the daily defaults (item 14), held at cadence C: 40 (10,20,40) at 7, 41 (20,50,100) at 7, 42 (20,50,100) at 14 (item 10; 10:167).
Decides, one candidate each:
- **The fill**, as group A's.
- **The hold**: offset o in 0 … C−1 rebalances at o, o+C, …, and a bar before o holds bar 0's position (`cli/portfolio/record43_book.py:297`; 10:78), over every offset (10:167, "all C offsets").
- **The book** every series figure reads is the mean of the offsets' nets (`cli/portfolio/record43_book.py:307`, record 34's registered book). The net of the offsets' mean positions (`cli/portfolio/record43_book.py:302`; 13:79's sleeve) is the same formula (D2's pruned list).
- **The cost** is 0.006 on the per-asset turnover from flat; long/flat, no carry.
- **The benchmark** is record 33's benchmark net from the raw daily prices (`cli/portfolio/record43_book.py:348`), its QA figure 1.2455 (10:168).
- **The bar** is the ratified `a1_kill_bar`, `mean_block` 17, decisive start 230, 2000 resamples (10:168), seed 42, each record's `seeds`, the stub years dropped as the ratified bar drops them (10:154; 13:80); its ×1.5 series is the book at 1.5 × the cost, for the offsets' mean net the form of `cli/portfolio/record43_book.py:347` at an extra 0.003.
- **The DSR** at n 38, 39, 40 with `var33`, the variance of the 33 recorded `per_period_sharpe` rows (10:168; item 7).
- **`spot_drag_pct_yr`** is 0.006 × 365 × the mean turnover, a fraction (10:172: record 42's 1.72 %/yr is its stored 0.0172).
The gaps:
- `E.sharpe`, `ann_sharpe_noc` and `ann_sharpe_noc_decisive`: (1) the Sharpe of the book; (2) the mean of the C offsets' own Sharpes, iter-048's "offset mean" with its min–max (07:67, 07:69; 10:79), which 10:167 names: "the iter-048 method exactly".
- `E.year`: (1) the bar's start; (2) its close.
Grid 4 a record.
Tested: the 13 keys of item 9 and the notes' figures: the benchmark's decisive 1.2781 and full 1.2455; the book's worst year and its Sharpe (2018: -0.0738, -0.1451, -0.1375), the benchmark's worst year and its Sharpe (2022: -0.0893), their delta (0.0155, -0.0558, -0.0482) and the slices where the book's drawdown is smaller (1/11, 1/11, 2/11), the worst-slice detail `benchmark_relative_worst_slice` returns; and the repeated keys.
- **Not read: the seed-stability leg.** 10:168's adopt "additionally requires seed stability (7/1234) on the decisive SPA"; no E record stores it, and a figure with no stored value has no control (00181 D8's rule). Each E reading reports the bar's four legs and says the fifth was not read.
## D8 — the cost: the fee moves, the carry stays
Decides, by 00181 D3:
- **Every spot cost moves from 0.006 to 0.0032 at the maker fee and 0.0045 at the taker fee**, the cost `replace(CrossfreqSystemConfig(), fee_per_side=fee).cost_per_side` gives (item 11), the way spec 00181's `_keywords` builds a column (`cli/research/subjects_tier6.py:117`). That includes the A1 kill bar's cost-stress leg in 17–32. Its cost is "1.5× Tier-1 maker fee (0.60 %)" (06:30), the same 0.006 that 00181 D3 splits into 0.0040 of fee and 0.0020 of allowance (`docs/specs/00181-tier6-rerun-design.md:419`), and 00181 D3 rejects reading it as a multiple of the fee, 1.5 × 0.0012 (`:423`).
- **The short carry stays as registered**: `margin_carry(|notional|, 24, margin_rate(asset, band="high"))`, BTC 0.0002 and the other nine 0.0004 a 4 h rollover (item 11). It is a margin rate, not a fee, and 00181 D3 keeps every borrow and margin rate.
- **A stress rung keeps its multiple** (00181 D3): ×1.5 of the whole cost, ×2, or half the base as an extra.
| records | registered | maker \| taker | stress at the column | carry |
|---|---|---|---|---|
| 17–24 | 0.006 a side, the cost leg's too | 0.0032 \| 0.0045 | the cost leg is the net at the column | kept |
| 25–32 | 0.006 | 0.0032 \| 0.0045 | none | kept, in 27, 28, 31, 32 |
| 35 | 0.006; ×1.5 0.009, ×2 0.012 | 0.0032 \| 0.0045 | ×1.5 0.0048 \| 0.00675; ×2 0.0064 \| 0.009 | none |
| 36–39 | 0.006; ×1.5 | 0.0032 \| 0.0045 | ×1.5 0.0048 \| 0.00675 | none |
| 40–42 | 0.006; extra 0.003 | 0.0032 \| 0.0045 | extra 0.0016 \| 0.00225 | none |
- **The drag keys** are recomputed at the column from the same turnover, so a spot drag scales by 0.5333333333333333 \| 0.7500000000000001 (item 11), each in its record's own unit: a percent in 25–32 (`spot_drag_pct_yr`), a fraction in 36–42. The margin drags, `margin_carry_drag_pct_yr` in 17–24 and `margin_drag_pct_yr` in 25–32, percents, stay at their registered values in both columns.
- **Rejected:** moving the carry with the fee. The carry is a rate for borrowing a short notional, and Tier 6 is a trading fee.
## D9 — readings, the control first, and the hash rule
Decides, by 00181 D4, D5 and D6:
- **Readings, never trials.** Up to 24 ruleless subjects, `tier6-<id>` for 17–32 and 35–42, in a new `cli/research/subjects_tier6_batch2.py` whose `spec` is this file, so each reading's `spec_hash` is this spec's sha256 and the spec is immutable from the first append. Each reading stores its tested figures that are metric keys at both columns, `maker_<key>` and `taker_<key>`; its benchmark's figures at each column (D11); each leg of its record's rule as a 0/1 at each column; and its combination, each gap's candidate number as an int, every matching combination numbered when D2's ruling on ties reads a tied record, a reading's metrics being finite numbers (00181 D4). Invocation: `ohlc-full` at the record's interval, no window, no as-of, no holes accepted, no comparator, `--iteration iter-233`. No registry record is added or changed and every verdict stands. After the last append the subjects join `tests/retired_subjects.py`.
- **The legs** are the ones each verdict read. Group A: the literal bar's four legs and `passes`, and the net-of-cost Sharpe at least gated-B1's at the column, the notes' park reason. Group B: the literal bar's legs and `killbar_passes`, `net_of_cost_beats`, and the net-of-cost Sharpe at least gated-B1's at the column in both windows the record stores it for, the full and k ≥ 200, for 10:118's "point-estimate net-of-cost superior in every window"; 10:116's third window, from 2014, stores no figure and has no control, as D7's seed-stability leg. Record 35: its two criteria, `criterion_c` against record 33 at the column, the ratified bar's legs and `passes`. Group D: the ratified bar's legs and `passes`, and for 37–39 the adopt rule's SPA below 0.05 at block 102 and at seeds 7 and 1234 (10:159). Group E: the ratified bar's legs and `passes` (D7).
- **The DSR at the record's registered count.** The DSR of 17–32 reads the zero-fee book, so it is the same in both columns, at n 24 and 32 as registered (item 7); 35–42's moves with the net and is read at each record's registered count. No second DSR at another count is computed: it would have no control.
- **The control first.** Only after this spec's sha256 is taken, the control script builds every combination of every grid at the registered cost and applies D2's rule. The matched combinations enter `cli/research/subjects_tier6_batch2.py` as one literal, pasted from the control's output in one commit; a record with neither a unique match nor a tie that agrees at Tier 6 gets no subject. A data-gated test then pins each read record's combination: every tested figure reproduces at D2's precision, a replayable control the nightly runs. A reading appends only after that test passes at a commit whose code its own equals.
- **The hash rule.** Until this spec's sha256 is taken nobody computes a return over real data from any of the 24 records' books, at the registered cost or at Tier 6. The plan's tasks prove the code on synthetic series; D10's move proof reads only registered, already pinned figures. The spec is hashed when the code is closed and before the control; the first append fixes it.
- **Rejected:** building every combination at Tier 6 and choosing after. It computes Tier 6 figures of combinations the rule discards and lets a result lean on the choice; D2 builds at Tier 6 only the combinations that already tie at 0.006, and reads them only if they agree.
- **Rejected:** registering each record again as a trial, for 00181 D4's reason.
## D10 — the code
Decides:
- **The literal bar comes into the tree.** `cli/alpha/killbar.py` gains `literal_kill_bar`, the body of `3dba9360b:cli/alpha/killbar.py`'s `a1_kill_bar`, lines 14 to 104, verbatim, with its threshold as `LITERAL_DSR_PASS_THRESHOLD = 0.5` and the old plan task its docstring names, "Task 6", given that plan's serial 00031, which the tree's citation guard (`tests/test_code_prose_citations.py`) requires on the line; groups A and B call it. HEAD's `a1_kill_bar` is not touched. Its proof is groups A and B's controls and the synthetic cases of `3dba9360b:tests/test_alpha_killbar.py`, brought with it.
- **The A-family books** live in a new `cli/portfolio/a_family_books.py`: gated-B1 (D11); groups A and B's daily net of cost with carry; group D's 4h arms; group E's held offsets. Group C's book lives in a new `cli/portfolio/record35_book.py`. Each gap of D3 to D7 is a keyword-only parameter with no default, whose values are this spec's candidate names; each cost is a keyword-only parameter whose default is the registered 0.006.
- **Call 4, one A2 build for 36–39 and record 43.** The loop body of `build_a2_sleeve` (`cli/portfolio/record43_book.py:393`) that builds one arm and its net moves, byte for byte, into a function of one arm, its lookbacks, target vol and cost. `build_a2_sleeve` calls it for each `A2_ARMS` entry and keeps its QA assertion (`cli/portfolio/record43_book.py:425`). Group D calls it for each of 36–39; 36's arm is no `A2_ARMS` entry. `tests/test_research_cost_keywords.py:292`'s monkeypatch of `build_a2_sleeve` stays valid.
- **Call 5, held offsets for any positions and cadence.** `a1_offset_books` (`cli/portfolio/record43_book.py:286`) is hard-wired to one A1 configuration and to `A1_CADENCE` (`:293`, `:297`). Its block-start body moves into a function of a position book and a cadence; `a1_offset_books` calls it with its configuration and 7. Group E calls it with each daily A2 arm's positions at 7 or 14.
- **`sleeve_weights`** (`cli/portfolio/record43_book.py:435`) takes a window as a keyword parameter, defaulting to `WEIGHT_WINDOW`, and splits equally over however many sleeves it gets. Record 35 calls it with 30.
- **Reused as they stand:** `btc_forward_filled`, `asset_return_grid`, `net_of_cost`, `a1_offset_mean_positions`, `a1_offset_mean_book`, `record44_legs.calendar_year_slices` (the close candidate), `benchmark_4h_net_of_cost`, `build_combined_system`, `apply_position_caps`, `drawdown_governor`, the ratified `a1_kill_bar`, `net_of_cost_verdict`, `reality_check_pvalue`, `deflated_sharpe_ratio`, `margin_carry`, `margin_rate`, `run_backtest`, `sma_gate`, `vol_target`. The bar-start slicing is a new function, with the stub years kept for 17–32 and dropped for 35–42.
- **The subjects** live in `cli/research/subjects_tier6_batch2.py`, whose `TIER6_BATCH2_SUBJECTS` the frozen registry literal merges by an import and a `**` entry: the frozen test counts neither imports nor `**` entries, so its `CEILING` 22 holds, and no in-scope `tier6-<id>` key exists to have two owners (item 12). Each subject refuses a price bar stamped 2026-04-01 or later, as spec 00181's do (`cli/research/subjects_tier6.py:54`).
- **The move proof**, before the hash: each moved body byte-identical; record 34's pin (`tests/test_portfolio_builder.py:140`), records 43's and 44's pins, and the replays of readings `tier6-34`, `tier6-43`, `tier6-44` and `tier6-47` pass unchanged.
- **Rejected:** HEAD's `a1_kill_bar` for 17–32. Its DSR bar, decisive window and relative worst slice make a different bar, whose figures are not the records'.
- **Rejected:** copying `record43_book`'s bodies into the new modules. Two copies of a pinned path could drift, and the copy's pins would not be the original's.
## D11 — benchmarks and dispersion
Decides, by 00181 D9:
- **One cost a column.** Every benchmark is charged the column's cost, beside the book it is compared with.
- **Gated-B1, for groups A and B**, is rebuilt from its recipe (06:27): positions `sma_gate(BTC, 200) · vol_target(BTC returns, 0.10/√365, 30)` on BTC forward-filled, its net `run_backtest(BTC returns, positions, fee_rate=cost)`. The literal bars' SPA compares zero-fee books, so its benchmark stays at zero fee in both columns. The net of cost at the column is the benchmark of group A's head-to-head (its notes' 1.047) and of group B's `net_of_cost_verdict`. Its control is the stored SPA p-values of 17–32 at zero fee, `net_of_cost_spa_p` of 25–32 at 0.006, the notes' 1.047 and -0.1084. The instrument figures of 09:102, zero fee 1.2441 and net 1.0471, and of 10:116, 1.0708 over k ≥ 200, are checked at 0.006 before any group A or B combination counts; a miss is an instrument finding for both groups.
- **Group D's benchmark** is `benchmark_4h_net_of_cost` at the column; its QA at 0.006 is 1.2128 and 1.2447.
- **Groups C and E's benchmark** is `build_combined_system`'s `benchmark_net_of_cost` from the raw daily prices at a config whose `spot_fee_per_side` is the column's cost; its QA at 0.006 is 1.2455.
- **Record 35's incumbent literals** `record33_sharpe_full` 1.3263 and `record33_max_drawdown` 0.1449 are replaced at each column by record 33's own figures at that column, computed in the same build; at 0.006 they are the literals.
- **A family's dispersion stays registered** (00181 D9): 17–24's variance of eight, 25–32's of eight, records 33's and 35's registered per-period Sharpes for 35, `var33/6` for 36–39 and `var33` for 40–42.
- **Rejected:** a Tier 6 book against a benchmark at 0.006, for 00181 D9's reason.
## D12 — the decisions-log entries
Decides: the plan writes two `[iter-233]` entries in `docs/research/10.phase4-decisions.md`.
- **Before the control**: "Which of records 17–32 and 35–42 are read at Tier 6, and how is each rebuild chosen?", with the owner's words and rulings verbatim, as this spec's header and its rulings section quote them; option 1, D1's 24 in five groups, each rebuild chosen from D3 to D7's declared candidates by the unique-match rule, with the owner's ruling on ties, and priced by D8, chosen; option 2, one reconstruction a record with no declared alternatives, rejected with the ruling's reason, verbatim, "Uniqueness matters because a cost formula can agree at the old fee and split at Tier 6."; option 3, each record re-registered as a trial, rejected with 00181 D4's reason; records 15 and 16 with D1's reason; the grid sizes.
- **After the readings**: for each record its outcome — read, ambiguous with the matching combinations, or an instrument finding with each combination's missed figures, record 35's beside its pin row's word that what its driver read is not established (the basis's first settled line) — and, if read, its combination, `reading_id`, `record_hash`, each column's legs; the parked or rejected records whose every leg passes at a column, each put to the owner as a candidate for a fresh trial; whether `[iter-221]`'s "lower fees rescue no rejected trial" holds over the records read; and the margins of 37–39, the adopted records, over their bar at Tier 6. Its options: 1, the readings kept and every verdict standing, chosen; 2, a verdict moved on a reading, rejected, a reading being a fresh trial's reason and never its evidence.
## The owner's rulings on the two open cases
Two cases the ruling above does not settle, each put to the owner before the hash and answered by 2026-12-19 23:08:10Z.
- **Two combinations with the same outputs.** The case is foreseen. `C.year` is read only by record 35's `n_slices_compared` and `worst_slice_relative_pass`, and `D.year` only by `worst_slice_relative_pass`, 1 in all four of 36–39 (item 9), so the three adopted 4h arms, 37–39, may tie on a gap their stored figures read only through one flag. The owner picked "Read if they agree at Tier 6 (Recommended)", whose text reads: "A tie whose combinations also give identical Tier 6 figures can't change the reading, so the record is read and the reading names every tied combination. If they part at Tier 6, the record stays unread. Your rule's reason (a formula that agrees at the old fee but splits at Tier 6) is kept." D2 and D9 carry it.
- **The family figures.** Group B's notes carry "net-of-cost family SPA (K=8) 0.034 full -> 0.0565 post-gate-warmup" and group D's "Family K=4 reality check p=0.0145/0.0165 (blocks 30/102)" (item 9), each computed over the group's books, not the record's, its resample count, seed and window not all written. The owner picked "Report, don't gate (Recommended)", whose text reads: "Each record's own figures already pin its book. The family p-values are recomputed at both costs and reported with whether they match the stored value, but a miss leaves no record unread." D2 and D12 carry it.
- **The approval.** Asked to approve this spec with those two answers written into it as the basis for the plan, the owner picked "Approve".
## What the readings can and cannot change
- They change no registry record, verdict or family count, no adopted system, engine target or engine config, no fee constant, nothing of rung 3, and none of spec 00181's readings.
- None is holdout or out-of-sample evidence; none adopts, promotes or re-verdicts.
- A parked or rejected record whose every leg passes at a column is put to the owner as a candidate for a fresh trial under its own spec, judged at its family's true count; the reading is that trial's reason, never its evidence.
- An ambiguous record or an instrument finding is a finding about what the tree kept of a driver, not about the trial, whose verdict stands.
- The readings of 37–39 say how much of their margin over the bar the fee holds, and decide nothing for the engine.
## Out of scope
- Records 1–16, 33, 34 and 43–69, which spec 00181 reads or leaves out with its D2's reasons.
- A candidate the tree does not hold, and any candidate found after the hash.
- A family figure as a gate: group B's and group D's are recomputed at both columns and reported, never tested (the owner's ruling on family figures).
- Recomputing a family's dispersion at Tier 6.
- Any return from 2026-04-01 on, `data/ohlc-rolling` and the holdout set.
- A new trial and any registry append.
- HEAD's `a1_kill_bar`, the engine, its fee constants and rung 3.
- Any tier but Tier 6, a maker rebate, and a measured spread in place of the 0.0020 allowance.
