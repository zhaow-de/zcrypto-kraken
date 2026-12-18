---
status: open
ripe_when: 'the iter-232 pull request, spec 00181''s Tier 6 re-run of 26 registered records, is merged into develop; check: `git fetch origin develop && git log origin/develop --first-parent --merges --grep=''feat/iter-232-tier6-rerun'' --format=%h | head -1` prints a hash'
---
# Read the second batch of registered trials at Tier 6
## Context — what
Spec 00181 (`iter-232`) reads 26 registered records again at the Tier 6 fee as readings on `docs/reference/reading-ledger.jsonl`. Its D2 leaves out the second batch, records 17–32 and 35–42, 24 records: their drivers were never committed, so nothing in the tree reruns them. Their `run_ref` names a results document for 17–32 (`docs/research/07.phase4-a1-cost-reality.md` for 8, `docs/research/09.phase4-a2-results.md` for 8), and for 35–42 scripts that no commit on any ref holds (`trial35_two_sleeve.py`, `a2_4h_run.py`, `a2_4h_verify.py`, `a2_4h_seeds.py`, `a2_cadence_run.py`, `a2_cadence_write.py`: 0 commits each; spec 00181's measured basis, lines 280–281). This topic is the later spec D2 names, which rebuilds each driver and reads its record at Tier 6.
## Why this matters
The owner asked for records 1–47 together with the replayable ones, verbatim: "concerning the trials re-run at Tier 6, if possible, combine the 19 replayable and 1-47 together. Otherwise, the 19 first." (spec 00181, line 2). Spec 00181 delivers the second clause only. Without this topic the 24 records keep only their registered-cost verdicts, and Tier 6 is never read for them. The owner registered it on 2026-12-18: "register a topic for the Tier 6's second batch".
## Findings so far
- No Tier 6 figure of records 1–16 can move: their returns, SPA and DSR carry no fee, and their cost check already passes at the higher cost. Records 59, 63 and 66 are scored on returns past 2026-03-31. Both reasons are spec 00181's D2, and neither set is this topic's.
- Spec 00181's D3 (only the fee part of each registered per-side cost moves, by the record's own split), D4 (readings, never trials), D5 (each record first reproduces its registered metrics at its registered cost; a record whose control fails gets no reading) and D6 (the hash rule) are the terms a rebuild is read under.
- What each `run_ref` document records, and whether it fixes each driver's method enough to rebuild it, is not yet read.
## Suggested next steps
- Read each of the 24 records' registry entry and its `run_ref` document, and list per record whether its method, dataset, window and seeds can be reconstructed from the tree. A record that cannot be reconstructed is dropped, with its reason recorded here.
- Write a spec at the next serial in `docs/specs/` that rebuilds the reconstructable drivers as ruleless subjects beside `cli/research/subjects_tier6.py`, under spec 00181's D3–D6.
- Gate each rebuild on reproducing its record's stored figures at the registered cost before any Tier 6 figure is computed. A rebuild that misses is an instrument finding, and its record stays unread.
- Take the spec's sha256 before any return is computed on real data, then append one reading per record that passes its control.
