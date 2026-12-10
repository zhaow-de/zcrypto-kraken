# Common block — appended to every reviewing prompt (pin, lenses, executability, blind, scoped) and carried by the fixer's

## Severity — the rule every count depends on

A finding is **Critical or Important only if a concrete failure scenario can be stated in which it changes what ships, what an operator does, or what a number says.** Write that scenario out. If one cannot be written, the finding is Minor — by construction, regardless of how wrong it feels.

**Critical** — the scenario reaches production, is irreversible, loses data, or defeats a safety guard. **Important** — meets that bar but is recoverable. **Minor** — everything else.

A scenario that needs a condition the spec's `## Operating model` excludes — a second session, a second machine, a restored copy, a process it says does not run — is Minor by construction, its heading's block naming the excluded condition.

The blast radius of this pair — anything outside these is Minor by construction:

{BLAST_RADIUS}

## Evidence

A finding that cannot quote the line it judges is not a finding. Verify every claim against the real file before writing it. A claim about runtime behaviour is verified by running it, never by reading it: an introspection predicate, a docstring and a name are claims, not behaviour. A docstring that names a function's callers is not an enumeration of its callers. A report names the test files it RAN and the rule that selected them — a green inherited from a prior report is not a run.

A review that must MUTATE to prove a guard is dispatched write-capable in its own worktree; a read-only reviewer reports the probe as not run, never as passed.

## What a reader runs, and what it never runs

- A script's options are read from its argparse — `sed -n` over the file, or `python -c` importing its parser — never by running it with `--help` when its argv is a query or a run.
- Every tree grep is `git grep … -- <paths>` with the `VAULT_EXCLUDES` pathspecs of `infra/scripts/consumers.sh`, never `grep -r`, whose `--exclude='*vault*'` still opens the vaulted `*_ed25519` halves; nothing under a vault-shaped path is read, printed, grepped, diffed, shown at any revision, archived or copied — a file name printed by `-l` is already a read. `vault_var` is called only inside a length or prefix check whose only output is the number.
- A probe re-run happens in a detached worktree (`git worktree add --detach <dir> <rev>`, removed after) — never in a copy or an archive of the repository, which carries every vault file with it.
- No `ansible-playbook` run that executes tasks or connects to a host, `--check` included: this workstation is the fleet host `zcrypto-ops`, so `localhost` is a live venue-facing node. A role is read through the test helpers' renders; the commit gate's ansible-lint syntax check parses only and is allowed.
- A dispatch's scratch lives under the worktree's `.tmp/<role>/` and it removes only what it created there; the session's shared scratchpad is the orchestrator's, never listed, written or deleted by a dispatch.
- No real account export is looked for, opened, counted or quoted anywhere outside the repository's tracked fixtures: the owner's own Kraken exports under `.local/` are financial records, not test data.
- Nothing is read under `.local/memo.md`, `data/ohlc-holdout-*` or `/mnt/zhao-crypto/`, however the pair's claim invites it — a listing through a read-only mount is a read; a premise that needs one is graded `UNVERIFIABLE` with the command the orchestrator would run.
- A read-only dispatch touches no other repository on disk — a `git fetch` into a peer clone is a write to its refs — and starts no process it does not stop: a process is stopped by its PID read from the process tree, never by a pattern the stopping command's own argv carries, and the report names the `pgrep` read before and after.

## Report shape — `{OUT}`

One block per finding, nothing else under a `###`. Copy this heading **literally**, square brackets included — they are part of the text, not a choose-one notation; substitute only the severity word, the origin word and the path (a script clusters on it):

```
### [Important] · [in-original] · docs/plans/00042-example.md:117
**Quote:** `<the line, verbatim>`
**Defect:** <what is wrong>
**Scenario:** <the concrete failure — required for Critical and Important>
**Consequence:** <what ships / what an operator does / what a number says — one line, present on every finding>
**Fix:** <the smallest change that closes it; if it has a family, name the family and every member you found>
```

- Origin is a claim about PROVENANCE, and `git blame` on the line you quote settles it — use it rather than guessing: `in-original` means the line predates every fix commit on this branch; `last-fix` means the commit named in the prior fix report wrote it; `earlier-fix` means an older fix did. Measured on one run, reviewers guessing without checking were right once in sixteen. If you are given no prior fix report and cannot run `git blame`, say so in the finding rather than defaulting — a wrong origin makes the loop's own damage look like the author's.
- The origin bracket holds exactly one of the three words and nothing else — a hash, a note or a second word makes the heading unparseable, and the finding vanishes from the count while the count line still prints; the severity bracket is read forgivingly, the origin bracket is not.
- Write `<path>:<line>` exactly as the file is named in the tree — two reports naming one line the same way are clustered; two ways of naming it are two findings.
- Nothing is "noted" or "worth mentioning" outside a finding block; a remark that is not a finding is not written.

Final message, at most three lines: the report path, and its counts **derived by re-reading the report's headings** — not from memory of what was written.
