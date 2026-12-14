# The memo protocol — `.local/memo.md`

**One writer:** a payload session sends `zcrypto-marco` the exact text and where it goes; marco writes, and records the `sha256 · lines · bytes` chain in `.local/coordination.md`. The memo is written when a PR opens or merges, the owner rules, a topic is registered or resolved or a branch parks; the branch's own ledger carries the steps between. The memo lives in the main checkout under `.local/`, which `infra/scripts/sweep.sh` reads from any checkout.

The human gates below attach to the operations themselves, not to whichever skill loaded this file.

## The file

`.local/memo.md` is the user's personal working memo — gitignored, hand-edited between sessions, not version-controlled: nothing deleted from it is recoverable. Canonical sections:

| Section | Role |
|---|---|
| `NEW IDEAS` | idea inbox, ~one paragraph per idea (points↔paragraphs are usually 1:1 but can be m:n) |
| `WORK-ITEMS QUEUE` | the intermediate backlog; each `###` heading is a user-curated **milestone** |
| `DONE ITEMS` | one line per finished item a still-queued `DependsOn:` names, awaiting verified purge |
| `ABANDONED ITEMS` | ideas decided against, each with its decision date |

- Each `##` section carries a one-sentence description directly under its heading — standing text for both readers, preserved through edits.
- Non-section scaffolding — the file title, horizontal rules, anything outside the four sections — is preserved untouched.
- If the live headings differ from the canonical four, surface the mismatch and agree the mapping (or a one-time restructure) with the user before editing anything.
- `last-grooming-section-at:` (frontmatter) is stamped at the close of a FULL grooming run; an ad-hoc operation leaves it, so the next full reconciliation re-scans a window covering them — idempotent by construction. Absent, or not a parseable timestamp → agree a baseline with the user and set the key.

## Tooling discipline — every touch

- **Re-read the file first.** A copy already in context is stale by definition.
- **The Edit and Write tools, under the hook.** `.claude/hooks/memo-guard.sh` (wired in `.claude/settings.json`) refuses a write without a fresh read, instructs the read-back after, and invalidates after each write, so a multi-edit pass re-reads before each further edit. A shell write bypasses the hook and is never used (no count command: the memo is unversioned, and a touch leaves no record in the tree).
- **Anchored edits** — the hook refuses a `Write` of the existing file.
- **Outside the purge gate (human-gated, below), deletion is what the ad-hoc procedures and grooming's Step 2 name**, and the text an item's replaced state supersedes; other prose is condensed or relocated (no count command: the memo is unversioned, and a touch leaves no record in the tree).
- **A block that moves is inserted at its new home before it is removed from its old one** — the owner may read the memo between the two edits.
- **An item's state is replaced when it changes, never appended to** (no count command: the memo is unversioned, and a touch leaves no record in the tree).
- **Privacy.** The memo is the user's private journal: never paste its content into a subagent prompt, never run a subagent on this file in any role, and memo text never lands verbatim in a git-tracked file — a new or revised topic paraphrases (no count command: a prompt leaves no record in the tree). `WP<N>` labels stay out of git-tracked files: `tests/test_internal_terms_not_operator_visible.py` enforces it, its `_WP_CARRIERS` naming the exceptions.
- **Git-tracked files this machinery produces** (new or revised topics, the `docs/open-topics/README.md` index) land through the repo's normal conventions — gate, review, branch, PR — not as a side effect of memo work.

## Item shape and sequencing

- **Queue item** (short lists — no grouping): a bold `T<NNNN> — subject` line, then **sub-bullets** — `Who: … — Size: S/M/L`, `Why: …`, `DependsOn: …` (prerequisites — items, T-topics, or a named trigger/date; "—" when free), and a `Due:` per dated step (below). Sub-bullets, not inline fields: the memo is read by human and AI alike, and scanning beats parsing.
- **Long lists** (rule of thumb: ~8+ active items, or natural clusters): group into work packages — a level-4 header `#### WP<N>: <name>` with the same sub-bullet fields at package level, then its items, one T-topic each.
- **An item is its bold line AND every bullet indented under it** (no count command: the memo is unversioned, and a touch leaves no record in the tree). A rewrite that reads only the head line rewrites what it read and leaves what it did not, and each later scan re-reads that head line and confirms the same mistake; so a condensation reads the whole block.
- **Status marker.** A queue item's line opens with ⬜ while nothing of it has landed and 🔄 once part has; a finished item is deleted (*done*, below), not marked.
- **A dated step carries a `Due:` field.** A sub-bullet `Due: <YYYY-MM-DD> — <what is due>`, one per dated step, an item that waits on a day included: `infra/scripts/ops-daily.py report` prints each field whose day has come under `## Memo`, and the daily pass hands it to marco (`zcrypto-daily-ops` step 5c) on each pass until the field is re-dated or goes with its step. A day written elsewhere in an item is read by no pass. The queue section holds no fenced code block: the report refuses a memo that carries one there.
- **The list IS the schedule**: ordered as the suggested execution sequence, the next work item on top, and nothing above something it depends on.
- **A `DependsOn:` that names an artifact states whether the artifact EXISTS.** "Read X first" and "build X first" compress to the same reference and fail differently. The work to produce a missing prerequisite is itself a queue item, sequenced above its consumer.
- **Milestones carry no `DependsOn:` line**, their dependency being weak; milestones appear in dependency-true order, and an item is eligible for pickup when its own `DependsOn:` is satisfied.
- An added item takes the index's title wording as its subject and **condenses** the topic's own text into `Why` — the clauses that matter for this milestone, not a paste; detail stays in the topic file, reachable through the `T<NNNN>` reference.
- **Every live topic has its own item.** Each `docs/open-topics/T*.md` whose status is open or partial heads one queue item by its serial, since the memo is where a topic is picked and a topic without a line is invisible at pick time (no count command: the memo is unversioned; per live topic, an item head under `## WORK-ITEMS QUEUE` matches `^- (🔄|⬜) \*\*T<NNNN>\b`).
- **A line holds one state.** An item's state that runs past a few clauses is broken into sub-bullets, one fact or one open step each — a line grown long is the sign that state was appended where it should have been replaced, and `.claude/hooks/memo-guard.sh` refuses an Edit that leaves a line over 1200 characters.
- **A finished sub-item goes.** A sub-bullet whose work is done is deleted in the edit that finishes it, unless a still-open sub-item or a queued item names it; then it stays, one line, until that dependant closes.

## How references resolve

| Reference | Resolves to |
|---|---|
| `T0028` | `docs/open-topics/T0028-*.md` — or `docs/open-topics/archive/T0028-*.md` once resolved; the `docs/open-topics/README.md` index links whichever is current |
| `spec 00060` / bare `00060` | `docs/specs/00060-*-design.md` (its plan: `docs/plans/00060-*.md`) |
| `iter-082` | the row whose `iter` cell carries `iter-082` in `docs/reference/change-index.md`; its `PR` cell names the pull request that carries the iteration — which a row written before its merge has not delivered yet, so read the PR's state before marking anything done — and `gh pr view <N>` prints that PR's description |
| `PR #143` | `gh pr view 143` |

## Ad-hoc procedures — mechanical, single-item, nothing else

Appliable by whoever follows this protocol: the joint grooming conversation, or a human-launched `/zcrypto-auto-exec` run — the launch is the human trigger. They are never a route into the human-gated operations below.

- **done** (`T9999 is done`) → find the `WORK-ITEMS QUEUE` item(s) referencing that topic and **delete** them; the evidence is the merged PR and its commits, never the memo. (no count command: the memo is unversioned, and a touch leaves no record in the tree) Move an item to `DONE ITEMS` instead — one line: the subject, the PR, the date — only when a still-queued item's `DependsOn:` names it; on the read-back, grep the topic id across the whole memo and confirm it stands nowhere in `WORK-ITEMS QUEUE`.
- **partially done** (`T9999 is partially done`) → **delete the finished sub-items**; never annotate them in place, and never write what was implemented, measured or found — that is the commit message's. (no count command: the memo is unversioned, and a touch leaves no record in the tree) When the remainder changed *shape* — scope shrank, effort resized, prerequisites moved — rewrite the item's **subject**, **Size**, **DependsOn** and **Due:** to describe the remainder alone, then **re-order the milestone list** so it stays a dependency-true suggested sequence.
- **insert** (`T9999 registered — insert into queue`) → for a newly registered topic: add a queue item in the standard shape — a day its topic's `ripe_when` names among its `Due:` fields — at its **dependency- and priority-correct position** in the milestone list.
- **work-shaped argument** (`iter-290 (PR #1332) has been merged`) → resolve the delivered work to its topic(s) first — the iteration's row in `docs/reference/change-index.md` and the pull request that row names — then apply *done* / *partially done* to each matching item. Ambiguous resolution (several topics, different completion states) → ask, not guess.

**All forms**: touch nothing else — no discovery, no purge, no `NEW IDEAS`, no frontmatter timestamp. No matching item → say so and stop.

## Human-gated operations — live user confirmation, whoever loaded this file

- **`NEW IDEAS` dispositions** — a point leaves the inbox through the joint conversation (grooming Step 1) and no other way; undecided is the default and stays.
- **The `DONE ITEMS` purge** — numbered display, citation re-verification, ONE batch confirmation; that confirmation is precisely the deletion license. An item the discussion reveals not-done moves back to the queue.
- **Milestone re-grooming** — the goal question, the completeness sweep, sizes and sequence — settled jointly (grooming Step 3).
