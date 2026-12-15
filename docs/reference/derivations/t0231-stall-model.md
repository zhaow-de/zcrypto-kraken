# T0231's stall model

`whatif.py`, run over the placement model `sim.py`, derives the figure the owner's ruling of 2026-11-26 quotes at `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md:26`: the rest of the suite's wall with the harness file in its own step, set against the seven CI runs' observed walls; both ran on 2026-11-26 from `.tmp/t0231/` in the main checkout.

## What they back

- `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md:26`: the modelled range is the `noharness/load4` medians across the seven rows of `whatif-0.85.txt`, the `files-0.85` model's output, and the observed range is that output's `obs` column.

## Inputs

- `sim.py` reads, beside itself, `blocks.json`, the seven runs' per-test durations built from their logs, and each run's collection order `collect-<sha>.txt`; and, two directories up, the repository's `tests/slow-cases.txt`.
- `whatif.py` imports `sim.py` from the directory it ran with, `.tmp/t0231/sim`, now `.local/kept-from-tmp/t0231/sim`.

## How they ran, and the check

`python -B whatif.py files-0.85 50 load4,load4-slow-head base,nopoststop,noharness` printed `whatif-0.85.txt`; the `files-0.7` and `uniform` models printed its siblings `whatif-0.7.txt` and `whatif-uniform.txt`.
On 2026-12-15, in a scratch tree laid out as the run's, `sim.py`'s directory at `.tmp/t0231/sim` and `tests/slow-cases.txt` as of `5e90642ed`, its last change before the run, that command printed the kept `whatif-0.85.txt` byte for byte.

## The scripts

### `skeptic/whatif.py`

sha256 `ff9a1aa470ac8b7a969bee342c831d48620652f8da04d943e992be5386caed8f`, run as `.tmp/t0231/skeptic/whatif.py`.

```python
"""Skeptic's what-ifs over the placement agent's sim.py (imported read-only, run with -B so nothing is written there).

variants:
  base        today's durations
  nopoststop  every harness child's 10 s residual wait removed (children per test from the cause report's table)
  noharness   the harness file removed from this run (a separate job) -- its tests at 0 s
strategies as sim.py names them. Prints per run: median [min-max] wall and median tail over the seeds."""
import json, sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/home/zhaow/Projects/zcrypto-kraken/.tmp/t0231/sim")
import sim

CHILDREN = {  # children that start a strategy, setup + call, per test function name prefix
    "test_an_empty_cache_beside": 2, "test_a_start_holds_the_venues_floor": 2, "test_a_restored_spot_lot": 3,
    "test_a_doge_lot_held": 3, "test_the_cache_killed_mid_run": 1, "test_a_start_imports_a_history_fill": 2,
    "test_a_position_the_library_booked": 4, "test_a_close_the_first_start_missed": 4,
}

def children(nodeid):
    name = nodeid.split("::", 1)[1].split("[")[0]
    if name in sim.PHASE_ONE:
        return 2
    for k, v in CHILDREN.items():
        if name.startswith(k):
            return v
    return 0

def main(model, nseeds, strategies, variants):
    blocks = json.load(open(sim.HERE / "blocks.json"))
    for run in blocks["runs"]:
        order = [l.strip() for l in (sim.HERE / sim.COLLECTION[run["run"]]).read_text().splitlines() if "::" in l]
        per = sim.block_durations(run)
        total, t0, t_end = sim.work_total(run)
        out = [run["run"], f"obs {t_end:.0f}"]
        for variant in variants:
            for strategy in strategies:
                walls, tails = [], []
                for seed in range(nseeds):
                    dur, _ = sim.durations(order, per, total, model, seed)
                    for i, n in enumerate(order):
                        if n.startswith("tests/test_cache_restart.py::"):
                            if variant == "nopoststop" and per.get(n) is not None:
                                dur[i] = max(0.2, dur[i] - 10.0 * children(n))
                            elif variant == "noharness":
                                dur[i] = 0.0
                    r = sim.simulate(order, dur, strategy)
                    walls.append(r["wall"]); tails.append(r["tail"])
                walls.sort(); tails.sort(); m = len(walls) // 2
                out.append(f"{variant}/{strategy} {walls[m]:.0f} [{walls[0]:.0f}-{walls[-1]:.0f}] t{tails[m]:.0f}")
        print(" | ".join(out), flush=True)

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","))
```

### `sim/sim.py`

sha256 `663fd882f9787b37b366257048bf9b3a00caff54112b06c6f4809c60e9392269`, run as `.tmp/t0231/sim/sim.py`.

```python
"""Discrete-event model of pytest-xdist 3.8.0's schedulers over one CI run's collection and durations.

Each scheduler below transcribes the decision lines of xdist/scheduler/{load,worksteal,loadscope}.py; a worker runs
the head of its queue only once it holds a second item or has been told to shut down (remote.py: run_one_test reads
nextitem before running), and the controller shuts every node down once `tests_finished` holds (dsession.loop_once).
Messages are instantaneous. A test's time is its whole protocol (setup + call + teardown), which is what
`runtest_protocol_complete` reports as `duration`.
"""
import heapq, json, random, sys
from collections import OrderedDict, deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODES = 4
LINE = 72  # status characters per progress line at the runner's 80 columns (the logs: 72 per full line)
FAST = 0.01
PHASE_ONE = (
    "test_a_resting_order_and_a_margin_position_are_restored_across_a_restart",
    "test_a_fill_made_while_the_engine_was_down_is_booked_from_the_trade_history",
    "test_an_order_cancelled_while_the_engine_was_down_is_closed_by_the_librarys_start",
    "test_a_trade_frame_on_a_restored_open_order_is_booked_twice_by_the_library",
    "test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure",
    "test_a_part_fill_landing_before_the_startup_pass_leaves_no_remainder_resting_at_kraken",
    "test_a_part_fill_racing_the_startup_passs_cancel_by_txid_is_dropped_by_the_library_and_the_re_read_pass_books_it",
)
COLLECTION = {  # run -> the collection its head sha collects to (counts equal to the run's `N items`)
    "45643155231": "collect-29574c2c3.txt", "45652507631": "collect-29574c2c3.txt",
    "45809395510": "collect-100c21f0b.txt", "45819447248": "collect-100c21f0b.txt",
    "45827344196": "collect-45171a73b.txt",
    "45861606587": "collect.txt", "45892938987": "collect.txt",
}


# ---------------------------------------------------------------- schedulers (state lives on the scheduler)

class Load:
    """xdist/scheduler/load.py: schedule(), check_schedule(), tests_finished."""

    def __init__(self, n, maxschedchunk=4):
        self.pending = deque(range(n))
        self.q = [deque() for _ in range(NODES)]
        self.shut = [False] * NODES
        self.msc = maxschedchunk

    def send(self, node, num):
        for _ in range(min(num, len(self.pending))):
            self.q[node].append(self.pending.popleft())

    def schedule(self):
        n = len(self.pending)
        chunk = max(min(n // NODES // 4, self.msc), 2)
        for node in range(NODES):
            self.send(node, chunk)

    def complete(self, node, duration):
        self.q[node].popleft()
        if self.shut[node]:
            return
        if self.pending:
            mn = max(2, len(self.pending) // NODES // 4)
            mx = max(2, len(self.pending) // NODES // 2)
            have = len(self.q[node])
            if have < mn:
                if duration >= 0.1 and have >= 2:
                    return
                self.send(node, min(mx - have, max(2 - have, self.msc)))
        else:
            self.shut[node] = True

    def finished(self):
        return not self.pending and all(len(q) < 2 for q in self.q)


class WorkSteal:
    """xdist/scheduler/worksteal.py: check_schedule() with MIN_PENDING = 2; a steal is answered at once."""

    def __init__(self, n):
        self.pending = deque(range(n))
        self.q = [deque() for _ in range(NODES)]
        self.shut = [False] * NODES

    def send(self, node, num):
        for _ in range(min(num, len(self.pending))):
            self.q[node].append(self.pending.popleft())

    def schedule(self):
        self.check()

    def complete(self, node, duration):
        self.q[node].popleft()
        self.check()

    def check(self):
        while True:
            up = [i for i in range(NODES) if not self.shut[i]]
            idle = [i for i in up if len(self.q[i]) < 2]
            if not idle:
                return
            if self.pending:
                for k, node in enumerate(idle):
                    self.send(node, len(self.pending) // (len(idle) - k))
                idle = [i for i in up if len(self.q[i]) < 2]
                if not idle:
                    return
            victim = max(up, key=lambda i: len(self.q[i]), default=None)
            num = 0 if victim is None else min(len(self.q[victim]) // 2, max(0, len(self.q[victim]) - 2))
            if num == 0:
                for node in idle:
                    self.shut[node] = True
                return
            stolen = [self.q[victim].pop() for _ in range(num)][::-1]
            self.pending.extend(stolen)  # remove_pending_tests_from_node, then check_schedule again

    def finished(self):
        return not self.pending and all(len(q) < 2 for q in self.q)


class LoadScope:
    """xdist/scheduler/loadscope.py (loadfile / loadgroup differ only in _split_scope); --loadscope-reorder is the
    default, so units are sorted by size, largest first, stable."""

    def __init__(self, order, scope_of, reorder=True):
        units = OrderedDict()
        for i, nodeid in enumerate(order):
            units.setdefault(scope_of(nodeid), []).append(i)
        items = list(units.items())
        if reorder:
            items.sort(key=lambda kv: -len(kv[1]))
        self.workqueue = deque(items)
        self.q = [deque() for _ in range(NODES)]
        self.shut = [False] * NODES

    def assign(self, node):
        _, tests = self.workqueue.popleft()
        self.q[node].extend(tests)

    def schedule(self):
        for node in range(NODES):
            if self.workqueue:
                self.assign(node)
        for node in range(NODES):
            self.reschedule(node)

    def reschedule(self, node):
        if self.shut[node]:
            return
        if not self.workqueue:
            self.shut[node] = True
            return
        if len(self.q[node]) > 2:
            return
        self.assign(node)

    def complete(self, node, duration):
        self.q[node].popleft()
        self.reschedule(node)

    def finished(self):
        return not self.workqueue and all(len(q) < 2 for q in self.q)


# ---------------------------------------------------------------- the event loop

def run(sched, dur, fail_at=None):
    """Simulate; return per-test completion times, each node's finish time, and the failure's time when one is set.

    fail_at: index of a test that fails. Under -x the failing worker stops after it (its session's shouldfail) and the
    controller shuts every node down (dsession.triggershutdown); every other worker drains what it already holds."""
    sched.schedule()
    n = len(dur)
    done_t = []
    busy = [None] * NODES
    heap = []
    finish = [0.0] * NODES
    stopped = [False] * NODES
    failed_t = None
    t = 0.0

    def start_idle(now):
        for node in range(NODES):
            if busy[node] is None and not stopped[node]:
                q = sched.q[node]
                if len(q) >= 2 or (sched.shut[node] and len(q) >= 1):
                    busy[node] = q[0]
                    heapq.heappush(heap, (now + dur[q[0]], node))

    start_idle(0.0)
    while heap:
        t, node = heapq.heappop(heap)
        idx = busy[node]
        busy[node] = None
        done_t.append(t)
        finish[node] = t
        sched.complete(node, dur[idx])
        if fail_at is not None and idx == fail_at and failed_t is None:
            failed_t = t
            stopped[node] = True
            for k in range(NODES):
                sched.shut[k] = True
        if sched.finished():
            for k in range(NODES):
                sched.shut[k] = True
        start_idle(t)
    return done_t, finish, failed_t


def progress(done_t, n):
    """Progress lines as the terminal prints them: one per LINE completed tests; the longest gap and where it ends."""
    lines = [(done_t[k - 1], k) for k in range(LINE, len(done_t) + 1, LINE)]
    if len(done_t) % LINE:
        lines.append((done_t[-1], len(done_t)))
    best = (0.0, 0)
    prev = 0.0
    for tt, k in lines:
        if tt - prev > best[0]:
            best = (tt - prev, 100 * k // n)
        prev = tt
    return best


# ---------------------------------------------------------------- per-run inputs

def block_durations(run):
    """Protocol seconds per node id from the run's durations block; a `phase_one` case with no setup entry gets the
    block's smallest listed setup (its own fell under the block's cut-off)."""
    per = {}
    setups = [s for s, ph, _ in run["durations"] if ph == "setup"]
    has_setup = {n for _, ph, n in run["durations"] if ph == "setup"}
    for s, ph, n in run["durations"]:
        per[n] = per.get(n, 0.0) + s
    floor = min(setups) if setups else 0.0
    for n in list(per):
        name = n.split("::", 1)[1].split("[")[0]
        if name in PHASE_ONE and n not in has_setup:
            per[n] += floor
    return per


def work_total(run):
    """Summed test seconds over the four workers: all four busy until the longest gap opens, one after it."""
    pr = run["progress"]
    t_end = pr[-1][0]
    gaps = [(pr[k][0] - (pr[k - 1][0] if k else 0.0), k) for k in range(len(pr))]
    _, k = max(gaps)
    t0 = pr[k - 1][0]
    return 3 * t0 + t_end, t0, t_end


def durations(order, per, total, model, seed):
    n = len(order)
    known = [per.get(nodeid) for nodeid in order]
    k = sum(1 for d in known if d is not None)
    rest_total = total - sum(d for d in known if d is not None)
    mean = rest_total / (n - k)
    if model == "uniform":
        return [d if d is not None else mean for d in known], mean
    # "files-f": each file's other tests are all fast (FAST s) with probability f, else all one slow time that keeps
    # the rest's total; the file classes are drawn per seed.
    f = float(model.split("-")[1])
    rng = random.Random(seed)
    files = OrderedDict()
    for i, nodeid in enumerate(order):
        if known[i] is None:
            files.setdefault(nodeid.split("::")[0], []).append(i)
    fast = {fn for fn in files if rng.random() < f}
    n_fast = sum(len(files[fn]) for fn in fast)
    slow_each = (rest_total - FAST * n_fast) / (n - k - n_fast)
    out = list(known)
    for fn, idxs in files.items():
        for i in idxs:
            out[i] = FAST if fn in fast else slow_each
    return out, mean


def head_slow(order):
    """The order a stable `pytest_collection_modifyitems` sort gives with the `slow` cases (tests/slow-cases.txt) first."""
    listed = {l.strip() for l in (HERE.parents[2] / "tests" / "slow-cases.txt").read_text().splitlines()
              if l.strip() and not l.startswith("#")}
    return sorted(range(len(order)), key=lambda i: order[i] not in listed)


def harness_groups(order):
    """loadgroup: the harness file's tests dealt round-robin into four xdist_group names; every other test is its own
    unit (loadgroup.py's _split_scope returns the node id when it carries no @group)."""
    k = 0
    named = {}
    for nodeid in order:
        if nodeid.startswith("tests/test_cache_restart.py::"):
            named[nodeid] = f"harness-{k % NODES}"
            k += 1
    return lambda nodeid: named.get(nodeid, nodeid)


STRATEGIES = ("load4", "worksteal", "load4-slow-head", "loadfile", "loadgroup-spread", "loadgroup-none")


def make(strategy, order):
    """A scheduler over positions 0..n-1 and the permutation that maps a position to its collection index."""
    n = len(order)
    if strategy == "load4":
        return Load(n), list(range(n))
    if strategy == "worksteal":
        return WorkSteal(n), list(range(n))
    if strategy == "load4-slow-head":
        return Load(n), head_slow(order)
    if strategy == "loadfile":
        return LoadScope(order, lambda nodeid: nodeid.split("::", 1)[0]), list(range(n))
    if strategy == "loadgroup-spread":
        return LoadScope(order, harness_groups(order)), list(range(n))
    if strategy == "loadgroup-none":
        return LoadScope(order, lambda nodeid: nodeid), list(range(n))
    raise ValueError(strategy)


def simulate(order, dur, strategy, fail_frac=None):
    sched, perm = make(strategy, order)
    d = [dur[i] for i in perm]
    fail_at = None
    if fail_frac is not None:
        # the failing test: the one at fail_frac of the collection, in the order the scheduler deals from
        fail_at = int(fail_frac * len(order))
    done_t, finish, failed_t = run(sched, d, fail_at)
    wall = max(finish)
    tail = wall - min(finish)
    gap, pct = progress(done_t, len(order))
    return dict(wall=wall, tail=tail, gap=gap, gap_pct=pct, ran=len(done_t),
                drain=(wall - failed_t) if failed_t is not None else None)


def main(argv):
    model = argv[1] if len(argv) > 1 else "uniform"
    seeds = range(int(argv[2])) if len(argv) > 2 else range(1)
    strategies = argv[3].split(",") if len(argv) > 3 else STRATEGIES
    runs_filter = argv[4].split(",") if len(argv) > 4 else None
    blocks = json.load(open(HERE / "blocks.json"))
    for run in blocks["runs"]:
        if runs_filter and run["run"] not in runs_filter:
            continue
        order = [l.strip() for l in (HERE / COLLECTION[run["run"]]).read_text().splitlines() if "::" in l]
        assert len(order) == run["items"], (run["run"], len(order), run["items"])
        per = block_durations(run)
        total, t0, t_end = work_total(run)
        pr = run["progress"]
        obs_gap = max((pr[k][0] - (pr[k - 1][0] if k else 0.0), pr[k][2]) for k in range(len(pr)))
        harness = sum(v for kk, v in per.items() if kk.startswith("tests/test_cache_restart.py::"))
        for strategy in strategies:
            rows = []
            for seed in seeds:
                dur, mean = durations(order, per, total, model, seed)
                rows.append(simulate(order, dur, strategy))
            walls = sorted(r["wall"] for r in rows)
            tails = sorted(r["tail"] for r in rows)
            gaps = sorted((r["gap"], r["gap_pct"]) for r in rows)
            med = len(rows) // 2
            print(json.dumps(dict(
                run=run["run"], model=model, seeds=len(rows), strategy=strategy, N=len(order),
                observed=dict(wall_from_items=round(t_end, 1), pytest_total=run["total_s"], gap=round(obs_gap[0], 1),
                              gap_end_pct=obs_gap[1]),
                inputs=dict(work_total=round(total, 1), rest_mean=round(mean, 4), harness_s=round(harness, 1)),
                wall=dict(median=round(walls[med], 1), min=round(walls[0], 1), max=round(walls[-1], 1)),
                tail=dict(median=round(tails[med], 1), min=round(tails[0], 1), max=round(tails[-1], 1)),
                gap=dict(median=[round(gaps[med][0], 1), gaps[med][1]], max=[round(gaps[-1][0], 1), gaps[-1][1]]),
            )), flush=True)


def xdrain(argv):
    """-x: a test at each of 25/50/75 % of the dealing order fails; how long the run goes on after it, and how many
    tests run after it. argv: xdrain <model> <seeds> <strategies> <runs>."""
    model, seeds = argv[2], range(int(argv[3]))
    strategies, runs_filter = argv[4].split(","), argv[5].split(",")
    blocks = json.load(open(HERE / "blocks.json"))
    for run in blocks["runs"]:
        if run["run"] not in runs_filter:
            continue
        order = [l.strip() for l in (HERE / COLLECTION[run["run"]]).read_text().splitlines() if "::" in l]
        per = block_durations(run)
        total, _, _ = work_total(run)
        for strategy in strategies:
            out = {}
            for frac in (0.25, 0.5, 0.75):
                drains, after = [], []
                for seed in seeds:
                    dur, _ = durations(order, per, total, model, seed)
                    sched, perm = make(strategy, order)
                    d = [dur[i] for i in perm]
                    done_t, finish, failed_t = run_x(sched, d, int(frac * len(order)))
                    drains.append(max(finish) - failed_t)
                    after.append(sum(1 for tt in done_t if tt > failed_t))
                drains.sort(); after.sort()
                m = len(drains) // 2
                out[f"{int(frac * 100)}%"] = dict(drain_median=round(drains[m], 1), drain_max=round(drains[-1], 1),
                                                  tests_after_median=after[m])
            print(json.dumps(dict(run=run["run"], model=model, seeds=len(seeds), strategy=strategy, **out)), flush=True)


def run_x(sched, d, fail_at):
    return run(sched, d, fail_at)


if __name__ == "__main__":
    if sys.argv[1] == "xdrain":
        xdrain(sys.argv)
    else:
        main(sys.argv)
```
