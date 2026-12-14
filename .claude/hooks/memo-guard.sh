#!/usr/bin/env bash
# retire when: .local/memo.md is no longer the session's hand-edited queue, and no stamp is pasted by hand.
# Write-guard for .local/memo.md (hand-edited outside sessions, not version-controlled), and the placeholder-stamp
# refusal.
# A Write of the existing file is refused outright -- it drops whatever the rewrite forgot, and
# there is no history to recover from; only the Write that creates an absent memo is admitted.
# An Edit needs no Read of its own: it replaces an exact string, so a stale one fails instead of clobbering.
# Wired in .claude/settings.json: pre-write on Edit|Write (blocks), post-read on Read (reports). Shell writes
# bypass Edit/Write, which is why the grooming/auto-exec skills require memo edits to go through those tools.
# The line cap: pre-write refuses an Edit that leaves a line over it the file did not already hold; post-read
# names every line over it, for the shell writes above.
set -euo pipefail
mode="${1:?mode required: pre-write|post-read}"
CAP=1200
input="$(cat)"
# The fields are read one per line, so a newline in `tool_name` or `file_path` desynchronises them; not fixed, as
# the harness sets `tool_name` and a path with a newline is not the memo -- NUL-separating them moves the byte.
{ read -r tool; read -r path; read -r placeholder; } < <(python3 -c 'import json,re,sys; d=json.load(sys.stdin); t=d.get("tool_input",{}); print(d.get("tool_name","")); print(t.get("file_path","")); m=next((x.group(0) for x in re.finditer(r"(?i)[0-9x?]{2}:[0-9x?]{2}(?![0-9a-f])", str(t.get("new_string") or t.get("content") or "")) if re.search(r"(?i)[x?]", x.group(0))), ""); print(m)' <<<"$input")
# Every file, not the memo alone, before the memo's own checks -- a test module's or a hook's own cases spell the
# placeholders; a hex literal is no stamp.
if [[ "$mode" == pre-write && -n "${placeholder:-}" && "$path" != */tests/*.py && "$path" != */.claude/hooks/* ]]; then
  echo "memo-guard: BLOCKED. '$placeholder' is a placeholder stamp — paste the printed value of \`date -u\` or of the record (an mtime, a reflog, a PR's createdAt)." >&2
  exit 2
fi
case "$path" in
  */.local/memo.md|.local/memo.md) ;;
  *) exit 0 ;;
esac
case "$mode" in
  post-read)
    long="$(python3 -c 'import sys; cap = int(sys.argv[2]); print(", ".join(str(i) for i, l in enumerate(open(sys.argv[1], encoding="utf-8").read().splitlines(), 1) if len(l) > cap))' "$path" "$CAP" 2>/dev/null || true)"
    [[ -z "$long" ]] || printf '{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"memo-guard: .local/memo.md line(s) %s run past %d characters. Split each into sub-bullets, one fact or one open step each, in the next edit of its item."}}\n' "$long" "$CAP"
    ;;
  pre-write)
    [[ -f "$path" ]] || exit 0
    if [[ "$tool" == Write ]]; then
      echo "memo-guard: BLOCKED. A wholesale Write of .local/memo.md drops whatever the rewrite forgot and there is no history — use Edit." >&2
      exit 2
    fi
    long="$(python3 -c 'import json, sys
t = json.load(sys.stdin).get("tool_input", {}); cap = int(sys.argv[2])
before = open(sys.argv[1], encoding="utf-8").read()
old, new = t.get("old_string") or "", t.get("new_string") or ""
after = before.replace(old, new) if t.get("replace_all") else before.replace(old, new, 1)
held = {l for l in before.splitlines() if len(l) > cap}
print(next((i for i, l in enumerate(after.splitlines(), 1) if len(l) > cap and l not in held), ""))' "$path" "$CAP" <<<"$input" 2>/dev/null || true)"
    if [[ -n "$long" ]]; then
      echo "memo-guard: BLOCKED. This edit leaves line $long of .local/memo.md over $CAP characters — break the state into sub-bullets, one fact or one open step each." >&2
      exit 2
    fi
    ;;
esac
exit 0
