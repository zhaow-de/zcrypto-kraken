# Implementer contract

`infra/scripts/launch-read.py brief <brief> --contract` appends this contract and the standing lines together: a brief that carries the contract and no `## Standing lines` block is incomplete — stop and report that. What follows is what an implementer adds to those lines.

## The tree

- No network call: no `git fetch` or `git pull` (a `--dry-run` fetch contacts the remote all the same), no `gh`, no endpoint. The merge base is the local `origin/develop`; a check that wants a fresher ref reports that instead.

## The tests

- Before each commit, run the tests `infra/scripts/consumers.sh --tests --direct <path>` lists for each changed file and the file's own test; a code file with none listed runs its own test, the empty list going in the report — the list is held in `T`, `T="$(infra/scripts/consumers.sh --tests --direct <path>)" || true`, and `pytest` runs as `[ -n "$T" ] && uv run pytest $T`, because an empty `$T` runs the whole suite. Per commit, `-m "not slow"`. The tree-walker union, `consumers.sh --tests <path>` without `--direct`, runs once over the branch as the last step before its push, after its reads and folds, a `slow` case (`tests/slow-cases.txt`) only where its file is a `--direct` reader of the branch's changes.
- Stage by explicit path, new files first, then the gate: `pre-commit run -a` reads tracked files only, so an untracked test is invisible to it and a clean gate says nothing about it.
- A commit split by file kind is checked in a scratch worktree at each piece's tree before the pieces are committed when a piece changes code or tests: a red intermediate commit is a bisect trap the next reader pays for.
- A fixture that sits equally far from the two states the test separates is vacuous: a symmetry noticed at design time is broken before the case is written, never left for the probe to find.
- A case for a refusal asserts the reason the refusal gives — its message or the rule it names — not the stop alone.

## The probes

- A guard is probed on a `full` tier (`infra/scripts/tier.py`) through its own `-k` case, on `light` one probe per new guard file; never through a `slow` case, the report saying `probe skipped: slow case`. A probe's command, and its verdict line pasted from the script's output, go into the report; the orchestrator keeps them, each under the commit whose guard it proves, in `probes.md` in the reads' report directory, where the reads re-run them, and pastes the PR body's test plan from that file; no commit is made to record one.
- A red reading is each new case failing on its own assertion — a collection error is none — taken in a detached worktree at the base revision, before or after the code, never by hand-swapping a file in the working tree.
- A `bash -c` probe command's trap names absolute paths.
- `infra/scripts/prove-inert.py` gates the claim that a diff is prose-only, never the change itself: a refusal means the commit does not say prose-only, not that the file is left unfixed.

## The record

- Never an amend: a fix is a new commit.
- An `add` and a `commit` in the branch's worktree are each their own Bash call, nothing beside it, its result read before the next; a command run inside a scratch tree of the dispatch's own is outside this line; bash-guard admits a batch inside one call, so this line is its only stop.
- The return is status, commits, one test line and concerns.
