# The registered trials read again at Tier 6 — 26 records' own rules evaluated at the owner's assumed fee, as readings beside their verdicts
**Ruling.** Iteration `iter-232`, branch `feat/iter-232-tier6-rerun`, cut from `develop` at `278a524d4`. On 2026-12-18 the owner said, verbatim: "re-run the registered trials at Tier 6, if it hasn't been done."; after a recon read, verbatim: "concerning the trials re-run at Tier 6, if possible, combine the 19 replayable and 1-47 together. Otherwise, the 19 first."; and on the coordinator's six-item plan, verbatim: "Do the re-run based on your new plan." Tier 6 is the owner's assumption, the run of `[iter-226]` (`docs/research/10.phase4-decisions.md`): spot 0.12 % maker and 0.25 % taker, futures 0.0075 % maker and 0.0275 % taker (`docs/reference/kraken-fee-schedule.md`, `cli/costs/fees.py`). `[iter-226]` left this run unchosen because "A trial re-run at a new cost takes the owner's word, which this is not"; the first sentence above is that word. D1–D6 are the plan's six items, D2 and D3 each carrying a choice the measurement forced inside them; D7–D10 are the decisions the measurement forced that the plan did not make; D11 is the decisions-log entries the branch owes.
## The measured basis
Measured 2026-12-18 on `feat/iter-232-tier6-rerun` at `278a524d4`, by the program below, saved as `.tmp/author/basis.py` and run from the worktree root with `uv run python .tmp/author/basis.py > .tmp/author/basis.out 2>&1`, its output pasted below whole. It reads the registry, the reading ledger, the code by import and by AST, the tree by `git grep`, and the main checkout's `.local/data-gated-runs/latest.json`; it computes no return over any data, and the worktree holds no data set. Item 1 is the replay at HEAD: the last nightly data-gated run, at `7bdd3f81e`, passed whole with no data-gated test skipped, and no file a replay reads differs between that sha and HEAD, so its replay of every record past 47 holds at HEAD. Item 2 is D1's table's source; items 3, 4, 9, 10 and 11 are D3's; item 5 is D2's; item 6 is D7's; item 7 is D10's; item 8 is D5's, D8's and D9's.
```python
"""Spec 00181's measured basis: the registry, the reading ledger, the tree and the last nightly run read; no return computed."""

import ast
import hashlib
import inspect
import json
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import cli.alpha.coin_ranking as cr
import cli.portfolio.record43_book as r43
from cli.portfolio.builder import CombinedSystemConfig
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.research import subject_core as core
from cli.research import subjects, subjects_s1

print("start", datetime.now(UTC).isoformat(timespec="seconds"))
REPO = Path.cwd()
MAIN = Path("/home/zhaow/Projects/zcrypto-kraken")
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
SCOPE = (33, 34, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 60, 61, 62, 64, 65, 67, 68, 69)
records = {json.loads(line)["trial_id"]: json.loads(line) for line in (REPO / "docs/reference/trial-registry.jsonl").read_text().splitlines()}
specs = {hashlib.sha256(p.read_bytes()).hexdigest(): p.name for p in (REPO / "docs/specs").glob("*.md")}

print("1. HEAD", git("rev-parse", "HEAD"), "| registry records", len(records), "| ledger readings", len((REPO / "docs/reference/reading-ledger.jsonl").read_text().splitlines()))
night = json.loads((MAIN / ".local/data-gated-runs/latest.json").read_text())
print("   nightly", {k: night[k] for k in ("started", "sha", "branch", "dirty", "data_present", "summary_line", "failed", "errors", "data_gated_skipped", "ok")})
reads = ("cli/", "tests/", "pyproject.toml", "uv.lock", ".python-version", "zcrypto.toml", "docs/reference/trial-registry.jsonl", "docs/reference/reading-ledger.jsonl")
changed = git("diff", "--name-only", night["sha"], "HEAD", "--", *reads)
print("   files a replay reads that differ between the nightly's sha and HEAD:", len(changed.splitlines()), changed.splitlines())
print("   the nightly's slowest in-scope cases (s):", [(round(d), t.split("[")[-1].rstrip("]")) for d, _, t in night["slowest"] if "replays_at_head[trial-" in t and int(t.split("trial-")[1].rstrip("]")) in SCOPE])

print("2. the scope, one row a record: id family n verdict | spec | subject dataset as_of window | datasets' last stamp")
for t in SCOPE:
    r = records[t]
    spec = specs.get(r["spec_hash"], "no committed spec: " + r["spec_hash"][:12])
    inv = r.get("invocation") or {}
    last = {k: v["span"][1] for k, v in (r.get("datasets") or {}).items()}
    print(f"   {t} {r['family']} {r['n_trials_in_family']} {r['verdict']} | {spec} | {inv.get('subject')} {inv.get('dataset')} {inv.get('as_of')} {inv.get('window')} | {last or r['run_ref'][:90]}")


def site(path: str, name: str, cls: str | None = None) -> str:
    tree = ast.parse((REPO / path).read_text())
    body = tree.body if cls is None else next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls).body
    for node in body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        if isinstance(target, ast.Name) and target.id == name:
            return f"{path}:{node.lineno}"
    raise LookupError(name)


print("3. the cost sites, each value read from the module")
print("  ", site("cli/portfolio/crossfreq_system.py", "fee_per_side", "CrossfreqSystemConfig"), "fee_per_side", CrossfreqSystemConfig().fee_per_side, "|", site("cli/portfolio/crossfreq_system.py", "spread_per_side", "CrossfreqSystemConfig"), "spread_per_side", CrossfreqSystemConfig().spread_per_side)
print("  ", site("cli/research/subject_core.py", "_RECORD44_CONFIG"), "_RECORD44_CONFIG", core._RECORD44_CONFIG.fee_per_side, core._RECORD44_CONFIG.spread_per_side, "sum", core._RECORD44_CONFIG.cost_per_side, "== 0.006:", core._RECORD44_CONFIG.cost_per_side == 0.006)
print("  ", site("cli/research/subject_core.py", "_RECORD33_CONFIG"), "_RECORD33_CONFIG.spot_fee_per_side", core._RECORD33_CONFIG.spot_fee_per_side, "|", site("cli/portfolio/builder.py", "spot_fee_per_side", "CombinedSystemConfig"), "default", CombinedSystemConfig().spot_fee_per_side)
print("  ", site("cli/research/subject_core.py", "_B2_COST_PER_SIDE"), "_B2_COST_PER_SIDE", core._B2_COST_PER_SIDE, "|", site("cli/research/subjects.py", "_B1_COST_PER_SIDE"), "_B1_COST_PER_SIDE", subjects._B1_COST_PER_SIDE, "|", site("cli/research/subjects.py", "_B4_CARRY_RATE"), "_B4_CARRY_RATE", subjects._B4_CARRY_RATE)
print("  ", site("cli/portfolio/record43_book.py", "COST_PER_SIDE"), "COST_PER_SIDE", r43.COST_PER_SIDE, "|", site("cli/portfolio/record43_book.py", "RECORD33_SHARPE"), "RECORD33_SHARPE", r43.RECORD33_SHARPE)
print("  ", site("cli/research/subjects.py", "_P1_REPRICE_CONFIG"), "_P1_REPRICE_CONFIG", subjects._P1_REPRICE_CONFIG.fee_per_side, subjects._P1_REPRICE_CONFIG.spread_per_side)
print("  ", site("cli/research/subjects_s1.py", "_S1_FUTURES_COST"), "_S1_FUTURES_COST", subjects_s1._S1_FUTURES_COST, "|", site("cli/research/subjects_s1.py", "_S1_MARGIN_RATES"), "_S1_MARGIN_RATES", subjects_s1._S1_MARGIN_RATES, "|", site("cli/research/subjects_s1.py", "_S1_TRIAL_67_CONTRIBUTION"), subjects_s1._S1_TRIAL_67_CONTRIBUTION)
from cli.portfolio import revalidation
print("  ", site("cli/portfolio/revalidation.py", "RECORD_47_RETURNS"), "RECORD_47_RETURNS", revalidation.RECORD_47_RETURNS, "RECORD_47_SHARPE", revalidation.RECORD_47_SHARPE, "SHARPE_TOLERANCE", revalidation.SHARPE_TOLERANCE)
print("  ", site("cli/alpha/coin_ranking.py", "FEE"), "FEE", cr.FEE, "|", site("cli/alpha/coin_ranking.py", "UNRECORDED_COST"), "UNRECORDED_COST (bp)", cr.UNRECORDED_COST)
t34 = (REPO / "tests/test_portfolio_builder.py").read_text().splitlines()
print("   record 34's composition, tests/test_portfolio_builder.py:", [(n, s.strip()) for n, s in enumerate(t34, 1) if "0.006" in s or "0.003" in s or "n_trials=33" in s or "build_combined_system(prices)" in s])
a1 = (REPO / "cli/alpha/a1.py").read_text().splitlines()
print("   records 1-16's book, cli/alpha/a1.py:", [(n, s.strip()) for n, s in enumerate(a1, 1) if "fee_rate=" in s])
uses = Counter()
for path in ("cli/research/subjects.py", "cli/research/subjects_c3.py", "cli/research/subjects_s1.py", "cli/portfolio/record43_book.py"):
    for node in ast.walk(ast.parse((REPO / path).read_text())):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in ("_B1_COST_PER_SIDE", "_B2_COST_PER_SIDE", "_B4_CARRY_RATE", "_RECORD33_CONFIG", "_RECORD44_CONFIG", "_P1_REPRICE_CONFIG", "_S1_FUTURES_COST", "COST_PER_SIDE"):
            uses[(path, node.id)] += 1
print("   reads of each cost name, by file:", dict(sorted(uses.items())))

from cli.costs.fees import SPOT_FEE_TIERS
print("4. the spot table, cli/costs/fees.py:9 SPOT_FEE_TIERS rows 1 and 6 (min volume, maker, taker):", SPOT_FEE_TIERS[0], SPOT_FEE_TIERS[5])
print("   futures, docs/reference/kraken-fee-schedule.md:", [(n, l.strip()[:120]) for n, l in enumerate((REPO / "docs/reference/kraken-fee-schedule.md").read_text().splitlines(), 1) if "0.0275" in l or "0.0075" in l][:3])
print("   Tier 6, by arithmetic (spot 0.0012 maker, 0.0025 taker; futures 0.000275 taker) beside Tier 1")
fee1, fee6m, fee6t, spread, fut1, fut6 = 0.0040, 0.0012, 0.0025, 0.0020, 0.0005, 0.000275
print("   spot 0.006 as fee + headroom: Tier 1", fee1 + spread, "| maker", fee6m + spread, "taker", fee6t + spread, "| x1.5 stress maker", 1.5 * (fee6m + spread), "taker", 1.5 * (fee6t + spread), "| x2 maker", 2 * (fee6m + spread), "taker", 2 * (fee6t + spread))
print("   spot 0.006 as 1.5 x the maker fee (rejected): maker", 1.5 * fee6m, "taker", 1.5 * fee6t)
taker_share = (subjects._P1_REPRICE_CONFIG.fee_per_side - 0.0040) / (0.0080 - 0.0040)
print("   record 64's fee 0.004124 as a blend: taker share", taker_share, "| Tier 6 blend fee", fee6m * (1 - taker_share) + fee6t * taker_share, "| sum with 0.0020", fee6m * (1 - taker_share) + fee6t * taker_share + spread)
print("   futures short part 0.0025 = taker 0.0005 + 0.0020:", fut1 + spread, "| Tier 6", fut6 + spread, "| R1 fee", cr.FEE, "-> Tier 6", fut6)

print("5. outside the scope")
print("   records 1-16, cost_pass:", {t: records[t]["metrics"].get("cost_pass") for t in range(1, 17)})
print("   records 17-32 and 35-42, run_ref:", sorted(Counter(records[t]["run_ref"].split(" (")[0][:60] for t in (*range(17, 33), *range(35, 43))).items()))
scripts = sorted({w for t in range(35, 43) for w in records[t]["run_ref"].split() if w.endswith(".py")})
print("   the scripts 35-42's run_ref names, and the commits on any ref that hold one:", {w: len(git("log", "--all", "--format=%h", "--", f"*{w}").split()) for w in scripts})
print("   the readings whose replay D7's move would re-run, and the sets each reads:", {r["reading_id"]: (r["invocation"]["subject"], sorted(r["datasets"])) for r in map(json.loads, (REPO / "docs/reference/reading-ledger.jsonl").read_text().splitlines()) if r["reading_id"] <= 6})
for t in (59, 63, 66):
    m = records[t]["metrics"]
    print(f"   record {t}:", records[t]["invocation"]["dataset"], "as of", records[t]["invocation"]["as_of"], "| span", records[t]["datasets"]["ohlc-rolling"]["span"], "|", {k: m[k] for k in ("primary_returns", "unseen_returns", "slice_returns", "in_sample_returns") if k in m})

print("6. the frozen module, cli/research/subjects.py")
src = (REPO / "cli/research/subjects.py").read_text()
tree = ast.parse(src)
body = [n for n in tree.body[1:] if not isinstance(n, (ast.Import, ast.ImportFrom))]
names = {}
for node in body:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        names[node.name] = node
    elif isinstance(node, (ast.Assign, ast.AnnAssign)):
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            if isinstance(target, ast.Name):
                names[target.id] = node
refs = {name: {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in names and n.id != name} for name, node in names.items()}
literal = next(n.value for n in body if isinstance(n, (ast.Assign, ast.AnnAssign)) and getattr(n.targets[0] if isinstance(n, ast.Assign) else n.target, "id", "") == "SUBJECTS")
entries = {k.value: v for k, v in zip(literal.keys, literal.values) if isinstance(k, ast.Constant)}
FROZEN_IN_SCOPE = {33: "record33-combined", 45: "b1-conditioning", 46: "b1-window-only", 48: "b1-hourly-rv", 49: "b1-volume-confirmation", 50: "b1-hourly-channel-exits", 51: "b2-funding-derisk-full", 52: "b2-oi-derisk", 53: "b2-ratio-derisk", 54: "b2-liq-derisk", 55: "b2-liq-reentry", 56: "b2-funding-reentry", 57: "b2-liq-z3-derisk", 58: "b4-ratio-legs", 60: "b3-rank-tilt", 61: "b3-tilt-slow", 62: "b3-btc-overlay", 64: "p1-reprice"}
for t, name in FROZEN_IN_SCOPE.items():
    assert t in (33, 45, 46) or records[t]["invocation"]["subject"] == name, t
seen, todo = set(), [n.id for name in FROZEN_IN_SCOPE.values() for n in ast.walk(entries[name]) if isinstance(n, ast.Name) and n.id in names]
while todo:
    name = todo.pop()
    if name not in seen:
        seen.add(name)
        todo.extend(refs[name])
lines = lambda ns: sum(names[n].end_lineno - names[n].lineno + 1 for n in {id(names[n]): n for n in ns}.values())
stmts = lambda ns: len({id(names[n]) for n in ns})
print("   top-level statements", len(body), "(the frozen test's CEILING 306) over", sum(n.end_lineno - n.lineno + 1 for n in body), "lines of", len(src.splitlines()), "| the 18 in-scope subjects' builds, rules and keys reach", stmts(seen), "statements over", lines(seen), "lines")
cost_reach = sorted({n for n in seen if any(isinstance(x, ast.Name) and x.id in ("_B1_COST_PER_SIDE", "_B2_COST_PER_SIDE", "_B4_CARRY_RATE", "_RECORD33_CONFIG", "_P1_REPRICE_CONFIG") for x in ast.walk(names[n]))})
print("   of them reading a cost name:", len(cost_reach))
print("   sibling modules' imports of the frozen module: none by the frozen test; the frozen subjects in scope and their builds:", {t: f"{subjects.SUBJECTS[n].build.__name__}:{inspect.getsourcelines(subjects.SUBJECTS[n].build)[1]}" for t, n in FROZEN_IN_SCOPE.items()})

print("7. the side sets' reads, by the line that aligns each to the price closes")
for path, lo, hi in (("cli/alpha/b2.py", 88, 89), ("cli/alpha/b2.py", 131, 134), ("cli/alpha/b2.py", 204, 208), ("cli/alpha/b2.py", 365, 367), ("cli/alpha/c3.py", 55, 56)):
    text = (REPO / path).read_text().splitlines()
    print(f"   {path}:{lo}-{hi}:", " | ".join(s.strip() for s in text[lo - 1 : hi]))
print("   S1's funding window,", inspect.getsourcefile(subjects_s1._s1_funding).split("zcrypto-kraken/")[-1].split("tier6-rerun/")[-1], [s.strip() for s in inspect.getsource(subjects_s1._s1_funding).splitlines() if "window = (" in s])

print("8. the seven earlier records: stored metrics and the tests that pin them, each found by name in its file")
PINS = {
    33: ("tests/test_research_control.py::test_record33_combined_reproduces_record_33s_sharpes_and_cap_breaches", "tests/test_portfolio_builder.py::test_frozen_figures_regression"),
    34: ("tests/test_portfolio_builder.py::test_trial34_verdict_regression",),
    43: ("tests/test_record43_book.py::test_record43_stage1_reproduces_the_registered_row", "tests/test_record43_book.py::test_both_books_reproduce_every_registered_cost_stress_anchor"),
    44: ("tests/test_record44_legs.py::test_record44_legs_reproduce_the_registered_basis", "tests/test_research_control.py::test_the_committed_loading_path_reproduces_record_44s_figures_and_slice", "tests/test_record43_book.py::test_both_books_reproduce_every_registered_cost_stress_anchor"),
    45: ("tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record",),
    46: ("tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record",),
    47: ("tests/test_record47_identity.py::test_the_twelve_leg_engine_path_is_record44_crossfreqs_book_on_the_ten_eur_legs", "tests/test_crossfreq_system.py::test_frozen_figures_regression"),
}
for t, pins in PINS.items():
    where = []
    for pin in pins:
        path, name = pin.split("::")
        node = next(n for n in ast.parse((REPO / path).read_text()).body if isinstance(n, ast.FunctionDef) and n.name == name)
        where.append(f"{path}:{node.lineno}")
    m = records[t]["metrics"]
    print(f"   {t}: {len(m)} metric keys; pinned at {where}")
    print(f"      {sorted(m)}")
print("   record 34's stored figures:", records[34]["metrics"])
a, b = records[44]["metrics"], records[47]["metrics"]
print("   records 44 and 47: keys shared", len(set(a) & set(b)), "| differing", [k for k in set(a) & set(b) if a[k] != b[k]], "| 47's", {k: b[k] for k in ("criterion_identity", "governed_net_max_abs_diff_vs_record44", "incumbent_trial44_sharpe")}, "| 43's", {k: records[43]["metrics"][k] for k in ("record33_sharpe_full", "record33_maxdd")}, "| 44's", {k: a[k] for k in ("incumbent_trial43_sharpe", "incumbent_trial43_maxdd")})
r44 = (REPO / "cli/portfolio/record44_legs.py").read_text().splitlines()
print("   record 44's legs build their own config, cli/portfolio/record44_legs.py:", [(n, s.strip()) for n, s in enumerate(r44, 1) if "CrossfreqSystemConfig()" in s or "cost_per_side=config" in s])
print("   the 15m set record 45 reads, from reading 7:", json.loads((REPO / "docs/reference/reading-ledger.jsonl").read_text().splitlines()[6])["datasets"]["ohlc-15m"]["span"])
inscope = [d for d, _, t in night["slowest"] if "replays_at_head[trial-" in t and int(t.split("trial-")[1].rstrip("]")) in SCOPE]
print("   the nightly's in-scope replays listed:", len(inscope), "summing", round(sum(inscope)), "s; its timeout default", 3 * 3600, "s; RETIRED holds", sum(n in __import__("tests.retired_subjects", fromlist=["x"]).RETIRED_SUBJECTS for n in FROZEN_IN_SCOPE.values()), "of the 18 frozen in-scope subjects")
print("   two columns a reading, over the nightly's 8 workers, those 14 alone (s):", 2 * round(sum(inscope)) / 8)

print("9. what the tree says the spot 0.006 holds, each line found by git grep")
for pattern, paths in (
    ("40 bps of maker fee", ("docs/research/14.phase6-decisions.md",)),
    ("40bps fee + 20bps headroom", ("docs/specs/00036-*.md",)),
    ("Tier-1 maker fee (0.60", ("docs/research/06.phase4-a1-results.md",)),
    ("bit-exactly the registered", ("cli/portfolio/crossfreq_system.py",)),
    ("0.0014 a side", ("docs/reference/derivations/tier-6-readings.md",)),
    ("blended over the share of each", ("docs/specs/00154-cost-basis-repricing-design.md",)),
    ("0.0020 stands", ("docs/specs/00154-cost-basis-repricing-design.md", "docs/research")),
    ("the registered 0.0020 spread allowance", ("docs/specs/00177-short-side-trial-design.md",)),
    ("fee 0.0040, spread 0.0020", ("docs/specs/00177-short-side-trial-design.md",)),
    ("No discount, rebate or maker fill is assumed", ("docs/specs/00180-coin-ranking-trial-design.md",)),
    ("NOT ported, and deliberately", ("cli/portfolio/record43_book.py",)),
    ("a search may read them through", ("docs/research/10.phase4-decisions.md",)),
    ("A trial re-run at a new cost takes the owner's word", ("docs/research/10.phase4-decisions.md",)),
    ("it reads spent looks again at a new cost", ("docs/research/10.phase4-decisions.md",)),
    ("**ADOPT iff**", ("docs/specs/00035-combination-trial-design.md",)),
):
    out = subprocess.run(["git", "grep", "-n", "-F", pattern, "--", *paths], capture_output=True, text=True).stdout.splitlines()
    for line in out[:2]:
        path, n, text = line.split(":", 2)
        i = text.find(pattern)
        print(f"   {path}:{n}: ...{text[max(0, i - 160): i + 200]}...")

print("10. each record's per-side cost, registered -> Tier 6 maker column | taker column (fee moved, the rest kept)")
spot = lambda fee: round(fee + spread, 10)
blend = fee6m * (1 - taker_share) + fee6t * taker_share
rows = {
    "33 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 60 61 62 65 (spot)": (spot(fee1), spot(fee6m), spot(fee6t)),
    "34 stress extra, half the base": (0.5 * spot(fee1), 0.5 * spot(fee6m), 0.5 * spot(fee6t)),
    "58 spot, its carry rate 0.0002 kept": (spot(fee1), spot(fee6m), spot(fee6t)),
    "64 fee blend + 0.0020": (round(subjects._P1_REPRICE_CONFIG.cost_per_side, 10), round(blend + spread, 10), spot(fee6t)),
    "67 68 long part, margin figures' spot": (spot(fee1), spot(fee6m), spot(fee6t)),
    "67 68 short part, futures taker + 0.0020": (round(fut1 + spread, 10), round(fut6 + spread, 10), round(fut6 + spread, 10)),
    "69 fee alone, crossing and funding kept": (cr.FEE, fut6, fut6),
}
for name, (was, maker, taker) in rows.items():
    if name.startswith("34"):
        print(f"   {name}: {was} -> {maker} | {taker}")
        continue
    print(f"   {name}: {was} -> {maker} | {taker}; x1.5 {round(1.5 * maker, 10)} | {round(1.5 * taker, 10)}; x2 {round(2 * maker, 10)} | {round(2 * taker, 10)}")

print("11. what each record's own spec says of its spot cost: counts of the split's words, and the first line holding one")
WORDS = ("0.0040", "0.0020", "headroom", "40 bps", "40bps", "20 bps")
old = {}
for rev in git("log", "--format=%H", "--", "docs/specs/00037-two-sleeve-system-design.md").split():
    blob = subprocess.run(["git", "show", f"{rev}:docs/specs/00037-two-sleeve-system-design.md"], capture_output=True, check=True).stdout
    old[hashlib.sha256(blob).hexdigest()] = (f"00037 at {rev[:9]}", blob.decode())
for t in SCOPE:
    h = records[t]["spec_hash"]
    name, text = (specs[h], (REPO / "docs/specs" / specs[h]).read_text()) if h in specs else old[h]
    counts = {w: text.count(w) for w in WORDS if w in text}
    first = next((line.strip() for line in text.splitlines() if any(w in line for w in WORDS)), "")
    i = min((first.find(w) for w in WORDS if w in first), default=0)
    print(f"   {t} {name}: {counts or 'none'}" + (f" | ...{first[max(0, i - 120): i + 160]}..." if first else ""))
print("end", datetime.now(UTC).isoformat(timespec="seconds"))
```
```text
start 2026-12-18T16:39:59+00:00
1. HEAD 278a524d4d24d118282a54e779784c6f632aefcd | registry records 69 | ledger readings 12
   nightly {'started': '2026-12-18T02:30:07Z', 'sha': '7bdd3f81efa90fc5b2c2dda569235516a507bc12', 'branch': 'develop', 'dirty': False, 'data_present': True, 'summary_line': '20376 passed, 13 skipped, 415 warnings in 3623.42s (1:00:23)', 'failed': [], 'errors': [], 'data_gated_skipped': [], 'ok': True}
   files a replay reads that differ between the nightly's sha and HEAD: 0 []
   the nightly's slowest in-scope cases (s): [(413, 'trial-53'), (393, 'trial-58'), (364, 'trial-62'), (350, 'trial-55'), (349, 'trial-52'), (348, 'trial-56'), (346, 'trial-60'), (345, 'trial-61'), (337, 'trial-50'), (325, 'trial-54'), (316, 'trial-57'), (315, 'trial-51'), (284, 'trial-48'), (267, 'trial-49')]
2. the scope, one row a record: id family n verdict | spec | subject dataset as_of window | datasets' last stamp
   33 P1 1 adopt | 00035-combination-trial-design.md | None None None None | iter-059 combination_trial_run.py (scratchpad); QA: frozen ref + iter-058 figures reproduc
   34 A1 33 adopt | no committed spec: d40b6af61a59 | None None None None | iter-072 trial34_a1lf.py (scratchpad); ratified bar via a1_kill_bar (2cc4449/482df3c)
   43 P1 3 adopt | 00038-cross-frequency-combination-design.md | None None None None | iter-080 trial43/crossfreq_run.py + crossfreq_stage2.py + stage1b_verify.py (scratchpad)
   44 P1 4 adopt | 00038-cross-frequency-combination-design.md | None None None None | iter-081 trial43/trial44_run.py + trial44_write.py (scratchpad)
   45 B1 1 reject | 00045-b1-seasonality-conditioning-design.md | None None None None | iter-086 b1_trial1_run.py (scratchpad)
   46 B1 2 reject | 00045-b1-seasonality-conditioning-design.md | None None None None | iter-087 b1_trial2_run.py (scratchpad)
   47 P1 5 adopt | 00095-twelve-leg-deployable-design.md | None None None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   48 B1 3 park | 00132-b1-hourly-rv-weights-design.md | b1-hourly-rv ohlc-full None None | {'ohlc-full': '2026-03-31 23:00:00+00:00'}
   49 B1 4 reject | 00134-b1-volume-confirmation-design.md | b1-volume-confirmation ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   50 B1 5 reject | 00135-b1-hourly-channel-exits-design.md | b1-hourly-channel-exits ohlc-full None None | {'ohlc-full': '2026-03-31 23:00:00+00:00'}
   51 B2 1 reject | 00137-b2-trial-2-ohlc-full-design.md | b2-funding-derisk-full ohlc-full None None | {'derivatives-funding': '2026-06-30 16:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   52 B2 2 reject | 00138-b2-three-overlays-design.md | b2-oi-derisk ohlc-full None None | {'derivatives-oi': '2026-07-22 23:55:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   53 B2 3 reject | 00138-b2-three-overlays-design.md | b2-ratio-derisk ohlc-full None None | {'derivatives-oi': '2026-07-22 23:55:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   54 B2 4 reject | 00138-b2-three-overlays-design.md | b2-liq-derisk ohlc-full None None | {'liquidations-daily': '2026-10-20 00:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   55 B2 5 reject | 00139-b2-reentries-design.md | b2-liq-reentry ohlc-full None None | {'liquidations-daily': '2026-10-20 00:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   56 B2 6 reject | 00139-b2-reentries-design.md | b2-funding-reentry ohlc-full None None | {'derivatives-funding': '2026-06-30 16:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   57 B2 7 reject | 00143-b2-liq-derisk-threshold-design.md | b2-liq-z3-derisk ohlc-full None None | {'liquidations-daily': '2026-10-20 00:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   58 B4 1 reject | 00144-b4-ratio-legs-design.md | b4-ratio-legs ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   60 B3 1 reject | 00147-b3-rank-tilt-design.md | b3-rank-tilt ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   61 B3 2 reject | 00148-b3-tilt-slow-design.md | b3-tilt-slow ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   62 B3 3 reject | 00149-b3-btc-overlay-design.md | b3-btc-overlay ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   64 P1 7 adopt | 00154-cost-basis-repricing-design.md | p1-reprice ohlc-full None None | {'ohlc-full': '2026-03-31 20:00:00+00:00'}
   65 C3 1 reject | 00165-c3-trial-1-asopr-reentry-design.md | c3-asopr-reentry btc-onchain-20261124T162656Z None None | {'btc-onchain-20261124T162656Z': '2026-11-23 00:00:00+00:00', 'ohlc-full': '2026-03-31 00:00:00+00:00'}
   67 S1 1 reject | 00177-short-side-trial-design.md | s1-short-futures ohlc-full None None | {'derivatives-funding': '2026-03-31 16:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   68 S1 2 reject | 00179-short-side-hold-design.md | s1-hold-futures ohlc-full None None | {'derivatives-funding': '2026-03-31 16:00:00+00:00', 'ohlc-full': '2026-03-31 20:00:00+00:00'}
   69 R1 1 reject | 00180-coin-ranking-trial-design.md | r1-coin-ranking kraken-usd-daily None None | {'kraken-futures-panel': '2026-03-31 23:00:00+00:00', 'kraken-usd-daily': '2026-03-31 00:00:00+00:00'}
3. the cost sites, each value read from the module
   cli/portfolio/crossfreq_system.py:86 fee_per_side 0.004 | cli/portfolio/crossfreq_system.py:91 spread_per_side 0.002
   cli/research/subject_core.py:113 _RECORD44_CONFIG 0.004 0.002 sum 0.006 == 0.006: True
   cli/research/subject_core.py:142 _RECORD33_CONFIG.spot_fee_per_side 0.006 | cli/portfolio/builder.py:29 default 0.006
   cli/research/subject_core.py:148 _B2_COST_PER_SIDE 0.006 | cli/research/subjects.py:511 _B1_COST_PER_SIDE 0.006 | cli/research/subjects.py:3369 _B4_CARRY_RATE 0.0002
   cli/portfolio/record43_book.py:116 COST_PER_SIDE 0.006 | cli/portfolio/record43_book.py:170 RECORD33_SHARPE 1.3263
   cli/research/subjects.py:4976 _P1_REPRICE_CONFIG 0.004124 0.002
   cli/research/subjects_s1.py:57 _S1_FUTURES_COST 0.0025 | cli/research/subjects_s1.py:60 _S1_MARGIN_RATES {'high': {'BTC': 0.0002, 'ETH': 0.0004, 'SOL': 0.0004, 'XRP': 0.0004}, 'low': {'BTC': 0.0001, 'ETH': 0.0002, 'SOL': 0.0002, 'XRP': 0.0002}} | cli/research/subjects_s1.py:70 -0.4145982042798396
   cli/portfolio/revalidation.py:20 RECORD_47_RETURNS 27337 RECORD_47_SHARPE 1.5609 SHARPE_TOLERANCE 5e-05
   cli/alpha/coin_ranking.py:26 FEE 0.0005 | cli/alpha/coin_ranking.py:28 UNRECORDED_COST (bp) 40.0
   record 34's composition, tests/test_portfolio_builder.py: [(26, '"BBB": rising_prices(n, start=50.0, step=0.003, wobble=0.02),'), (122, 'res = build_combined_system(prices)'), (133, 'assert max_dd(res.net_of_cost) == pytest.approx(0.1449, abs=0.003)'), (183, 'noc_offsets.append([net[k] - turn[k] * 0.006 for k in range(n)])'), (186, 'stress15 = [book[k] - statistics.mean(turn_offsets[o][k] for o in range(cadence)) * 0.003 for k in range(n)]'), (187, 'bench = build_combined_system(prices).benchmark_net_of_cost'), (204, 'n_trials=33,')]
   records 1-16's book, cli/alpha/a1.py: [(270, 'backtest = run_backtest(book_base_returns, positions, fee_rate=0.0, periods_per_year=config.periods_per_year)')]
   reads of each cost name, by file: {('cli/portfolio/record43_book.py', 'COST_PER_SIDE'): 9, ('cli/research/subjects.py', '_B1_COST_PER_SIDE'): 26, ('cli/research/subjects.py', '_B2_COST_PER_SIDE'): 17, ('cli/research/subjects.py', '_B4_CARRY_RATE'): 6, ('cli/research/subjects.py', '_P1_REPRICE_CONFIG'): 1, ('cli/research/subjects.py', '_RECORD33_CONFIG'): 1, ('cli/research/subjects.py', '_RECORD44_CONFIG'): 2, ('cli/research/subjects_c3.py', '_B2_COST_PER_SIDE'): 2, ('cli/research/subjects_c3.py', '_RECORD33_CONFIG'): 1, ('cli/research/subjects_s1.py', '_RECORD44_CONFIG'): 12, ('cli/research/subjects_s1.py', '_S1_FUTURES_COST'): 2}
4. the spot table, cli/costs/fees.py:9 SPOT_FEE_TIERS rows 1 and 6 (min volume, maker, taker): (0, 0.004, 0.008) (100000, 0.0012, 0.0025)
   futures, docs/reference/kraken-fee-schedule.md: [(62, '| 6 | 0.0075% | 0.0275% | | Pro 3 | −0.0060% | 0.0135% |')]
   Tier 6, by arithmetic (spot 0.0012 maker, 0.0025 taker; futures 0.000275 taker) beside Tier 1
   spot 0.006 as fee + headroom: Tier 1 0.006 | maker 0.0031999999999999997 taker 0.0045000000000000005 | x1.5 stress maker 0.0048 taker 0.006750000000000001 | x2 maker 0.0063999999999999994 taker 0.009000000000000001
   spot 0.006 as 1.5 x the maker fee (rejected): maker 0.0018 taker 0.00375
   record 64's fee 0.004124 as a blend: taker share 0.030999999999999993 | Tier 6 blend fee 0.0012402999999999997 | sum with 0.0020 0.0032402999999999998
   futures short part 0.0025 = taker 0.0005 + 0.0020: 0.0025 | Tier 6 0.002275 | R1 fee 0.0005 -> Tier 6 0.000275
5. outside the scope
   records 1-16, cost_pass: {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1, 11: 1, 12: 1, 13: 1, 14: 1, 15: 1, 16: 1}
   records 17-32 and 35-42, run_ref: [('docs/research/07.phase4-a1-cost-reality.md', 8), ('docs/research/09.phase4-a2-results.md', 8), ('iter-072 trial35_two_sleeve.py', 1), ('iter-074 a2_4h_run.py + a2_4h_verify.py + a2_4h_seeds.py', 4), ('iter-075 a2_cadence_run.py + a2_cadence_write.py', 3)]
   the scripts 35-42's run_ref names, and the commits on any ref that hold one: {'a2_4h_run.py': 0, 'a2_4h_seeds.py': 0, 'a2_4h_verify.py': 0, 'a2_cadence_run.py': 0, 'a2_cadence_write.py': 0, 'trial35_two_sleeve.py': 0}
   the readings whose replay D7's move would re-run, and the sets each reads: {1: ('b2-arm-a-bar', ['derivatives-funding', 'ohlc-rolling']), 2: ('b2-liq-tape-reading', ['liquidations-frozen', 'ohlc-rolling']), 3: ('b2-signal-reading', ['derivatives-funding', 'derivatives-oi', 'liquidations-daily', 'ohlc-full']), 4: ('b2-second-signal-reading', ['derivatives-oi', 'liquidations-daily', 'ohlc-full']), 5: ('b2-rerisk-reading', ['derivatives-funding', 'derivatives-oi', 'liquidations-daily', 'ohlc-full']), 6: ('b4-leg-reading', ['ohlc-full'])}
   record 59: ohlc-rolling as of 2026-10-10 | span ['2013-09-10 20:00:00+00:00', '2026-10-10 20:00:00+00:00'] | {'primary_returns': 11416, 'unseen_returns': 1158}
   record 63: ohlc-rolling as of 2026-10-27 | span ['2013-09-10 00:00:00+00:00', '2026-10-27 20:00:00+00:00'] | {'slice_returns': 659, 'in_sample_returns': 27337}
   record 66: ohlc-rolling as of 2026-11-29 | span ['2013-09-10 00:00:00+00:00', '2026-11-29 20:00:00+00:00'] | {'slice_returns': 857, 'in_sample_returns': 27337}
6. the frozen module, cli/research/subjects.py
   top-level statements 306 (the frozen test's CEILING 306) over 4887 lines of 5614 | the 18 in-scope subjects' builds, rules and keys reach 174 statements over 2589 lines
   of them reading a cost name: 21
   sibling modules' imports of the frozen module: none by the frozen test; the frozen subjects in scope and their builds: {33: '_build_combined:192', 45: '_build_b1_conditioning:674', 46: '_build_b1_window_only:684', 48: '_build_b1_hourly_rv:971', 49: '_build_b1_volume_confirmation:1329', 50: '_build_b1_hourly_exit:1667', 51: '_build_b2_funding_derisk_full:1922', 52: '_build_b2_oi_derisk:2246', 53: '_build_b2_ratio_derisk:2290', 54: '_build_b2_liq_derisk:2334', 55: '_build_b2_liq_reentry:2692', 56: '_build_b2_funding_reentry:2740', 57: '_build_b2_liq_z3_derisk:2415', 58: '_build_b4_ratio_legs:3615', 60: '_build_b3_rank_tilt:4331', 61: '_build_b3_tilt_slow:4492', 62: '_build_b3_btc_overlay:4598', 64: '_build_p1_reprice:4979'}
7. the side sets' reads, by the line that aligns each to the price closes
   cli/alpha/b2.py:88-89: def close_grid(union_ts: list[datetime]) -> list[datetime]: | return [t + _BOUNDARY for t in union_ts[:-1]]
   cli/alpha/b2.py:131-134: ) | closes = close_grid(union_ts) | # The as-of over print indices, so the bound below reads the hour of the print each close takes. | latest = align_asof(normalised, list(range(len(normalised))), closes)
   cli/alpha/b2.py:204-208: rows = align_asof(oi_ts, list(range(len(oi_ts))), marks) | grid = [None if j is None or oi_ts[j] <= g - _BOUNDARY else levels[j] for j, g in zip(rows, marks)] | values = dict(zip(marks, feature(grid))) | out = [values.get(c) for c in close_grid(union_ts)] | logger.debug(
   cli/alpha/b2.py:365-367: # The latest day a close has seen end is the one before the day the close falls in. | days = [(c - first) // _DAY - 1 for c in close_grid(union_ts)] | return [zscores[k] if 0 <= k < len(grid) else None for k in days]
   cli/alpha/c3.py:55-56: def lagged[T](by_day: dict[date, T], grid: list[datetime]) -> list[T | None]: | return [by_day.get(stamp.date() - timedelta(days=LAG_DAYS)) for stamp in grid]
   S1's funding window, cli/research/subjects_s1.py ['window = (h4_ts[0].isoformat(sep=" "), (h4_ts[-1] + timedelta(hours=4, seconds=-1)).isoformat(sep=" "))']
8. the seven earlier records: stored metrics and the tests that pin them, each found by name in its file
   33: 21 metric keys; pinned at ['tests/test_research_control.py:74', 'tests/test_portfolio_builder.py:110']
      ['ann_return', 'ann_vol', 'benchmark_max_drawdown', 'benchmark_sharpe_full', 'cap_breach_bars', 'capped_only_sharpe', 'cost_stress_1_5x_bench', 'cost_stress_1_5x_sharpe', 'cost_stress_2x_bench', 'cost_stress_2x_max_drawdown', 'cost_stress_2x_sharpe', 'governor_occupancy', 'max_drawdown', 'max_precap_exposure', 'mean_outperformance_per_bar', 'sharpe_full', 'sharpe_post_warmup', 'spa_p_bench_beats_book', 'spa_p_book_beats_bench', 'worst_slice_n_book_smaller_dd', 'worst_slice_n_slices']
   34: 19 metric keys; pinned at ['tests/test_portfolio_builder.py:140']
      ['ann_sharpe_noc', 'ann_sharpe_noc_postwarmup', 'cost_stress_1_5x_sharpe_ann', 'cost_stress_pass', 'decisive_start', 'dsr', 'dsr_pass', 'max_drawdown', 'n_resamples', 'n_slices_book_smaller_drawdown', 'n_slices_compared', 'passes', 'per_period_sharpe', 'spa_p_value_decisive', 'spa_p_value_full', 'spa_pass', 'var_trials', 'worst_slice_book_sharpe_2014_absolute', 'worst_slice_relative_pass']
   43: 35 metric keys; pinned at ['tests/test_record43_book.py:154', 'tests/test_record43_book.py:202']
      ['ann_sharpe_noc', 'ann_sharpe_noc_decisive', 'bench4h_sharpe_decisive', 'bench4h_sharpe_full', 'cap_breach_bars', 'cost_stress_1_5x_sharpe_ann', 'cost_stress_2x_sharpe_ann', 'cost_stress_pass', 'criterion_dd_aware', 'criterion_sharpe_primary', 'decisive_start', 'dsr', 'dsr_pass', 'fixed_third_counterfactual_sharpe_ann', 'governor_engaged_bars', 'maxdd', 'maxdd_pre_governor', 'n_resamples', 'passes', 'per_period_sharpe_4h', 'record33_maxdd', 'record33_sharpe_full', 'spa_grid_b102_s1234', 'spa_grid_b102_s42', 'spa_grid_b102_s7', 'spa_grid_b30_s1234', 'spa_grid_b30_s7', 'spa_p_decisive', 'spa_p_full', 'spa_pass', 'spot_drag_pct_yr', 'var_trials_4h', 'weight_warmup_bars', 'weight_zero_vol_fallback_bars', 'worst_slice_relative_pass']
   44: 32 metric keys; pinned at ['tests/test_record44_legs.py:50', 'tests/test_research_control.py:51', 'tests/test_record43_book.py:202']
      ['ann_sharpe_noc', 'ann_sharpe_noc_decisive', 'bench4h_sharpe_decisive', 'bench4h_sharpe_full', 'cap_breach_bars', 'cost_stress_1_5x_sharpe_ann', 'cost_stress_2x_sharpe_ann', 'cost_stress_pass', 'criterion_dd_aware', 'criterion_sharpe_primary', 'decisive_start', 'dsr', 'dsr_pass', 'governor_engaged_bars', 'incumbent_trial43_maxdd', 'incumbent_trial43_sharpe', 'maxdd', 'maxdd_pre_governor', 'n_resamples', 'passes', 'per_period_sharpe_4h', 'spa_grid_b102_s1234', 'spa_grid_b102_s42', 'spa_grid_b102_s7', 'spa_grid_b30_s1234', 'spa_grid_b30_s7', 'spa_p_decisive', 'spa_p_full', 'spa_pass', 'spot_drag_pct_yr', 'var_trials_4h', 'worst_slice_relative_pass']
   45: 35 metric keys; pinned at ['tests/test_b1_records_reproduce.py:65']
      ['ann_sharpe_noc', 'ann_sharpe_noc_decisive', 'arm_a_ann_sharpe_noc', 'arm_a_ann_sharpe_noc_decisive', 'arm_a_max_drawdown', 'arm_a_spot_drag_pct_yr', 'benchmark_ann_sharpe_noc', 'benchmark_ann_sharpe_noc_decisive', 'cost_stress_pass', 'decisive_start', 'dsr_corrected', 'dsr_pass', 'gated_per_year', 'head_to_head_mean_outperf_2016', 'head_to_head_spa_p_2016', 'head_to_head_spa_p_full', 'max_drawdown', 'n_resamples', 'passes', 'per_period_sharpe_4h', 'scaled_per_year', 'spa_p_decisive_b102', 'spa_p_decisive_b30', 'spa_p_full', 'spa_p_seed1234', 'spa_p_seed7', 'spa_pass', 'spot_drag_pct_yr', 'stamps_held', 'stamps_positions_differ', 'stamps_scaled', 'turnover_a', 'turnover_b', 'turnover_reduction_pct', 'worst_slice_relative_pass']
   46: 35 metric keys; pinned at ['tests/test_b1_records_reproduce.py:65']
      ['ann_sharpe_noc', 'ann_sharpe_noc_decisive', 'arm_a_ann_sharpe_noc', 'arm_a_ann_sharpe_noc_decisive', 'arm_a_max_drawdown', 'arm_a_spot_drag_pct_yr', 'benchmark_ann_sharpe_noc', 'benchmark_ann_sharpe_noc_decisive', 'cost_stress_pass', 'decisive_start', 'dsr_corrected', 'dsr_pass', 'gated_per_year', 'head_to_head_mean_outperf_2016', 'head_to_head_spa_p_2016', 'head_to_head_spa_p_full', 'max_drawdown', 'n_resamples', 'passes', 'per_period_sharpe_4h', 'scaled_per_year', 'spa_p_decisive_b102', 'spa_p_decisive_b30', 'spa_p_full', 'spa_p_seed1234', 'spa_p_seed7', 'spa_pass', 'spot_drag_pct_yr', 'stamps_held', 'stamps_positions_differ', 'stamps_scaled', 'turnover_a', 'turnover_b', 'turnover_reduction_pct', 'worst_slice_relative_pass']
   47: 42 metric keys; pinned at ['tests/test_record47_identity.py:37', 'tests/test_crossfreq_system.py:470']
      ['ann_sharpe_noc', 'ann_sharpe_noc_decisive', 'basket_legs', 'bench4h_sharpe_decisive', 'bench4h_sharpe_full', 'btc_legs_at_structural_zero', 'btc_only_stamps_daily', 'btc_only_stamps_h4', 'cap_breach_bars', 'cost_stress_1_5x_sharpe_ann', 'cost_stress_2x_sharpe_ann', 'cost_stress_pass', 'criterion_identity', 'daily_union_bars', 'decisive_start', 'dsr', 'dsr_pass', 'eur_targets_max_abs_diff_vs_record44', 'governed_net_max_abs_diff_vs_record44', 'governor_engaged_bars', 'h4_union_bars', 'incumbent_trial44_maxdd', 'incumbent_trial44_sharpe', 'maxdd', 'maxdd_pre_governor', 'model_assets', 'n_bars_compared_4h', 'n_resamples', 'n_target_rows_compared', 'passes', 'per_period_sharpe_4h', 'spa_grid_b102_s1234', 'spa_grid_b102_s42', 'spa_grid_b102_s7', 'spa_grid_b30_s1234', 'spa_grid_b30_s7', 'spa_p_decisive', 'spa_p_full', 'spa_pass', 'ungoverned_net_max_abs_diff_vs_record44', 'var_trials_4h', 'worst_slice_relative_pass']
   record 34's stored figures: {'ann_sharpe_noc': 1.3798, 'ann_sharpe_noc_postwarmup': 1.4159, 'cost_stress_1_5x_sharpe_ann': 1.2865, 'cost_stress_pass': 1, 'decisive_start': 230, 'dsr': 0.99984, 'dsr_pass': 1, 'max_drawdown': 0.1578, 'n_resamples': 2000, 'n_slices_book_smaller_drawdown': 5, 'n_slices_compared': 11, 'passes': 1, 'per_period_sharpe': 0.0722, 'spa_p_value_decisive': 0.007, 'spa_p_value_full': 0.008, 'spa_pass': 1, 'var_trials': 8.086366e-05, 'worst_slice_book_sharpe_2014_absolute': -0.1108, 'worst_slice_relative_pass': 1}
   records 44 and 47: keys shared 27 | differing [] | 47's {'criterion_identity': 1, 'governed_net_max_abs_diff_vs_record44': 0.0, 'incumbent_trial44_sharpe': 1.5609} | 43's {'record33_sharpe_full': 1.3263, 'record33_maxdd': 0.1449} | 44's {'incumbent_trial43_sharpe': 1.5366, 'incumbent_trial43_maxdd': 0.1331}
   record 44's legs build their own config, cli/portfolio/record44_legs.py: [(53, 'assets = CrossfreqSystemConfig().assets'), (66, 'assets = CrossfreqSystemConfig().assets'), (133, 'config = CrossfreqSystemConfig()'), (136, 'bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=config.cost_per_side)')]
   the 15m set record 45 reads, from reading 7: ['2013-09-10 23:45:00+00:00', '2026-03-31 23:45:00+00:00']
   the nightly's in-scope replays listed: 14 summing 4750 s; its timeout default 10800 s; RETIRED holds 17 of the 18 frozen in-scope subjects
   two columns a reading, over the nightly's 8 workers, those 14 alone (s): 1187.5
9. what the tree says the spot 0.006 holds, each line found by git grep
   docs/research/14.phase6-decisions.md:107: ... correction runs opposite to the first draft. `0.006/side` is **not** a fee: spec `00036` and the Phase-5 runbook decompose it as **tier-1 maker 0.40 % × 1.5 — 40 bps of maker fee plus 20 bps of explicit "spread/slippage headroom"**, with the runbook stating outright that [[T0014]] exists to *replace that headroom guess*. Measured, the guess is **5–10× too l...
   docs/specs/00036-combined-system-builder-design.md:24: ...    spot_fee_per_side: float = 0.006      # tier-1 maker x1.5 = 40bps fee + 20bps headroom;...
   docs/research/06.phase4-a1-results.md:30: ...- **Cost stress**: the honest **per-asset net-position turnover** each period × **1.5× Tier-1 maker fee (0.60 %)** — not a book-level under-count. **Regime slices**: calendar years (zero-variance warm-up / fully-gated-out years are skipped — the book took no risk there). **DSR** `var_tr...
   cli/portfolio/crossfreq_system.py:89: ...    # 0.0040 + 0.0020 is bit-exactly the registered 0.006 basis. The measured spread is what the...
   docs/reference/derivations/tier-6-readings.md:22: ...- **The rail needs a dear spot fee.** At Tier 6 spot costs 0.0014 a side, its maker rate and 0.0002 of spread as `futures-rail.md` priced the other tiers. The rail's own formula then moves the funding limit from 14.57 % a year to 3.20 %, and it holds 13.7 % o...
   docs/specs/00154-cost-basis-repricing-design.md:102: ...- **What the terms cover.** `fee_per_side` is the venue's trade fee on a fill, maker 0.0040 or taker 0.0080 a side, blended over the share of each; the 2 bps margin-opening fee and the rollover stay outside it and outside the book, as today. `spread_per_side` is what an order gives up against the mid at its post — ...
   docs/research/14.phase6-decisions.md:1275: ...does the 0.0020 spread allowance stand? The box measured fees, not spread. Its fills were 97% maker, so 0.0020 a side is likely generous." Answered, verbatim: "0.0020 stands (Recommended)". Asked: "Only if you pick a (b) row: does the new record settle the §12 cost-basis question, or does it stay open until rung 3's fills are measured?" Answered, verbatim: "...
   docs/specs/00154-cost-basis-repricing-design.md:120: ...pick (a): does the 0.0020 spread allowance stand? The box measured fees, not spread. Its fills were 97% maker, so 0.0020 a side is likely generous.", answered "0.0020 stands (Recommended)". The candidate `a-rung2-box`, its source the tracking report over rung 2's box, 2026-10-05 to 2026-11-01: `fee_per_side=0.004124`, candidate (a)'s fee term to six decimals...
   docs/specs/00177-short-side-trial-design.md:143: ...ays spot at 0.006 a side. The short part trades at **0.0025 a side**: Kraken futures' tier-1 taker fee 0.05 % as read from its public pages on 2026-12-11, plus the registered 0.0020 spread allowance — every futures fill priced as a taker crossing the spread the spot convention allows. No borrow....
   docs/specs/00177-short-side-trial-design.md:139: ...The same position path with every turnover at the registered 0.006 a side (`CrossfreqSystemConfig`: fee 0.0040, spread 0.0020) and each asset's short part paying `shortfall_carry` (`cli/alpha/b4.py`) at rates written into the trial's module, charged every bar it is held and once more on each increas...
   docs/specs/00180-coin-ranking-trial-design.md:117: ...- **Fee**: 5 bp a side, Kraken's futures taker fee at its lowest tier. No discount, rebate or maker fill is assumed....
   cli/portfolio/record43_book.py:71: ...NOT ported, and deliberately: the REST of `crossfreq_stage2.py` — the ratified kill bar it exists...
   docs/research/10.phase4-decisions.md:264: ...  1. **Open for search, no re-look** — the window's one look is spent (`docs/research/13.phase5-holdout-ledger.md`), so its bars are in-sample data: a search may read them through `ohlc-rolling`; no result on the window is reported as holdout or out-of-sample evidence; the adopted system is never re-evaluated on it; `data/ohlc-holdout-2026-07-10` ...
   docs/research/10.phase4-decisions.md:1374: ...y registered trial as it ran.** The rail, the resting orders and the dated futures change in their fee constants alone; the new-listing check stops on a count. A trial re-run at a new cost takes the owner's word, which this is not. Chosen....
   docs/research/10.phase4-decisions.md:1375: ...  2. **Re-run the registered trials at Tier 6 as well.** It would say whether a rejected trial passes at the lower fee, but it reads spent looks again at a new cost, and the panel of 2026-12-16 found that lower fees rescue no rejected trial (`[iter-221]`)....
   docs/specs/00035-combination-trial-design.md:49: ...**ADOPT iff**: (a) QA-1/2/3 pass; (b) combined net-of-cost maxDD ≤ 15 % (the §10 budget); (c) combined net-of-cost Sharpe ≥ the benchmark's 1.2455 (point, Sharpe-primary per §9 precedent); (d) both-di...
10. each record's per-side cost, registered -> Tier 6 maker column | taker column (fee moved, the rest kept)
   33 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 60 61 62 65 (spot): 0.006 -> 0.0032 | 0.0045; x1.5 0.0048 | 0.00675; x2 0.0064 | 0.009
   34 stress extra, half the base: 0.003 -> 0.0016 | 0.00225
   58 spot, its carry rate 0.0002 kept: 0.006 -> 0.0032 | 0.0045; x1.5 0.0048 | 0.00675; x2 0.0064 | 0.009
   64 fee blend + 0.0020: 0.006124 -> 0.0032403 | 0.0045; x1.5 0.00486045 | 0.00675; x2 0.0064806 | 0.009
   67 68 long part, margin figures' spot: 0.006 -> 0.0032 | 0.0045; x1.5 0.0048 | 0.00675; x2 0.0064 | 0.009
   67 68 short part, futures taker + 0.0020: 0.0025 -> 0.002275 | 0.002275; x1.5 0.0034125 | 0.0034125; x2 0.00455 | 0.00455
   69 fee alone, crossing and funding kept: 0.0005 -> 0.000275 | 0.000275; x1.5 0.0004125 | 0.0004125; x2 0.00055 | 0.00055
11. what each record's own spec says of its spot cost: counts of the split's words, and the first line holding one
   33 00035-combination-trial-design.md: none
   34 00037 at 93d5e8a4d: none
   43 00038-cross-frequency-combination-design.md: none
   44 00038-cross-frequency-combination-design.md: none
   45 00045-b1-seasonality-conditioning-design.md: none
   46 00045-b1-seasonality-conditioning-design.md: none
   47 00095-twelve-leg-deployable-design.md: none
   48 00132-b1-hourly-rv-weights-design.md: none
   49 00134-b1-volume-confirmation-design.md: none
   50 00135-b1-hourly-channel-exits-design.md: none
   51 00137-b2-trial-2-ohlc-full-design.md: {'0.0040': 2} | ...AVAX AVAXUSDT: rows 6322, first 2020-09-22T16:00:00.004000+00:00, last 2026-06-30T16:00:00.005000+00:00; inside the window 6049, last inside 2026-03-31T16:00:00+00:00, after the window 273; per year {2020: 301,...
   52 00138-b2-three-overlays-design.md: none
   53 00138-b2-three-overlays-design.md: none
   54 00138-b2-three-overlays-design.md: none
   55 00139-b2-reentries-design.md: none
   56 00139-b2-reentries-design.md: none
   57 00143-b2-liq-derisk-threshold-design.md: none
   58 00144-b4-ratio-legs-design.md: none
   60 00147-b3-rank-tilt-design.md: none
   61 00148-b3-tilt-slow-design.md: none
   62 00149-b3-btc-overlay-design.md: none
   64 00154-cost-basis-repricing-design.md: {'0.0040': 11, '0.0020': 12, 'headroom': 3} | ...e over a symlink to the main checkout's `data/ohlc-full`, read-only. Every book below is built at the registered basis, 0.0040 + 0.0020 a side, or at its two registered stress rungs ×1.5 and ×2.0; none at a candidate rate (D9)....
   65 00165-c3-trial-1-asopr-reentry-design.md: none
   67 00177-short-side-trial-design.md: {'0.0040': 2, '0.0020': 2} | ...SOL SOLUSDT 6151 prints 2020-09-13 16:00:00.004000+00:00 -> 2026-03-31 16:00:00+00:00 hours apart [2, 4, 8] first funded index 15186...
   68 00179-short-side-hold-design.md: none
   69 00180-coin-ranking-trial-design.md: none
end 2026-12-18T16:40:00+00:00
```
What the output settles, each line read from it:
- **The 19 replay at HEAD.** The nightly of 2026-12-18 reports `20376 passed, 13 skipped`, `failed []`, `errors []`, `data_gated_skipped []`, and zero files a replay reads differ to HEAD; `tests/test_registry_replay.py::test_every_record_past_47_replays_at_head` covers each of 48–69 and requires equality, no tolerance.
- **Every price set ends by 2026-03-31.** `ohlc-full` at 20:00 (4h), 23:00 (hourly, 48 and 50) or 00:00 (daily, 65); `kraken-usd-daily` at 2026-03-31 00:00 and `kraken-futures-panel` at 23:00 (69); the `ohlc-15m` set 45 reads at 23:45 (reading 7's block). Four side sets reach past it, D10's subject: `derivatives-funding` to 2026-06-30 16:00 (51, 56), `derivatives-oi` to 2026-07-22 23:55 (52, 53), `liquidations-daily` to 2026-10-20 (54, 55, 57) and `btc-onchain-20261124T162656Z` to 2026-11-23 (65). Records 67 and 68 read their funding through 2026-03-31 16:00. Records 33–46 carry no datasets block; their pins read `data/ohlc-full`, and 45's also `data/ohlc-15m`.
- **Every registered spot cost is 0.006 a side but one**: record 64's, 0.004124 + 0.0020 (`cli/research/subjects.py:4976`). The futures costs are S1's short part, 0.0025 (`cli/research/subjects_s1.py:57`), and R1's fee, 0.0005 (`cli/alpha/coin_ranking.py:26`); the costs that are no fee are B4's carry rate 0.0002 (`cli/research/subjects.py:3369`), S1's margin rates (`cli/research/subjects_s1.py:60`), R1's crossing with its 40 bp stand-in (`cli/alpha/coin_ranking.py:28`), and funding.
- **Two records' own specs split the 0.006, the same way** (items 9 and 11): 00154, record 64's, "the registered basis, 0.0040 + 0.0020 a side"; and 00177, record 67's, "the registered 0.006 a side (`CrossfreqSystemConfig`: fee 0.0040, spread 0.0020)", whose short part adds "the registered 0.0020 spread allowance". Item 11's other hits are timestamps' digits, in 00137 and 00177. The specs of the other records that price spot at 0.006 name it unsplit.
- **The frozen module holds 18 of the 26 builds** (item 6), whose builds, rules and keys reach 174 of its 306 top-level statements.
## Operating model
One machine, `zcrypto-ops`, and one session at a time. The plan's dispatched tasks run in the branch's worktree on synthetic series alone. The controller's runs — D7's move proof, D8's new pins, D5's controls and the 26 readings — run in the branch's worktree at a clean commit, reading `data/ohlc-full`, `data/ohlc-15m`, `data/derivatives-funding`, `data/derivatives-oi`, `data/liquidations-daily`, `data/btc-onchain-20261124T162656Z`, `data/kraken-usd-daily` and `data/kraken-futures-panel`, each through a plain symlink to the main checkout's set, which the code only reads, unlinked before the worktree goes and the main checkout's `data/` listing read after. D7's move proof alone also links `data/ohlc-rolling` and `data/liquidations-frozen`, which the replays of records 59 and 63 and readings 1 and 2 read (items 2, 5), as the nightly does each night; no Tier 6 reading reads either, and `data/ohlc-holdout-*` is never linked. Shared state, one writer: `docs/reference/reading-ledger.jsonl`, appended by `zcrypto research eval --reading` alone, once a reading, in D1's table order, each line's `prev_hash` the line before's `record_hash`, so the 26 appends are one chain from the ledger's next id. A reading's unit is that one line, identified by its `reading_id` and `record_hash`; its subject `tier6-<id>` names the record it reads, its invocation the sets, and its `commit` the tree. A reading appends only after its control (D5) has passed at a commit whose code its own equals, and the controller's run is one blocking command a reading. The chain is the branch's: if a reading lands on `develop` before this branch merges, the 26 are run again on the new tip, never re-chained by hand. `docs/reference/trial-registry.jsonl` is not written; `--register` never runs, so the main checkout's `.local/trial-attempts.jsonl` gets nothing (`cli/research/command.py` opens it under `if register:` alone). No set is written, frozen or pushed; no daemon, timer, venue endpoint or live engine is touched; the engine, its targets and rung 3 read nothing this spec adds.
## D1 — the scope, 26 records
Decides: the 26 records below, a closed list; the plan's fixture is this table, one row a record. They are the 19 that replay at HEAD and the seven earlier records whose code exists at HEAD and whose stored figures a test pins. Each row's cost is D3's; "m \| t" is the maker column and the taker column. Rejected: the owner's whole span, 1–47 with the 19 — the owner said "if possible", and D2 gives each record left out its reason; the seven are the part of 1–47 that is possible now, so they run with the 19 rather than after them.
| id | family, n, verdict | spec | code path at HEAD | control | sets read, last stamp | per side, registered → m \| t |
|---|---|---|---|---|---|---|
| 33 | P1, 1, adopt | 00035 | `record33-combined`, `_build_combined` (`cli/research/subjects.py:192`), `build_combined_system` at `_RECORD33_CONFIG` | `tests/test_research_control.py:74`, `tests/test_portfolio_builder.py:110` | `ohlc-full` daily | 0.006 → 0.0032 \| 0.0045 |
| 34 | A1, 33, adopt | 00037 at `93d5e8a4d` | the composition in `tests/test_portfolio_builder.py:140`'s body (lines 183, 186, 187, 204), `a1_kill_bar(n_trials=33)` | `tests/test_portfolio_builder.py:140` | `ohlc-full` | 0.006 → 0.0032 \| 0.0045; stress extra 0.003 → 0.0016 \| 0.00225 |
| 43 | P1, 3, adopt | 00038 | `rederive_record43_book`, `record44_stress_axis` (`cli/portfolio/record43_book.py`, `COST_PER_SIDE` at `:116`) | `tests/test_record43_book.py:154`, `:202` | `ohlc-full` daily and 4h | 0.006 → 0.0032 \| 0.0045 |
| 44 | P1, 4, adopt | 00038 | `rederive_record44_legs` (`cli/portfolio/record44_legs.py`, its config built at `:133`) | `tests/test_record44_legs.py:50`, `tests/test_research_control.py:51`, `tests/test_record43_book.py:202` | `ohlc-full` daily and 4h | 0.006 → 0.0032 \| 0.0045 |
| 45 | B1, 1, reject | 00045 | `b1-conditioning`, `_build_b1_conditioning` (`subjects.py:674`) | `tests/test_b1_records_reproduce.py:65` | `ohlc-full`; `ohlc-15m` 2026-03-31 23:45 | 0.006 → 0.0032 \| 0.0045 |
| 46 | B1, 2, reject | 00045 | `b1-window-only`, `_build_b1_window_only` (`subjects.py:684`) | `tests/test_b1_records_reproduce.py:65` | `ohlc-full` | 0.006 → 0.0032 \| 0.0045 |
| 47 | P1, 5, adopt | 00095 | the twelve-leg engine path and record 44's book, `build_crossfreq_system_fast` at `_RECORD44_CONFIG`; record 44's legs | `tests/test_record47_identity.py:37`, `tests/test_crossfreq_system.py:470` | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045 |
| 48 | B1, 3, park | 00132 | `b1-hourly-rv` (`subjects.py:971`) | its replay | `ohlc-full` 2026-03-31 23:00 | 0.006 → 0.0032 \| 0.0045 |
| 49 | B1, 4, reject | 00134 | `b1-volume-confirmation` (`subjects.py:1329`) | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045 |
| 50 | B1, 5, reject | 00135 | `b1-hourly-channel-exits` (`subjects.py:1667`) | its replay | `ohlc-full` 2026-03-31 23:00 | 0.006 → 0.0032 \| 0.0045 |
| 51 | B2, 1, reject | 00137 | `b2-funding-derisk-full` (`subjects.py:1922`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-funding` 2026-06-30 16:00 | 0.006 → 0.0032 \| 0.0045 |
| 52 | B2, 2, reject | 00138 | `b2-oi-derisk` (`subjects.py:2246`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-oi` 2026-07-22 23:55 | 0.006 → 0.0032 \| 0.0045 |
| 53 | B2, 3, reject | 00138 | `b2-ratio-derisk` (`subjects.py:2290`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-oi` 2026-07-22 23:55 | 0.006 → 0.0032 \| 0.0045 |
| 54 | B2, 4, reject | 00138 | `b2-liq-derisk` (`subjects.py:2334`) | its replay | `ohlc-full` 2026-03-31 20:00; `liquidations-daily` 2026-10-20 | 0.006 → 0.0032 \| 0.0045 |
| 55 | B2, 5, reject | 00139 | `b2-liq-reentry` (`subjects.py:2692`) | its replay | `ohlc-full` 2026-03-31 20:00; `liquidations-daily` 2026-10-20 | 0.006 → 0.0032 \| 0.0045 |
| 56 | B2, 6, reject | 00139 | `b2-funding-reentry` (`subjects.py:2740`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-funding` 2026-06-30 16:00 | 0.006 → 0.0032 \| 0.0045 |
| 57 | B2, 7, reject | 00143 | `b2-liq-z3-derisk` (`subjects.py:2415`) | its replay | `ohlc-full` 2026-03-31 20:00; `liquidations-daily` 2026-10-20 | 0.006 → 0.0032 \| 0.0045 |
| 58 | B4, 1, reject | 00144 | `b4-ratio-legs` (`subjects.py:3615`) | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045; carry rate 0.0002 kept |
| 60 | B3, 1, reject | 00147 | `b3-rank-tilt` (`subjects.py:4331`) | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045 |
| 61 | B3, 2, reject | 00148 | `b3-tilt-slow` (`subjects.py:4492`) | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045 |
| 62 | B3, 3, reject | 00149 | `b3-btc-overlay` (`subjects.py:4598`) | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006 → 0.0032 \| 0.0045 |
| 64 | P1, 7, adopt | 00154 | `p1-reprice` (`subjects.py:4979`), `repricing_metrics` | its replay | `ohlc-full` 2026-03-31 20:00 | 0.006124 → 0.0032403 \| 0.0045 |
| 65 | C3, 1, reject | 00165 | `c3-asopr-reentry` (`cli/research/subjects_c3.py`) | its replay | `ohlc-full` daily 2026-03-31 00:00; `btc-onchain-20261124T162656Z` 2026-11-23 | 0.006 → 0.0032 \| 0.0045 |
| 67 | S1, 1, reject | 00177 | `s1-short-futures` (`cli/research/subjects_s1.py`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-funding` 2026-03-31 16:00 | long 0.006 → 0.0032 \| 0.0045; short 0.0025 → 0.002275 \| 0.002275 |
| 68 | S1, 2, reject | 00179 | `s1-hold-futures` (`cli/research/subjects_s1.py`) | its replay | `ohlc-full` 2026-03-31 20:00; `derivatives-funding` 2026-03-31 16:00 | long 0.006 → 0.0032 \| 0.0045; short 0.0025 → 0.002275 \| 0.002275 |
| 69 | R1, 1, reject | 00180 | `r1-coin-ranking` (`cli/research/subjects_r1.py`, `cli/alpha/coin_ranking.py`) | its replay | `kraken-usd-daily` 2026-03-31 00:00; `kraken-futures-panel` 2026-03-31 23:00 | fee 0.0005 → 0.000275, one column |
## D2 — what stays out, each with its reason
Decides:
- **1–16.** Their returns, SPA and DSR carry no fee — `cli/alpha/a1.py:270` runs the book with `fee_rate=0.0` — and their one fee-sensitive figure, the cost check, already passes at the higher cost: `cost_pass` is 1 for each of the 16 (item 5). No Tier 6 figure of theirs can move.
- **17–32 and 35–42.** Their `run_ref` names a results document, for 17–32, or scripts no commit on any ref holds, for 35–42 (item 5): their drivers were never committed. They are the second batch, registered as `T0235`: a later spec rebuilds each and reads it at Tier 6 only after the rebuild reproduces its stored figures at the registered cost. Not this spec's work.
- **59, 63 and 66.** Each one's rule is scored on returns past 2026-03-31: 59 on 11416 primary returns over `ohlc-rolling` to 2026-10-10, 1158 of them its read from 2026-04-01; 63 and 66 on 659 and 857 returns of record 47's book from 2026-07-10 (item 5). This spec's readings stop at 2026-03-31 (D10). Read there, 59 would be a different rule and 63 and 66 would have no slice left; read past it, each would score at a new cost the same out-of-time returns its record scored once. Record 47's reading (D1) is the in-sample Tier 6 figure of the book 63 and 66 revalidate.
- **Rejected**, for 59, 63 and 66: the plan's reason as written, that reading `ohlc-rolling` is a holdout touch with a look budget of 0. `[iter-176]` answered that question the other way (item 9): the window's bars are in-sample data, "a search may read them through `ohlc-rolling`; no result on the window is reported as holdout or out-of-sample evidence; the adopted system is never re-evaluated on it". The three stay out, for the reason above.
## D3 — the cost: only the fee moves, by each record's own split
Decides:
- **What moves.** Only the fee part of each registered per-side cost. The spread allowance, slippage, borrow, B4's carry rate, S1's margin rates, funding, and R1's recorded crossing with its 40 bp stand-in and its `TRADE_COST` gate stay as registered.
- **The spot 0.006.** Records 64's and 67's own specs split it as 0.0040 of maker fee and 0.0020 of spread allowance; the specs of the other records that price spot at 0.006 do not split it (item 11), so this spec states their split, the same: 0.0040 of maker fee and 0.0020 of spread and slippage allowance. The tree says so wherever it splits the figure (item 9): `[iter-114]`, "`0.006/side` is **not** a fee: spec `00036` and the Phase-5 runbook decompose it as **tier-1 maker 0.40 % × 1.5 — 40 bps of maker fee plus 20 bps of explicit "spread/slippage headroom"**"; spec 00036's builder line; `CrossfreqSystemConfig`'s two terms, "0.0040 + 0.0020 is bit-exactly the registered 0.006 basis"; spec 00154's fee term; the owner's "0.0020 stands (Recommended)"; and 00177's "the registered 0.0020 spread allowance". At Tier 6 it is 0.0032 in the maker column and 0.0045 in the taker column (item 10).
- **Record 64.** Its own spec splits its cost: the fee term 0.004124 is "the venue's trade fee on a fill, maker 0.0040 or taker 0.0080 a side, blended over the share of each", from fills "97% maker" (item 9). Its taker share, (0.004124 − 0.0040) / (0.0080 − 0.0040), prints 0.030999999999999993; that blend at Tier 6 is a fee of 0.0012402999999999997, a cost of 0.0032403 a side, its first column; its taker column is 0.0045.
- **Futures.** Each futures cost in scope is a taker's by its own spec, so its fee moves to Tier 6's 0.0275 % taker in both columns. S1's short part, "Kraken futures' tier-1 taker fee 0.05 % ... plus the registered 0.0020 spread allowance", moves from 0.0025 to 0.002275; S1's long part and the spot cost inside its margin figures move as spot. R1's fee, "5 bp a side, Kraken's futures taker fee at its lowest tier. No discount, rebate or maker fill is assumed.", moves from 0.0005 to 0.000275. R1's two columns coincide, so its reading stores one, under `taker_` (D4).
- **Stress rungs** keep their multiple of what they multiplied as registered: the whole per-side cost in a spot book (×1.5 → 0.0048 \| 0.00675, ×2 → 0.0064 \| 0.009), half the base in record 34's stress extra (0.0016 \| 0.00225), B4's carry rate scaled as `_b4_net` scales it.
- **Rejected:** the plan's worked example, 1.5 × 0.0012 = 0.0018 (0.00375 at the taker fee, item 4). It reads the 0.006 as a multiple of the fee — its A1 origin, a stress of "1.5× Tier-1 maker fee (0.60 %)" (item 9) — and so moves 0.0014 of the 0.0020 allowance with the fee, which the plan's own "the spread allowance ... stay as registered" forbids and the owner's 0.0020 ruling keeps. At Tier 1 the two readings give the same 0.006; they part only at a new tier, so the choice is this spec's. It went to the owner with the spec, in the coordinator's message of 2026-12-18T16:42:28Z — the spot books at 0.32 % per side at the Tier 6 maker fee and 0.45 % at taker, the 0.20 % spread allowance kept; the question: approve spec 00181, the 26 trials read at Tier 6 with the spread kept, and the frozen module split as the first task — and the owner answered by 16:48:02Z, verbatim: "and a "yes" to the earlier question about spec 00181".
- **Rejected:** Tier 6's flat maker for record 64, 0.0032: it is record 47's first column exactly, so 64's reading would repeat 47's and drop the one thing record 64 measured.
- **Rejected:** a stress that multiplies the fee alone: a rung tests the cost the book pays, and the allowance is part of it.
## D4 — readings, never trials
Decides:
- **Subjects.** Twenty-six ruleless subjects, `tier6-<id>` (`tier6-33` … `tier6-69`), in a new `cli/research/subjects_tier6.py`, whose `TIER6_SUBJECTS` the frozen registry literal merges by a `**` entry. Each has no rule and no incumbent, its intervals and assets its record's, and `spec` this file, so each reading's `spec_hash` is this spec's sha256 and the spec is immutable from the first append (`tests/test_trial_registry_provenance.py`). Its build calls its record's own build (D5, D7) once a column.
- **Keys.** The registered keys its control reproduces (D5, D8), each twice, `maker_<key>` and `taker_<key>` (record 69 `taker_` alone); each leg of the record's own rule at each column as a 0/1 integer; and its DSR at its own `n_trials_in_family`, but record 69's, whose build computes none, R1's rule reading no kill bar. Finite numbers only: a reading's metric is a finite int or float, or a dict or list whose every leaf is one (`cli/registry/record.py`), so a dict-valued figure, which some records' rules read, is kept whole, and the rule's word is no metric. The run script computes the word the record's own rule function gives on each column's figures from the appended line, and D11's result entry quotes it; a test of the plan proves that mapping on synthetic figures.
- **Invocation.** The record's own: its dataset (`ohlc-full` for 33–64, 67 and 68, `btc-onchain-20261124T162656Z` for 65, `kraken-usd-daily` for 69), no window, no as-of, no holes accepted, no comparator, `--iteration iter-232`.
- **Nothing registered.** No registry record is added or changed and every registered verdict stands.
- **After the last append** the 26 subjects join `tests/retired_subjects.py`: CI deselects them and the nightly replays them, as it replays every reading. At two columns a reading, the 14 in-scope replays the nightly lists, 4750 s of worker time, alone add about 1187.5 s over its 8 workers to a run of 3623.42 s under its 10800 s timeout (item 8); the plan reads the real figure from the first nightly after the run.
- **Rejected:** registering each as a trial. Twenty-six trials at a cost assumed for one run, on data each record has spent its look on, would raise each family's count and could turn a reject into an adopt on a spent look — `[iter-226]`'s "it reads spent looks again at a new cost" (item 9).
- **Rejected:** one reading for all 26: one failed control would hold back the other 25, and the replay checks a reading as one line.
## D5 — the control before any Tier 6 figure
Decides: each record's run first reproduces its registered metrics at its registered cost, through the function its reading calls with the cost keyword at its default, at a commit whose code the reading's equals, on the sets of the operating model. For 48–69 the control is `tests/test_registry_replay.py::test_every_record_past_47_replays_at_head` for that record; for the seven it is their pins, named in D1's table, and D8's additions. A record whose control fails gets no reading; D11's result entry names it, the failing test and its result line. The nightly of 2026-12-18 passed every replay at a sha whose replay reads equal HEAD's (item 1); the run's own control is at the run's commit, after D7's move. Rejected: each reading computing a third, registered column and checking it at append — a third build a reading, duplicating the replay, which is the tree's one check of that equality.
## D6 — the hash rule
Decides: until this spec's sha256 is taken, nobody computes a Tier 6 return of any listed record over real data. The plan's tasks prove the code on synthetic series; the run is the first such read. D7's move proof and D8's new pins run at the registered cost over real data before the hash, which reads only figures already registered. The spec is hashed after the code's reads close and before the run, and the first append fixes it. Rejected: hashing at the run's start with the code still open — a code change after the hash would leave the spec naming a path the readings did not run.
## D7 — the builds leave the frozen module, by family
Measured (item 6): 18 of the 26 builds — 33, 45, 46, 48–58, 60–62 and 64 — live in `cli/research/subjects.py`, which `tests/test_research_subjects_frozen.py` freezes: no `cli/research/subject*.py` sibling imports it, it registers no new subject, and it binds no new top-level name, its `CEILING` 306 and its count 306. Those builds, their rules and keys reach 174 of its 306 statements over 2589 lines, and 21 of the 174 read a cost name. A Tier 6 subject cannot call them where they are.
Decides: before any Tier 6 subject, those builds leave the module the way the frozen test's docstring prescribes, "A helper a new family needs moves out to `cli/research/subject_core.py`, which lowers the ceiling below in the same commit", each subject leaving "with its family's move". B1, B2, B3 and B4 each move whole to a new `cli/research/subjects_b1.py` … `subjects_b4.py`, their preflights, reading subjects and record 59's subject with them; P1's four still there, `record44-crossfreq`, `record33-combined`, `p1-revalidation` and `p1-reprice`, move to `cli/research/subjects_p1.py`, which holds P1's later subjects; a helper two families share moves to `cli/research/subject_core.py`; the C1, C2 and engine-cost readings' subjects stay. The frozen module merges each family back by a `**` entry; `CEILING` falls by the statements moved and `FROZEN_SUBJECTS` loses the names moved; every moved body is byte-identical. A later commit makes each cost site a keyword-only parameter whose default is its registered literal. Proof, before the hash: the frozen test at the lowered ceiling; the replay of every moved record and reading, records 48–64 and readings 1–6, passing unchanged at HEAD; and the pins that call a moved subject, `tests/test_research_control.py` and `tests/test_b1_records_reproduce.py`, passing.
- **Rejected:** raising `CEILING` or adding to `FROZEN_SUBJECTS`: a guard widened.
- **Rejected:** a Tier 6 module named outside `subject*.py` that imports the frozen module: it passes the scan by its name alone, against the docstring's rule, and the frozen literal that must merge it would import it back in a cycle.
- **Rejected:** patching the module's constants at run time: the figures would come from a process state no commit holds, and the patch would reach every subject a worker runs after it.
- **Rejected:** rebuilding each book in new code: that is not the path the control proves.
## D8 — the seven: what a test pins is what is read
Measured (item 8, item 9): the seven's pins differ in reach, and a figure no test reproduces at the registered cost has no control.
Decides:
- **33.** Its pins reproduce its build's Sharpe, benchmark Sharpe and cap breaches (`tests/test_research_control.py:74`) and its Sharpe, maximum drawdown, benchmark Sharpe and governor rungs at tolerance (`tests/test_portfolio_builder.py:110`). Its rule, "**ADOPT iff**: (a) QA-1/2/3 pass; (b) combined net-of-cost maxDD ≤ 15 % (the §10 budget); (c) combined net-of-cost Sharpe ≥ the benchmark's 1.2455" (item 9), reads those figures alone, its SPA in both directions reported, no leg; leg (c)'s 1.2455 is the benchmark's figure at the registered cost (D9). Read: those figures and legs (b) and (c); its SPA and worst-slice keys are not read.
- **34.** Its pin builds the composition in the test body and asserts at tolerance. The plan lifts that composition into `cli/portfolio/record43_book.py` beside `a1_offset_mean_book`, its test calling it with the cost 0.006 and the stress extra 0.003 as keyword defaults, and tightens the test to each stored figure's own precision (1.3798, 0.99984, 0.007, 1.2865 among them, item 8). A figure that does not reproduce at its stored precision is not read.
- **43.** Its pins reproduce its counts, criterion flags, Sharpes, 4h benchmark, drawdowns and spot drag at four places and its stress anchors. Its kill bar is "NOT ported, and deliberately" (`cli/portfolio/record43_book.py:71`): SPA grid, DSR and worst slice. Read: the pinned figures and both criteria. Its kill-bar legs are read only if the plan ports them from git history and a test reproduces record 43's stored values exactly at the registered cost before the hash; otherwise 43's reading says they were not read. Its DSR figure, D4's, is no leg: computed in this branch at its count of 3, it is read only if a pin reproduces its stored value at its stored precision, and the reading says so.
- **44.** Its pins reproduce every leg of its kill bar, SPA, grid, DSR, worst slice and Sharpes (`tests/test_record44_legs.py:50`), its governor and cap counts and its slice (`tests/test_research_control.py:51`), and its stress anchors (`tests/test_record43_book.py:202`). `rederive_record44_legs` builds its own config (`cli/portfolio/record44_legs.py:133`), so it takes a `config` keyword whose default is that config. Read: every figure its pins reproduce.
- **45, 46.** Their pin reproduces every stored metric at its stored precision. Read whole.
- **47.** Its 27 keys shared with record 44 are equal in the registry and its governed book differs from 44's by 0.0 (item 8); its identity test proves the twelve-leg engine path builds record 44's book. Read: the identity at each column, the engine path and the book both at that column's config, and record 44's legs at its own count, 5. Its shared figures, its DSR at its own count apart, equal 44's reading's, a check and no finding; a difference is an instrument finding. Its DSR at 5 is record 44's pinned DSR path at count 5, the count proven by a case that records the count the DSR is handed, on the function's own call and on the Tier 6 build of 47, beside the build of 44 at 4.
- **Rejected:** reading every stored key of the seven — a Tier 6 value of a figure with no control could not be told from a code drift.
## D9 — one cost a reading; the literals that stay
Decides:
- **One cost a column.** Every arm, benchmark and incumbent a build computes is charged the column's cost: a B trial's arms, the benchmark of record 33's builder inside 65 (`cli/research/subjects_c3.py`, `_RECORD33_CONFIG`), the 4h benchmark (`benchmark_4h_net_of_cost`), record 47's book as S1's arm A.
- **An incumbent or benchmark stored as a literal is read at the same column.** Record 33's leg (c) compares against the benchmark's 1.2455; record 43's criteria compare against record 33's 1.3263 and 0.1449, record 44's against record 43's 1.5366 and 0.1331, record 47's identity against record 44's book (item 8; `RECORD33_SHARPE` at `cli/portfolio/record43_book.py:170`). In the Tier 6 reading alone each such literal is replaced by the incumbent's own figure at that column, computed in the same build, and the literal stays the default, but for record 33 inside record 43's book. There `rederive_record43_book`'s `incumbent` takes no default, on the owner's pick of 2026-12-18, verbatim: "Remove the default (Recommended)". Its two registered callers pass `(RECORD33_SHARPE, RECORD33_MAXDD)` by name, the Tier 6 builds pass `None`, record 33 at the column, and both criteria read the argument, so a call that drops it is a `TypeError`.
- **An instrument check keyed to the registered cost runs in the control alone.** S1's arm A against record 47's 27337 returns at Sharpe 1.5609 within 5e-05 (`cli/portfolio/revalidation.py:20`), record 68's trial-1 contribution against -0.4145982042798396 (`cli/research/subjects_s1.py:70`). At Tier 6 the rule's other legs are read with that check out. Record 64's build computes its registered-basis rebuild at 0.006 in either column, so its check holds as written.
- **A family's dispersion stays registered**: B1's from its earlier trials' registered per-period Sharpes, A1's from records 1–32 for record 34, P1's, and record 44's from `a1_family_var_trials_4h`. A lower fee moves each trial's Sharpe by its own turnover, so the dispersion at Tier 6 is unknown, and most of the trials that make it are not read here. Each reading reports its per-period Sharpe beside its DSR, so a fresh trial can compute its own, but 67's, 68's and 69's: their builds return none, S1's kill bar deflates with `var_trials` 0.0, which reads no trial's Sharpe, and R1's rule reads no kill bar.
- **Rejected:** comparing a Tier 6 book with a Tier 1 incumbent: the incumbent would carry the fee the challenger dropped, so every comparison would lean to the challenger.
- **Rejected:** dispersion from the Tier 6 readings themselves: one reading's DSR would hang on the order of others and on trials this spec does not read.
## D10 — the side sets past 2026-03-31
Measured (items 2 and 7): no price set a reading builds a return from has a bar on 2026-04-01 or later, so no return exists there. Four side sets do reach past it, and each is read only at a close of the price grid, as of that close: a funding print as-of at `close_grid` (`cli/alpha/b2.py:131-134`); OI rows by exact lookup on the close grid's marks (`:204-208`); a daily series' trailing z-score at the day before the close's day (`:365-367`); C3's on-chain row lagged one day on the daily grid (`cli/alpha/c3.py:55-56`). A row stamped after the grid's last close reaches no position and no return. These are the reads the registered records made, over the blocks the replay checks. No reading of this spec scores a return in the spent window, so none is a holdout read, and `[iter-176]`'s allowance is not needed.
Decides: each Tier 6 subject refuses, before any build, a price set holding a bar stamped 2026-04-01 00:00 or later, as record 64's build refuses a set past its in-sample end (`refuse_past_in_sample`, `cli/portfolio/repricing.py:78`). Rejected: trimming the side sets to 2026-03-31 — the reads would no longer be the registered ones, and the control would not hold.
## D11 — the decisions-log entries
Decides: the plan writes two `[iter-232]` entries in `docs/research/10.phase4-decisions.md`.
- **Before the run**, the scope and the pricing: "Which registered trials are read again at Tier 6, and at what cost?", with the owner's three sentences verbatim; option 1, D1's 26 as readings priced by D3's split, chosen; option 2, D3's rejected 1.5 × 0.0012 = 0.0018, rejected with D3's reason; option 3, each record re-registered as a trial, rejected with D4's; the records left out with D2's reasons, the second batch named.
- **After the readings**, their result: for each record its reading id and `record_hash`, whether its control reproduced and, if not, the failing test's result line; each column's rule legs, the word its rule function gives, and its DSR at its own count; the rejected or parked records whose rule passes at a column, each put to the owner as a candidate for a fresh trial; whether `[iter-221]`'s "lower fees rescue no rejected trial" holds over the 26; and each adopted record's margin over its bar at Tier 6. Its options: 1, the 26 kept as readings, every verdict standing, each candidate put to the owner, chosen; 2, a rescued record's verdict moved on its reading, rejected, the reading being a fresh trial's reason and never its evidence; 3, a fresh trial registered for each candidate here, rejected, a new trial being out of scope.
- **Rejected:** one entry after the run — the pricing would be written after the figures it priced.
## What the readings can and cannot change
- They change no registry record, verdict or family count, no adopted system, engine target or engine config, no fee constant in `cli/costs/fees.py`, nothing of rung 3, and none of `[iter-226]`'s readings.
- None is holdout or out-of-sample evidence; none adopts, promotes or re-verdicts.
- A rejected or parked record whose own rule passes at a column is a finding put to the owner as a candidate for a fresh trial under its own spec, judged at the true trial count, its family's registered count plus the new trial. The reading is that trial's reason, never its evidence: the data it read is spent.
- A record whose rule fails at both columns was not decided by the fee; that bears on `[iter-221]`'s panel finding.
- An adopted record's figures at Tier 6 say how much of its margin over its bar the fee holds, and decide nothing for the engine.
- A failed control is an instrument finding, reported, its record unread.
## Out of scope
- Records 1–32 and 35–42, and the second batch's spec.
- Records 59, 63 and 66.
- Any return from 2026-04-01 on, `data/ohlc-rolling` and the holdout set.
- A new trial and any registry append.
- The engine, its fee constants, rung 3, the futures rail and the rest of `[iter-226]`'s run.
- Any tier but Tier 6, a maker rebate, and a measured spread at Tier 6 in place of the 0.0020 allowance.
- Recomputing a family's dispersion at Tier 6.
