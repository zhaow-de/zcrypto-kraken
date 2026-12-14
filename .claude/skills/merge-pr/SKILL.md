---
name: merge-pr
description: Use when a reviewed pull request is ready to merge and the clone needs cleanup. Dependabot PRs are the dependabot skill's.
allowed-tools: Bash(git status:*), Bash(git checkout:*), Bash(git pull:*), Bash(git branch:*), Bash(git ls-remote:*), Bash(git push:*), Bash(git fetch:*), Bash(gh pr:*), Bash(uv run python infra/scripts/merge-gate.py:*)
---

# merge-pr

## Overview

Merging a PR is a shared, hard-to-reverse action: gate it on verification first, then clean up local state safely.

PRs handled by this skill **always merge with a merge commit** (`--merge`) — never squash, never rebase. (The one deliberate exception in this repo is Dependabot PRs, which the `dependabot` skill squash-merges so each bump lands as a single commit — they are not handled here.)

## When to use

- The user confirms a PR is reviewed/ready and asks to merge it and/or clean up local branches.
- Finishing a Claude-authored PR after the user's review.

**Not for:** opening/creating PRs; deciding *how* to finish a branch (see superpowers:finishing-a-development-branch); merging into `main` (release-only — use the `/release` skill).

## Step 1 — Identify the PR

```bash
gh pr view <number> --json number,headRefName,baseRefName,state,isDraft,headRefOid
```

(Omit `<number>` to use the current branch's PR.) Record `number`, `headRefName` and `baseRefName`.

## Step 2 — The merge gate (STOP if it fails)

Run the evaluator from the branch's checkout — its change-index arm reads the index from the working tree. It fetches what it reads and prints `GATE PASSED` or every failing gate with its remedy (`tests/test_merge_gate.py` drives every arm):

```bash
uv run python infra/scripts/merge-gate.py <number>
```

It holds what GitHub does not: the base is `develop`, never `main`; the merge is conflict-free (`UNKNOWN` is GitHub still computing — wait a few seconds and re-run); the body's `Read before push by:` line names a model at the floor and the PR head, with the exemptions and the later heads the gate admits (`open-pr`'s Body item 3 writes the line); every commit of the branch states its ambient growth and none mixes claude-kind files with another kind; a keyed branch has its change-index row; and a head lacking `develop`'s tip whose diff touches a path whose push builds the engine image is refused, GitHub reporting it clean. GitHub's branch protection holds the rest — a draft, a missing required review, a red or unfinished `Full test suite` (`.github/settings.yml`) — so `GATE PASSED` can print while CI is still running, and `gh pr merge` is then what refuses.

**If a gate fails:** report which one and why, ask the user to resolve it, then **STOP**. Do not merge.

## Step 3 — Merge

Merge only on a `GATE PASSED` printed after the last push to the branch and the last move of `develop`:

```bash
gh pr merge <number> --merge --delete-branch
```

`--merge` keeps per-commit history and the `Co-Authored-By:` trailers. `--delete-branch` merges and deletes the remote branch first, then fails its local step while a worktree holds `develop` or the branch, from either checkout: read the PR state before re-sending anything.

## Step 4 — Sync develop (never through a dirty worktree)

```bash
git status --porcelain
git branch --show-current
```

On `develop` with a clean tree, `git pull --ff-only`; not a fast-forward is a STOP (never a local merge commit). On `<headRefName>` with a clean tree, `git checkout develop` first — that branch is yours, no peer holds it. Otherwise — a dirty tree, or a branch a peer session may hold in the shared checkout — do not switch; move the ref without touching the worktree:

```bash
git fetch origin develop:develop
```

A refspec without `+` fast-forwards a branch that is not checked out and refuses anything else, the current branch included: a refusal is a STOP and a report, never a `+` or a `--force`. This line stands in wherever the pull cannot run — never nothing: `git fetch --all --prune` alone advances `origin/develop` and leaves the local `develop` at the pre-merge commit, the red one the PR may have existed to fix. One dirty tree is pulled rather than reported: a file the merge carried byte for byte — the records PR's `docs/reference/deploy-log.jsonl` rows — in one call whose diff gate precedes the discard, `git fetch origin && git diff --quiet origin/develop -- <file> && git checkout -- <file> && git pull --ff-only`, so the checkout drops nothing the merge does not hold and a non-empty diff stops the chain before it; any other dirty file keeps the STOP.

## Step 5 — Delete the local branch

```bash
git branch -d <headRefName>
```

Run git from the repo root. `-d` needs only that the current branch is another one; when Step 4 left you on `<headRefName>` (a dirty tree), the delete waits with the switch. Because the PR merged with a merge commit (Step 3), the branch is fully integrated and `-d` succeeds. (If `-d` ever errors "not fully merged" **and** the PR shows merged **and** the remote branch is gone, the work IS integrated — `git branch -D <headRefName>` is then safe.)

Before `git branch -d`, a worktree the branch had is removed: first every `wt-*` a read left under its `.tmp/reads/<name>/` — a reader's checkout, every vault file in it — is `git worktree remove --force`d, once `git worktree list` and the read's task show it is not running; then its `.superpowers/sdd/<plan>/` and the `*.md` and `ledger.jsonl` of each `.tmp/reads/<name>/` are copied into the main checkout's `.local/reads-archive/<headRefName>/`, because `git worktree remove` deletes them.

## Step 6 — Confirm the remote branch is gone

```bash
git ls-remote --heads origin <headRefName>
```

Empty output = deleted (expected from Step 3). If it still prints a ref, **warn** the user, then delete it:

```bash
git push origin --delete <headRefName>
```

## Step 7 — Fetch all remotes + prune

```bash
git fetch --all --prune
```

## Report

Summarize: PR merged (or which gate stopped you), develop synced (pull, or the `develop:develop` fetch, or the refusal that deferred it), local + remote branch deleted, prune done.
