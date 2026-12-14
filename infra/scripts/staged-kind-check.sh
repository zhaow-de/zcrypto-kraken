#!/usr/bin/env bash
# retire when: .cz.toml's bump_pattern drops the `claude` type, a CLAUDE.md or .claude/ change then free to share a commit with any file.
# claude-kind files (.claude/ but .claude/hooks/, and CLAUDE.md) never share a commit with another kind;
# a hook is program code and rides with its tests.
# Stage by explicit path, one kind per commit.
set -euo pipefail
staged=$(git diff --cached --name-only)
[ -z "$staged" ] && exit 0
# The hook sees the index against HEAD, so `git commit --amend` passes it whatever the commit ends up holding;
# `guidance-guard.py --range`, which `merge-pr`'s gate runs, refuses the mixed commit at merge however it was made --
# an amend or a `SKIP=staged-kind` commit.
# A merge stages what the other side changed since the base -- kinds the author chose neither of and cannot
# split -- so those files get a pass; only those, or a stopped merge admits anything staged beside them (a file
# only our side changed is already in HEAD, and a merge never stages it).
mergehead="$(git rev-parse --git-dir)/MERGE_HEAD"
if [ -f "$mergehead" ]; then
    candidates=""
    while read -r theirs; do  # one line per merged head
        base="$(git merge-base HEAD "$theirs")"
        candidates="$candidates$(git diff --name-only "$base" "$theirs")
"
    done < "$mergehead"
    candidates="$(printf '%s' "$candidates" | sed '/^$/d' | sort -u)"
    staged="$(comm -23 <(printf '%s\n' "$staged" | sort -u) <(printf '%s\n' "$candidates"))"
    [ -z "$staged" ] && exit 0
fi
claude=$(grep -E '^(\.claude/|CLAUDE\.md$)' <<<"$staged" | grep -cvE '^\.claude/hooks/' || true)
other=$(($(grep -c '' <<<"$staged") - claude))
if [ "$claude" -gt 0 ] && [ "$other" -gt 0 ]; then
    printf 'claude-kind files mixed with another kind — split the commit (one kind per commit):\n'
    while IFS= read -r path; do printf '  %s\n' "$path"; done <<<"$staged"
    exit 1
fi
