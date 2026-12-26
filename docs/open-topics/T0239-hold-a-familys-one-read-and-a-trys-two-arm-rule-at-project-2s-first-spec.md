---
status: open
ripe_when: 'a milestone: the first spec that specifies a try of bucket M is being written, project 2 of spec 00185 — check: `grep -l -E "\bM[123]\b" docs/specs/*.md` prints a spec above serial 00185 that specifies a try; the funding read''s own spec names `M1` and is a read, not a try, so it does not count'
---
# Hold a family's one read and a try's two-arm rule at project 2's first spec
## Context — what
Spec 00185's D6 gives bucket M ten tries and says a family has at most one read that is not a try, written and hashed before it is run: `M1`'s is the funding read, `M3`'s the planted-pattern check, `M2` has none. Its D7 gives a try two verdicts and no third, and plan 00185's Settled item 12 writes a try's rule as one conditional expression of two arms, `"park" if lines.ahead else "reject"`, `lines` the run's `Lines` from `cli/alpha/perp_lines.py`; a line a try's spec adds joins the condition and adds no arm. Neither rule has a holder in code. `cli/research/command.py` counts a family's tries and refuses a subject of a capped family that declares a stop, and the subjects' contract case holds a registered subject of a capped family to no stop; a run of a subject that has no rule is counted nowhere, and nothing reads the form of a rule. The master plan's Bucket M paragraph (`docs/research/00.master-plan.md` §5) states both rules in prose. This topic carries them to the spec that first writes a try's subject.
## Why this matters
The count of tries is the programme's only multiple-testing control, and D7's pass mark is set for ten. A second read of a family that is not a try is a look at the design window the count does not see: the family's tries could then be written on a window it has looked at once more than D6 allows. A rule that could give neither verdict would leave a run's figures withheld and its attempt open, held for a re-run.
## Findings so far
- The owner registered this topic on 2026-12-26, asked "may I register a topic that holds project 2's two rules (one non-try read per family, and the two-arm rule of a try's subject) until its first design is written?", by 2026-12-26T15:18:27Z: "yes, please register the topic".
- `R1`'s subject is the nearest model for the rule's form and not for its stop: `cli/research/subjects_r1.py` returns `"park" if … else "reject"` and declares a `no_verdict`, which a capped family's subject may not.
- What each family's one read is, as the tree stands: `M1`'s funding read is specified under its own spec after this branch merges and has not been run; `M3`'s planted-pattern check and any read of `M2` do not exist.
## Suggested next steps
- In project 2's first spec, name for the try's family the read it has had that is not a try, with its spec hash and its reading, or say it has had none, and state that the family takes no second; read `docs/reference/reading-ledger.jsonl` and `docs/reference/trial-registry.jsonl` for the family's key before writing that sentence.
- Write the subject's rule in that spec as the one expression `"park" if lines.ahead else "reject"`, any line the spec adds joined into the condition, and declare no `no_verdict`.
- Decide in that spec, with the owner, whether code should hold either rule from then on — a case in `tests/test_research_subjects_contract.py` that reads the form of a capped family's rule, or a count of a family's runs of a ruleless subject — and land the holder with that spec's plan or record the drop and its reason here.
- Close this topic in the pull request that lands that spec.
