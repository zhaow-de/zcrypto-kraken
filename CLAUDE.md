# CLAUDE.md

## Orientation

`zcrypto-kraken` is a crypto quant trading project targeting Kraken (spot + spot-margin); the phased master plan is `docs/research/00.master-plan.md`; the `zcrypto` command is the Typer app in `cli/__main__.py`.

- Run all Python through **uv** — `uv sync`, `uv run zcrypto [args]`, `uv run pytest [path::test]`, `uv add [--dev] <pkg>`.
- Layout: `cli/<name>/command.py` per subcommand; `zcrypto.toml` is the app config; `docs/` = `research/`, `reference/`, `universe/`, `open-topics/`, `specs/`, `plans/` — no Markdown file directly under `docs/`; `data/` is the data root; `.local/` is gitignored and KEPT, `.tmp/` is disposable; fleet hosts and access: `docs/reference/fleet.md`.
- Every branch is cut from `develop` and merges by PR into `develop`; `main` is release-only, and `.github/settings.yml`'s protection refuses a direct push to either. Commits follow Conventional Commits, type `claude` for `CLAUDE.md`/`.claude/` changes, `.claude/hooks/` excepted (`.cz.toml`); the `staged-kind` hook and `merge-pr`'s gate refuse a commit that mixes those with other files — an amend lands the mix past the hook, the gate catches it.
- Unversioned data — `data/` or another gitignored path — is copied aside before a tool rewrites it, and the copy is deleted after the last verification that could read it: there is no undo. A scratch worktree that symlinks a canonical dataset unlinks it before `git worktree remove`, and the main checkout's `data/` listing is read afterwards.
- Four named sessions share this repo (`docs/reference/multi-agent-protocol.md`); `ListAgents` prints which one you are.

## Tooling

- Python is 3.15 (`.python-version`); PEP 758 makes `except ValueError, IndexError:` valid — do not flag or "fix" it in review.
- A new Markdown file is written with one line per paragraph and per list item — no filler blank lines; a fenced block keeps its own lines; an existing file is left as it is.
- The commit gate is `uv run pre-commit run -a`; a run that rewrites files reports Failed, the rewrites unstaged — re-run until clean, then stage them.

## Secrets

- Never print a container's environment on the engine host `zcrypto` — `docker inspect … {{json .Config.Env}}` / `{{json .Config}}`, `docker exec … env`, `docker compose config`: `zcrypto-engine` carries the live Kraken trade key and the Loki push password as env vars; scope every inspect to the field you need (`.Mounts`, `.State`, `.Config.Image`, `.Config.Entrypoint`, `.RestartCount`) and name those fields in a subagent's dispatch prompt.
- Never run `ansible-inventory --host`, `--list`, or `--graph --vars` — all three print every vault secret in cleartext; `infra/ansible/scripts/vault-pass.sh` refuses those ancestries.
- `kraken-cli` is workstation-only — never install or invoke it on a remote host (engine node, capture pair, NAS, bridgehead).

## Guards and proofs

- A commit that adds or changes a guard (test, assertion, hook, alert rule, checker) proves it with `infra/scripts/mutate-probe.sh`, never a hand-rolled mutate-and-restore loop — what each tier probes is "The probes" in `.claude/skills/zcrypto-plan-review/references/implementer-contract.md`.
- A figure, a stamp, a result line or a claim about the tree, a library, a venue or a host — in a commit message, a record, a ruling, a brief, a drop reason or a reply — is read from the file, the record or the command that holds it before it is written, and a printed value is pasted from the command that printed it, never typed from memory or an estimate; a figure or premise nothing yet holds is measured first, or written as unmeasured.
- A comment or docstring earns its place only if a reader would act differently without it, and one that stays is correct — state and decisions stay; an event (what was measured, read, found or corrected) goes to the PR body; a commit message says what changed.
- A spec whose sha256 is stored as a registry record's or a reading's `spec_hash` is immutable — a change is a new spec and a new record, never a rewritten hash (`tests/test_trial_registry_provenance.py`).
- `tests/test_internal_terms_not_operator_visible.py` keeps internal tracker tokens off the operator-read surfaces and prints the remedy; never widen its allowlist.
- A test that reaches a venue is opened by `ZCRYPTO_LIVE_VENUE_TESTS` alone, its gate a form `tests/test_live_venue_opt_in.py` admits; a reachability probe may fail a test, never skip it.
- A lesson — *it was mine*, *I mistakenly*, *the third time*, *a miscount* — goes through `infra/scripts/append-lesson.py` into `.local/agent-lessons/<session>.jsonl` the moment it happens.

## Ledger, topics, specs, PRs

- `.local/memo.md` is the work ledger and queue — `zcrypto-marco`'s alone; its protocol is `.claude/skills/zcrypto-grooming/references/memo-protocol.md`.
- A follow-up parked for later is a topic, `docs/open-topics/T<NNNN>-<slug>.md`, opened and closed through the `topic-ops` skill, which holds the shapes its `ripe_when:` takes and when a topic is `resolved`.
- A change whose design choices are still open takes a committed spec `docs/specs/<serial>-<topic>-design.md` and plan `docs/plans/<serial>-<feature>.md` (5-digit serial, the next above the highest in `docs/specs/`), reviewed by `zcrypto-plan-review` before Task 1; a design settled by a ruling or topic that predates the branch is implemented directly.
- `docs/reference/change-index.md` maps each keyed PR to its `iter-NNN`, spec and topic, its row written by `open-pr`'s Step 4. An iteration's serial is the index's highest plus one, minted when the branch is cut — `open-pr`'s Step 2 refuses a mismatch.
- A different agent from the author reads a branch before push — the reads its kind owes are `open-pr`'s Body item 3 — and the PR body names who read it and the tip they read, which `merge-pr`'s gate checks; merge through `merge-pr`.
