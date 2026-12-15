# The rung-2 exit report's journal counts

`extract.py` and `recount.py` derive the engine-journal figures of the rung-2 exit entry `[00092]`, `docs/research/14.phase6-decisions.md:1304-1323`; both ran on 2026-11-05 from `.tmp/rung2-exit/` in the main checkout.

## What they back

- `docs/research/14.phase6-decisions.md:1307`: the euro fills and their maker and taker split, from `recount.py`; the tracking report derives the same.
- `:1308`: the drafts, leg rows and their outcomes, the days with a plan, the placed intents' span median and maximum, the crossings through the IOC and the box intents' outcomes, from `recount.py`, the plan count also from `extract.py`.
- `:1309`: the plan entries, intents, orders and fills, the journal's fee total and the journal half of the per-leg exit balance, from `recount.py`, the plan and order counts also from `extract.py`.
- `:1315`: S5, `restart_hold` false on every exec record after entry and the venue balances one value throughout, from `recount.py`.
- `:1317`: S7, no boundary record with a negative weight, from `extract.py`, re-read by `recount.py`.

The figures the entry reads from the owner's ledger export come from two further scripts that read the export, kept out of the tree.

## Inputs

- `extract.py` reads the engine journal under `/mnt/zhao-crypto/engine-journal/<day>/` for the days its two date arguments span, and writes one JSON to its third argument.
- `recount.py` reads `data/rung2/decisions.jsonl`, in the `rung2` authored set; the JSON `extract.py` wrote, at the path it ran with, `.tmp/rung2-exit/journal-extract-thru-1101.json`, now `.local/kept-from-tmp/rung2-exit/journal-extract-thru-1101.json`; and the engine journal.

## How they ran, and the check

`extract.py 2026-10-05 2026-11-01 .tmp/rung2-exit/journal-extract-thru-1101.json`, then `recount.py`, which takes no argument; their kept stdouts are `extract-thru-1101.txt` and `recount-thru-1101.txt` beside them.
On 2026-12-15 each ran again under `uv run python -B` from `.local/kept-from-tmp/rung2-exit/`, `recount.py` with its one input path re-pointed there: `extract.py` printed its kept stdout and wrote its kept JSON byte for byte, and `recount.py` printed its kept stdout byte for byte, though its file was saved after that output was written.

## The scripts

### `extract.py`

sha256 `6c3c29b33c80014e53d3123f698047383c21e7331af0d04a3f60d74de04b894f`, run as `.tmp/rung2-exit/extract.py`.

```python
import json, sys
from datetime import date, timedelta, datetime
from pathlib import Path

J = Path("/mnt/zhao-crypto/engine-journal")
since, until = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
out = {"cycles": [], "exec": []}
d = since
while d <= until:
    day = J / d.isoformat()
    for f in sorted(day.glob("cycle-*.json")):
        c = json.loads(f.read_text())
        neg = {k: v for k, v in (c.get("final_targets") or {}).items() if v < 0}
        out["cycles"].append({"cycle_ts": c["cycle_ts"], "code_version": c.get("code_version"), "builder": c.get("builder_path"),
                              "nav": c.get("nav"), "negative": neg, "n_targets": len(c.get("final_targets") or {})})
    for f in sorted(day.glob("exec-*.json")):
        e = json.loads(f.read_text())
        rec = {"cycle_ts": e["cycle_ts"], "evaluated_at": e.get("evaluated_at"), "level": e.get("level"), "reasons": e.get("reasons"),
               "nautilus": e.get("inputs", {}).get("nautilus_version"), "restart_hold": e.get("inputs", {}).get("restart_hold"),
               "plans": [], "orders": []}
        for p in e.get("plans") or []:
            rec["plans"].append({"plan_id": p["plan_id"], "disposition": p["disposition"], "reasons": p.get("reasons"), "received_at": p.get("received_at"),
                                 "created_at": (p.get("plan") or {}).get("created_at"),
                                 "intents": [{"symbol": i["intent"]["symbol"], "side": i["intent"]["side"], "action": i["intent"].get("action"),
                                              "qty": i["intent"].get("qty"), "intent": i["intent"], "outcome": i.get("outcome"), "filled_qty": i.get("filled_qty"),
                                              "reasons": i.get("reasons")} for i in p.get("intents") or []]})
        for s in e.get("submitted") or []:
            ev = s.get("events") or []
            t0 = ev[0]["at"] if ev else None
            t1 = ev[-1]["at"] if ev else None
            span = (datetime.fromisoformat(t1) - datetime.fromisoformat(t0)).total_seconds() if t0 and t1 else None
            o = s.get("order") or {}
            rec["orders"].append({"plan_id": s.get("plan_id"), "intent_index": s.get("intent_index"), "client_order_id": s.get("client_order_id"),
                                  "symbol": o.get("symbol"), "side": o.get("side"), "qty": o.get("qty"), "price": o.get("price"),
                                  "post_only": o.get("post_only"), "tif": o.get("time_in_force"), "state": s.get("state"), "filled_qty": s.get("filled_qty"),
                                  "first_event": t0, "last_event": t1, "span_s": span,
                                  "events": ev})
        if rec["plans"] or rec["orders"] or rec["level"] not in ("none",):
            out["exec"].append(rec)
    d += timedelta(days=1)
json.dump(out, open(sys.argv[3], "w"), indent=1, default=str)
cy = out["cycles"]
print("cycles", len(cy), "with a negative target", sum(1 for c in cy if c["negative"]))
print("code versions", sorted({c["code_version"] for c in cy if c["code_version"]}))
print("exec records kept", len(out["exec"]), "plans", sum(len(r["plans"]) for r in out["exec"]), "orders", sum(len(r["orders"]) for r in out["exec"]))
print("levels", sorted({(r["level"]) for r in out["exec"]}))
```

### `recount.py`

sha256 `bd79215df291da6105f42b90c07dce39d5a123ec8df734e8e7fdeffe18ae84c3`, run as `.tmp/rung2-exit/recount.py`.

```python
"""Read-only recount over the decision log, the thru-1101 extract and the journal's boundary records."""
import json, statistics as st, collections as C, re
from datetime import datetime, date, timedelta
from pathlib import Path
ROOT = Path("/home/zhaow/Projects/zcrypto-kraken")
J = Path("/mnt/zhao-crypto/engine-journal")
dec = [json.loads(l) for l in open(ROOT / "data/rung2/decisions.jsonl")]
legs = [(i + 1, r) for i, r in enumerate(dec) if "symbol" in r]
print("== A. decisions.jsonl")
print("lines", len(dec), "leg rows", len(legs), "non-leg", [(i + 1, r["outcome"], r.get("plan_id")) for i, r in enumerate(dec) if "symbol" not in r])
print("drafts", len({r["drafted_at"] for _, r in legs}), "boundary records", len({r["cycle_ts"] for _, r in legs}))
print("outcomes", dict(C.Counter(r["outcome"] for _, r in legs)))
print("placed by plan", dict(C.Counter(r["plan_id"] for _, r in legs if r["outcome"] == "placed")))
def cls(r):
    w = r["reason"] or ""
    if "never re-placed" in w: return "never re-placed the same day"
    if w.startswith("exit:") and "under ordermin" in w: return "exit sell under ordermin"
    if "under ordermin" in w and r["side"] == "sell": return "sell under ordermin"
    if r["side"] == "buy": return "buy under floor"
    return "other:" + w
print("carried by reason", dict(C.Counter(cls(r) for _, r in legs if r["outcome"] == "carried")))
print("venue_b nonzero", sum(1 for _, r in legs if r["venue_b"]))
print("engine vs kraken diff > 1e-12", sum(1 for _, r in legs if abs((r["engine_held"] or 0) - (r["kraken_held"] or 0)) > 1e-12), "of", len(legs))
print("min weight", min((r["weight"], i) for i, r in legs), "negative weights", sum(1 for _, r in legs if r["weight"] < 0))
print("rows 326..334:")
for i, r in legs:
    if i >= 326:
        print(" ", i, r["symbol"], r["side"], r["outcome"], "qty", r["qty"], "target", r["target_eur"], "kraken", r["kraken_held"], "engine", r["engine_held"], "venue_b", r["venue_b"], "notional", r["notional_eur"], "plan", r["plan_id"], "price", r["price"], "reason", r["reason"], "weight", r["weight"])
d0 = [r for i, r in legs if i >= 326][0]
print("drafted_at", d0["drafted_at"], "min after", d0["minutes_after_boundary"], "record_gross", d0["record_gross"])
print("== B. thru-1101 extract")
x = json.load(open(ROOT / ".tmp/rung2-exit/journal-extract-thru-1101.json"))
cy = x["cycles"]
print("cycles", len(cy), cy[0]["cycle_ts"], cy[-1]["cycle_ts"], "negative", sum(1 for c in cy if c["negative"]), "n_targets", set(c["n_targets"] for c in cy), "code", {c["code_version"] for c in cy}, "nav", {c["nav"] for c in cy})
ex = x["exec"]
print("exec kept", [e["cycle_ts"][:13] for e in ex], "nautilus", {e["nautilus"] for e in ex}, "restart_hold", {e["restart_hold"] for e in ex}, "levels", {e["level"] for e in ex})
plans = [(ei, pi, p) for ei, e in enumerate(ex) for pi, p in enumerate(e["plans"])]
print("plan entries", len(plans), dict(C.Counter(p["disposition"] for _, _, p in plans)))
box = [p for _, _, p in plans if p["plan_id"].startswith("r2-")]
print("box plans", len(box), dict(C.Counter(p["disposition"] for p in box)))
oc_box, oc_dr = C.Counter(), C.Counter()
for _, _, p in plans:
    for it in p["intents"]:
        (oc_box if p["plan_id"].startswith("r2-") else oc_dr)[it["outcome"]] += 1
print("intent outcomes box", dict(oc_box), sum(oc_box.values()), "drills", dict(oc_dr), sum(oc_dr.values()))
orders = [(ei, oi, o) for ei, e in enumerate(ex) for oi, o in enumerate(e["orders"])]
print("orders", len(orders), "box", sum(1 for _, _, o in orders if o["plan_id"].startswith("r2-")), "state", dict(C.Counter(o["state"] for _, _, o in orders)), "tif", dict(C.Counter((o["tif"], o["post_only"]) for _, _, o in orders)))
fills = []
for ei, oi, o in orders:
    fs = [ev for ev in o["events"] if ev.get("event") == "fill"]
    for ev in fs:
        fills.append((ei, oi, o, ev))
    if len(fs) > 1:
        print("  multi-fill order", ei, oi, o["symbol"], o["plan_id"], len(fs))
print("fills", len(fills), dict(C.Counter(ev["liquidity"] for *_, ev in fills)), "fees", round(sum(ev["fee"] for *_, ev in fills), 2), "notional", sum(ev["qty"] * ev["px"] for *_, ev in fills))
m = sum(ev["qty"] * ev["px"] for *_, ev in fills if ev["liquidity"] == "MAKER"); t = sum(ev["qty"] * ev["px"] for *_, ev in fills if ev["liquidity"] == "TAKER")
print("maker eur", m, "taker eur", t, "share", m / (m + t), t / (m + t))
bp = [ev["fee"] / (ev["qty"] * ev["px"]) * 1e4 for *_, ev in fills]
print("per fill bps min/median/max", min(bp), st.median(bp), max(bp))
by_day = C.defaultdict(float)
for *_, ev in fills: by_day[ev["at"][:10]] += ev["fee"]
print("fees by day", {k: round(v, 2) for k, v in sorted(by_day.items())})
leg = C.defaultdict(lambda: [0.0, 0.0])
for _, _, o, ev in fills:
    leg[o["symbol"]][0 if o["side"] == "buy" else 1] += ev["qty"]
print("per leg buys, sells, net")
for s in sorted(leg):
    print(" ", s, round(leg[s][0], 10), round(leg[s][1], 10), round(leg[s][0] - leg[s][1], 10))
print("spans over placed intents (first event to terminal), new rows:")
spans = []
for ei, e in enumerate(ex):
    byint = C.defaultdict(list)
    for o in e["orders"]:
        byint[(o["plan_id"], o["intent_index"])].append(o)
    for p in e["plans"]:
        if not p["plan_id"].startswith("r2-"): continue
        for idx, it in enumerate(p["intents"]):
            os_ = byint.get((p["plan_id"], idx), [])
            if not os_: continue
            first = min(ev["at"] for o in os_ for ev in o["events"])
            evs = [ev for o in os_ for ev in o["events"]]
            term = [ev for ev in evs if ev.get("event") == "fill"]
            last = max(ev["at"] for ev in term) if term else max(ev["at"] for ev in evs)
            span = (datetime.fromisoformat(last) - datetime.fromisoformat(first)).total_seconds()
            spans.append((p["plan_id"], idx, it["symbol"], it["outcome"], span, first, last))
            if p["plan_id"] == "r2-20261101-1":
                print(" ", p["plan_id"], idx, it["symbol"], it["outcome"], "exec index", ei, first, last, round(span, 2))
print("placed intents with a span", len(spans), "outcomes", dict(C.Counter(s[3] for s in spans)))
print("median", st.median(s[4] for s in spans), "max", max(spans, key=lambda s: s[4])[:5])
fsp = [s[4] for s in spans if s[3] == "filled"]
print("filled intents", len(fsp), "median", st.median(fsp), "max", max(fsp))
print("IOC orders", [(o["client_order_id"], o["symbol"], o["state"]) for _, _, o in orders if o["tif"] == "IOC"])
print("second orders on an intent", [(k) for k, v in C.Counter((o["plan_id"], o["intent_index"]) for _, _, o in orders).items() if v > 1])
print("sunday orders:")
for ei, oi, o in orders:
    if o["plan_id"] == "r2-20261101-1":
        print(" ", ei, oi, o["client_order_id"], o["symbol"], o["qty"], o["price"], o["post_only"], o["tif"], o["state"], o["span_s"], [(ev.get("type") or ev.get("event"), ev.get("px"), ev.get("fee"), ev.get("liquidity")) for ev in o["events"]])
print("== C. all exec records over the box")
d = date(2026, 10, 5); rows = []
while d <= date(2026, 11, 1):
    for f in sorted((J / d.isoformat()).glob("exec-*.json")):
        e = json.loads(f.read_text()); rows.append((f, e))
    d += timedelta(days=1)
print("exec records", len(rows))
print("levels", dict(C.Counter(e["level"] for _, e in rows)))
print("reasons", dict(C.Counter(",".join(e["reasons"]) or "-" for _, e in rows)))
print("restart_hold true", [e["cycle_ts"] for _, e in rows if e["inputs"].get("restart_hold")])
print("armed_in_config", dict(C.Counter(e["inputs"].get("armed_in_config") for _, e in rows)), "kill_file", dict(C.Counter(e["inputs"].get("kill_file") for _, e in rows)), "nautilus", dict(C.Counter(e["inputs"].get("nautilus_version") for _, e in rows)), "venue_status", dict(C.Counter(e["inputs"].get("venue_status") for _, e in rows)))
print("full records", [(e["cycle_ts"][:13], e["evaluated_at"][11:19]) for _, e in rows if e["level"] == "full"])
print("== D. venue records over the box")
d = date(2026, 10, 5); vr = []
while d <= date(2026, 11, 1):
    for f in sorted((J / d.isoformat()).glob("venue-*.json")):
        vr.append((f, json.loads(f.read_text())))
    d += timedelta(days=1)
print("venue records", len(vr), "code", {v["code_version"] for _, v in vr}, "status", dict(C.Counter(v["status"] for _, v in vr)), "concordance not ok", sum(1 for _, v in vr if not v["concordance"]["ok"]))
print("balances distinct", {json.dumps(v["state"]["balances"], sort_keys=True) for _, v in vr})
last = vr[-1][1]
print("last venue record", last["cycle_ts"], "state keys", list(last["state"].keys()))
print("positions", json.dumps(last["state"].get("positions"), sort_keys=True))
print("ordermins", {k: v["ordermin"] for k, v in last["state"]["instruments"].items()})
print("failed-cycle files in the box", [str(p) for dd in range(28) for p in (J / (date(2026,10,5)+timedelta(days=dd)).isoformat()).glob("failed-cycle-*")])
print("== E. after the box")
for day in ("2026-11-02", "2026-11-03", "2026-11-04"):
    for f in sorted((J / day).glob("cycle-*.json")):
        hh = f.stem.split("-")[1]
        c = json.loads(f.read_text()); e = json.loads((J / day / f"exec-{hh}.json").read_text()) if (J / day / f"exec-{hh}.json").exists() else None
        v = json.loads((J / day / f"venue-{hh}.json").read_text()) if (J / day / f"venue-{hh}.json").exists() else None
        pos = {k: x for k, x in (v["state"].get("positions") or {}).items() if x} if v else None
        print(day, hh, "completed_at", c.get("completed_at"), "code", c.get("code_version"), "| level", e and e["level"], "reasons", e and e["reasons"], "naut", e and e["inputs"].get("nautilus_version"), "hold", e and e["inputs"].get("restart_hold"), "plans", e and len(e.get("plans") or []), "| bal", v and json.dumps(v["state"].get("balances"))[:120], "pos!=0", pos)
    print(day, "failed-cycle", [p.name for p in (J / day).glob("failed-cycle-*")])
```
