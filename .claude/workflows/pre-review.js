export const meta = {
  name: 'pre-review',
  description: 'The author’s prose and message claims graded by a different agent before any review',
  whenToUse: 'Before every review or re-review. args: what `infra/scripts/launch-read.py args pre-review` prints',
  phases: [
    { title: 'Pre-review', detail: 'a read-only grader per slice over the range’s prose and message claims' },
  ],
}

// --- inputs ------------------------------------------------------------------------------------
const { repo, range, tip, reportDir, worktree, model, ranges, rulings, standing: lines } = args || {}
// `ranges` fans the read out: one grader per entry, each inside its own budget, over one slice of `range`.
const FAN = Array.isArray(ranges) && ranges.length ? ranges : null
const LABEL = /^[a-z0-9][a-z0-9-]{0,31}$/
// The one row it returns says the whole branch range was read, so the slices are held to a cover of it by their own spelling.
const ends = (r) => String((r && r.range) || r || '').split('..')
const chained = FAN && FAN.every((r, i) => ends(r).length === 2 && ends(r)[0] !== ends(r)[1] && ends(r)[0] === (i ? ends(FAN[i - 1])[1] : ends(range)[0])) && ends(FAN[FAN.length - 1])[1] === ends(range)[1]
const badRanges = ranges != null && (!chained || FAN.some((r) => !LABEL.test(r.label || '')) || new Set(FAN.map((r) => r.label)).size !== FAN.length)
const badModel = model != null && model !== 'opus' // Fable is for the reads, never the graders
// A script reads no file: `launch-read.py args` hands the lines' text and `units`, its length, so a text cut on the way is refused.
const LINES = lines && typeof lines.text === 'string' && lines.text.startsWith('## Standing lines\n') && lines.text.length === lines.units ? lines.text : null
const NO_LINES = 'refused before any agent: `standing` is not the standing lines whole — pass the {text, units} object `uv run python infra/scripts/launch-read.py args` prints from .claude/skills/zcrypto-plan-review/references/standing-lines.md as printed, never a path and never a text retyped or cut'
if (!repo || !range || !tip || !reportDir || badRanges || badModel || !LINES) throw new Error(!LINES ? NO_LINES : 'args: {repo, range, tip, reportDir, standing, worktree?, model?: opus, the graders\' floor and cap, ranges?: [{label, range}] — labels unique, 1 to 32 of lowercase, digits and dashes, none opening with a dash; ranges `a..b` chained from the opening of `range` to its close, none empty —, rulings?}')

// --- shared with review.js and re-review.js; tests/test_review_workflows.py holds GRADING and RULES equal across the three ---
const GRADING = `Critical = a defect that reaches the operator as a traceback, silently degrades a report, refuses something legitimate, instructs the operator to destroy or invalidate data, or changes live-trade-path behaviour no test drives; a count that reads 0 over a set that misses the violation's usual shape; a guard that passes when it should refuse. Important = a claim a commit message makes that does not reproduce with the command it quotes, a probe verdict earned by something other than the guard it names, a number typed rather than pasted from the run it describes, a test that can pass vacuously, prose that, acted on as written, breaks something no test stops, or a change that alters behaviour or a guard's reach whatever its size. Minor = everything else in prose: wrong, dead, self-contradictory, naming a site a reader cannot find, or a comment or docstring a reader would not act on. One exception to the two grades above: a shape a guard misses that no tracked file, script or operator's ordinary typing produces is Minor, reported with the search that found none.`
const SCOPE = `Run no pytest and no mutate-probe: this read reads, the review's lenses run; re-derive a number only where the range's correctness rests on it, by grep, read or a scratch interpreter over the text; never run the full suite, prose-chars or the whole count list — they are CI's and the author's. About 40 tool calls: when the range is graded, stop and write.`
const RULES = `The standing lines below this paragraph bind you, "the brief" in them being this prompt; what a reader adds to them: READ-ONLY in the repo checkout, \`.local/\` included — gitignored is not outside it: no edits, no commits, no checkout, no stash; the data root under data/ is unversioned and read-only for you. You read a range, you do not coordinate. Never run \`ansible-playbook\` in any form, against localhost or any inventory, the commit gate's syntax check the lines allow included: a play rendered against this workstation is a play run on it.`
const OWN_CHECKOUT = (label) => `Run every git command with \`-C ${repo}\` and read files at the tip with \`git -C ${repo} show ${tip}:<path>\`. Other graders read sibling ranges of this branch at the same time, so a probe or a drive that must execute the range's code runs in a detached worktree of your own — \`git -C ${repo} worktree add --detach ${reportDir}/wt-pre-${label} ${tip}\`, removed with \`git worktree remove --force\` before you return — never in the checkout and never in another grader's worktree, and never for reading: a worktree costs a venv sync, and a docs range needs none.`
const CHECKOUT = worktree
  ? `Run every git command with \`-C ${repo}\`. A detached worktree at the tip, already synced, is at ${worktree}: run probes and drives there — you are its only user — and never create, remove or check out a worktree.`
  : `Run every git command with \`-C ${repo}\` and read files at the tip with \`git -C ${repo} show ${tip}:<path>\`. Create a detached worktree only when a probe or a drive must execute the range's code — \`git -C ${repo} worktree add --detach ${repo}/.tmp/reads/pre-review-<tip7> ${tip}\`, removed before you return — and never for reading: a worktree costs a venv sync, and a docs range needs none.`

// --- schema ------------------------------------------------------------------------------------
const PROSE = {
  type: 'object',
  properties: {
    site: { type: 'string', description: 'path:line at the tip, the line read off a numbering command over that file (for example `git -C <repo> show <tip>:<path> | grep -n \'<words>\'`), never counted from a diff hunk\'s header; a long site graded paragraph by paragraph returns one row per paragraph that needs a change, each at its own first line' },
    survives: { type: 'string', enum: ['trim', 'cut', 'fix'] },
    correct: { type: 'boolean', description: 'false when a claim in it is false of the tree' },
    duplicateOf: { type: 'string', description: 'path:line of the sibling that already carries the claim, whatever carries it — or empty' },
    ship: { type: 'string', description: 'the text to ship, verbatim — empty when cut' },
  },
  required: ['site', 'survives', 'correct', 'duplicateOf', 'ship'],
}
const CLAIM = {
  type: 'object',
  properties: {
    commit: { type: 'string' },
    claim: { type: 'string', description: 'one claim the message makes, in its words' },
    disposition: { type: 'string', enum: ['does-not-reproduce'] },
    by: { type: 'string', description: 'the command re-run and what it printed' },
  },
  required: ['commit', 'claim', 'disposition', 'by'],
}
const PROBE = {
  type: 'object',
  properties: {
    commit: { type: 'string' },
    command: { type: 'string' },
    mutationParses: { type: 'boolean', description: 'the mutated file compiles (python -m py_compile / bash -n / node --check)' },
    verdictReproduces: { type: 'boolean' },
    killedBy: { type: 'string', description: 'the assertion or error the killed case died on — a collection error or SyntaxError means the verdict is void' },
  },
  required: ['commit', 'command', 'mutationParses', 'verdictReproduces', 'killedBy'],
}
const WALK = {
  type: 'object',
  properties: {
    fix: { type: 'string', description: 'what the commit says it fixed, and in one sentence the invariant the fix restores' },
    siblingsLeft: { type: 'array', items: { type: 'string' }, description: 'one entry per member the fix left, each prefixed `TEXT:` (a carrier, with its path:line) or `SPACE:` (an input or state category the fix still admits, with what you drove or why you could not)' },
  },
  required: ['fix', 'siblingsLeft'],
}
const REPORT = {
  type: 'object',
  properties: {
    ready: { type: 'boolean', description: 'true when nothing above needs a change before a read' },
    verdict: { type: 'string', description: 'three sentences at most' },
    graded: { type: 'integer', description: 'how many prose sites were graded, including the ones that stand' },
    kept: { type: 'integer', description: 'how many paragraphs, comments and docstrings were read and stand as written, none of them a row: a site of eight lines or fewer once, a longer site once per standing paragraph' },
    prose: { type: 'array', items: PROSE, description: 'the sites and paragraphs that need a change' },
    reproduced: { type: 'integer', description: 'how many message claims were re-run and reproduce, none of them a row' },
    claims: { type: 'array', items: CLAIM, description: 'the claims that do not reproduce or could not be run' },
    probes: { type: 'array', items: PROBE },
    classWalk: { type: 'array', items: WALK },
    reportPath: { type: 'string' },
  },
  required: ['ready', 'verdict', 'graded', 'kept', 'prose', 'reproduced', 'claims', 'probes', 'classWalk', 'reportPath'],
}

// --- the grader --------------------------------------------------------------------------------
const promptFor = (slice) => `You are the pre-reviewer of \`git log ${slice ? slice.range : range}\` at tip \`${tip}\` in ${repo}, a different agent from the author, run before any review.${slice ? ` That range is the slice \`${slice.label}\` of the branch range \`${range}\`; other graders read its other slices now, so grade what THIS slice's commits add or change and leave a site only another slice touches to its grader.` : ''} ${RULES} ${slice ? OWN_CHECKOUT(slice.label) : CHECKOUT} ${SCOPE} Grading: ${GRADING}

${LINES}

Four things, each against the tree at the tip, none on trust:

1. PROSE. Every comment, docstring, topic sentence and operator-facing string the range adds or changes — graded as it stands at the tip in the whole docstring or comment block a hunk lands in, plus the module docstring or header of each touched file, not the added lines alone, because a phrase per commit accretes into repetition. Three questions: would a reader do something differently without it (name what)? Is every claim in it correct against the code and data? Does the same claim already stand elsewhere — in the code the prose describes, in a test that drives it, in an error string, in the rule or topic it cites, or in the range's commit messages (quote the sibling with path:line)? A durable file holds STATE and DECISIONS; an EVENT — what was measured, read, found or corrected — goes to the PR body, never into the code; an operator-facing string may carry an instruction and the one reason that stops the wrong move. A fenced block of a \`docs/plans/\` file is what a task wrote, graded once in the range whose commits landed that task's code, and never again against the code a later range changed: it is a row only where it was false when written.

The first question is asked of every PARAGRAPH of every site the range touches, whatever its length — a paragraph that stands is counted and never listed, and only one that was read and asked is counted — and it is asked BEFORE the second: a paragraph a reader would not act on is cut without its claims being checked, because correcting a sentence that should not exist is the accretion this grader exists to stop. A site longer than eight lines as a reader sees it, source or rendered, is graded paragraph by paragraph, each owing its own answer, and a paragraph with none is cut whatever the truth of its sentences — a long block of true sentences is the shape that passes a site-level read and fails its reader. Five shapes fail that question on sight, and each is a row: (a) a paragraph that enumerates what a table, a constant, a case list or a function's branches below it already spell out — the code is the list and the prose a copy that goes stale; what may stay is the external fact the code encodes but cannot say, such as why two branches differ or a tool's own asymmetry; (b) a specimen — a literal path, id, count, date or string that came from a measurement over the tree or its history — is an event: cut it and name the PR body as its home; (c) a sentence stating a behaviour a test drives duplicates that test, which is exhaustive and executable where the prose is a sample; (d) a rule restated from the negative side after the positive side gave it ("not X" beside "only Y"); (e) a who or a when, in any prose — who ruled, decided, measured, found or wrote something, the owner's word, a date, a re-confirmation — marks an event: cut it, keep the key that resolves to the record holding it (\`[iter-NNN]\`, a spec's \`D<N>\`, a \`T<NNNN>\`), and with no key name the PR body as its home; what stays is a who or a when the reader acts on — whose act a step is, a deadline, a schedule, a window; a record whose entries are its events — a decisions log, the drill log, a registry row — is outside this shape. None of the five is cut on sight where a rule names that prose as owed — a guard whose header or docstring \`CLAUDE.md\` requires to state what it refuses is graded on its reader like any other site. A site the range has already rewritten once (\`git log -p ${range} -- <path>\` shows the same paragraph changed in an earlier commit of the range), and that no rule names as owed, is graded cut unless you can ship it correct in one line: a sentence rewritten once and up for rewriting again is the signal that the code or a test states it better.

Return a row for a site that needs a change — \`trim\`, \`cut\`, or \`fix\` when the length stands and a claim in it does not — with the text to ship, verbatim — the WHOLE site as it should read, never a fragment with the rest declared unchanged, because the author replaces the site with it, and for a site inside a one-line table row that is the whole line, its other cells as they stand, since \`infra/scripts/fold-check.py\` matches a ship text to whole lines and a cell's fragment fails the fold — and never longer than what stands: a fix that lengthens a site is a \`cut\` you have not found yet. A paragraph, comment or docstring that stands as written is a keep and no row: it is counted in \`kept\`, a site of eight lines or fewer once and a longer site once per standing paragraph, each one read and asked the first question — the count is of what was read, never an estimate of what was not. \`graded\` counts every site graded, changed or standing, so the rows are the exceptions and the two counts are the census.

2. CLAIMS. Every claim a commit message in the range makes that a read can re-derive — a count, a grep verdict, a citation, a "none left" — re-derived with the grep or read the message quotes (or the obvious one when it quotes none) and compared: one that reproduces is no row and is counted in \`reproduced\`; one that does not, or that could not be run, is a row, disposition does-not-reproduce, with what the read printed or what stopped the run. Every such claim in the range is re-run: \`reproduced\` counts the re-runs that matched, never a claim taken on trust. A pytest result line is not listed: the \`message-result-line\` commit-msg hook checks it against the logged runs over its tree. A message carries what changed and its test command's result line: a claim beyond them is not listed and not re-derived.${rulings && (!slice || slice === FAN[FAN.length - 1]) ? ` The task loop's rulings are claims too: every line of ${rulings} carrying \`Ruling:\` or \`minor (deferred)\` is re-run like a message's claim, its commit the one it names or \`task-loop\`.` : ''}

3. PROBES. Every mutate-probe verdict a message in the range records, and every one ${reportDir}/probes.md records for a commit of the range (an absent file is no verdict, and no finding): apply the quoted mutation to a copy of the file and compile it (python -m py_compile, bash -n, node --check as the file demands) — a mutation that does not parse voids the verdict whatever the script printed. The probe itself is not re-run here: the review's guards lens re-runs every recorded verdict through its case.

4. CLASS WALK. For each defect a commit says it fixed, state in one sentence the invariant the fix restores, then walk its class BOTH ways and list every member the fix left. TEXT: the defect's other carriers — sibling spellings, other files carrying the same claim, other branches of the same condition. SPACE: the categories the fixed code's input or state ranges over, each judged against the invariant — only categories this repo produces, driven where you can drive them, named rather than guessed where you cannot. A class walked one way is half walked. Each fix also names, in its \`fix\` sentence, what it DELETED from the sites it touched — a fix over a site this range already rewrote that deletes nothing is the fourth-round shape, and is reported as one.

EARLIER PRE-REVIEWS of this branch are the ${reportDir}/pre-review-*.md files${slice ? ` that do not carry \`${tip}\` in their name: those are sibling slices writing now` : ''} (none on a first read). A paragraph the pair's plan review read at this range's tip — a \`${reportDir}/../plan-review/*/ledger.md\` whose hand-off line names \`${tip}\` — is graded keep without a row: three rounds and a floor already read it. A site one of them SHIPPED — a row graded trim, cut or fix whose shipped text the range now carries — is graded keep and not re-graded: the grader does not re-grade its own dispositions, and a site an earlier pre-review kept — one in its range that its report asks no change of — is re-graded only where the range changed it. The one exception is a shipped text that is WRONG, which is a fix like any other, with the earlier report named. A keep this paragraph grants without a reading is not counted in \`kept\`.

Write a Markdown report to ${reportDir}/pre-review-${tip}${slice ? `-${slice.label}` : ''}.md with \`## Verdict\`, \`## Prose\` (a table of the sites needing a change, under a line saying how many were graded and a line \`kept: <n>\`), \`## Claims\` (a table of the claims that do not reproduce or could not be run, under a line \`reproduced: <n>\`), \`## Probes\`, \`## Class walk\`, then return the structured output; the report and the structure must agree. Write nothing else to the repo.`

phase('Pre-review')
const grade = (slice) => agent(promptFor(slice), { label: slice ? `pre-review:${slice.label}` : 'pre-review', phase: 'Pre-review', agentType: 'general-purpose', effort: 'high', schema: REPORT, model: model || 'opus' })
const parts = FAN ? await parallel(FAN.map((slice) => () => grade(slice))) : [await grade(null)]
if (parts.some((p) => !p)) throw new Error(FAN ? `the pre-reviewers of ${FAN.filter((_, i) => !parts[i]).map((r) => r.label).join(', ')} returned nothing` : 'the pre-reviewer returned nothing')
// A site two slices touched comes back once per slice.
const bySite = new Map()
for (const row of parts.flatMap((p) => p.prose)) bySite.set(row.site, [...(bySite.get(row.site) || []), row])
const asked = (rows) => rows.filter((r, i) => rows.findIndex((o) => o.survives === r.survives && o.ship === r.ship) === i)
const prose = [...bySite.values()].flatMap(asked)
const contested = FAN ? [...bySite.entries()].filter(([, rows]) => asked(rows).length > 1).map(([site]) => site) : []
if (contested.length) log(`CONTESTED: ${contested.length} site(s) carry a different change from more than one slice, all rows returned — ${contested.join(', ')}`)
const report = !FAN
  ? parts[0]
  : {
      ready: parts.every((p) => p.ready),
      verdict: parts.map((p, i) => `[${FAN[i].label}] ${p.verdict}`).join(' '),
      graded: parts.reduce((sum, p) => sum + p.graded, 0),
      kept: parts.reduce((sum, p) => sum + p.kept, 0),
      prose,
      reproduced: parts.reduce((sum, p) => sum + p.reproduced, 0),
      claims: parts.flatMap((p) => p.claims),
      probes: parts.flatMap((p) => p.probes),
      classWalk: parts.flatMap((p) => p.classWalk),
      reportPath: parts.map((p) => p.reportPath).join(', '),
    }
const n = (list, pred) => list.filter(pred).length
log(`prose: ${report.graded} graded${FAN ? ' (summed over slices, so a site two slices graded counts twice)' : ''}, ${n(report.prose, (p) => p.survives === 'cut')} cut, ${n(report.prose, (p) => p.survives === 'trim')} trimmed, ${n(report.prose, (p) => p.survives === 'fix')} corrected; claims: ${n(report.claims, (c) => c.disposition === 'does-not-reproduce')} do not reproduce; probes: ${n(report.probes, (p) => !p.mutationParses || !p.verdictReproduces)} void; class walk: ${n(report.classWalk, (w) => w.siblingsLeft.length)} fixes with siblings left; ready: ${report.ready}`)
log(`kept: ${report.kept} standing paragraph(s), comment(s) and docstring(s), counted and not listed${FAN ? ' (summed over slices, so one two slices kept counts twice)' : ''}`)
log(`reproduced: ${report.reproduced} message claim(s) re-run, counted and not listed${FAN ? ' (summed over slices)' : ''}`)

const append = `uv run python infra/scripts/review-ledger.py append ${reportDir} --kind pre-review --range ${range} --tip ${tip}`
log('ROW: not appended by this read — run the returned `append`')
const own = { append, row: { kind: 'pre-review', range, tip } }
return { ...own, ...report, ...own }  // first for the orchestrator's eye, last so no key of a grader's replaces either
