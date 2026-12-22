export const meta = {
  name: 'review',
  description: 'The wide review of a whole branch',
  whenToUse: 'Once a branch is complete; again only when a fix adds a door, a guard or files outside the first read’s range. args: what `infra/scripts/launch-read.py args review` prints',
  phases: [
    { title: 'Read', detail: 'one read-only reader per lens, in parallel' },
    { title: 'Refute', detail: 'one skeptic per Critical and Important' },
  ],
}

// --- inputs ------------------------------------------------------------------------------------
const { repo, range, tip, reportDir, ledger, drive, model, standing: lines } = args || {}
const badModel = model != null && model !== 'opus' && model !== 'fable' // the gate's own floor for a whole-branch read; a grader's cap is the pre-review's
// A script reads no file: `launch-read.py args` hands the lines' text and `units`, its length, so a text cut on the way is refused.
const LINES = lines && typeof lines.text === 'string' && lines.text.startsWith('## Standing lines\n') && lines.text.length === lines.units ? lines.text : null
const NO_LINES = 'refused before any agent: `standing` is not the standing lines whole — pass the {text, units} object `uv run python infra/scripts/launch-read.py args` prints from .claude/skills/zcrypto-plan-review/references/standing-lines.md as printed, never a path and never a text retyped or cut'
if (!repo || !range || !tip || !reportDir || badModel || !LINES) throw new Error(!LINES ? NO_LINES : 'args: {repo, range, tip, reportDir, ledger, standing, lenses?, drive?, model?: opus or fable, the read floor merge-gate.py holds}')
if (drive && drive.length > 400) throw new Error(`drive is ${drive.length} characters, at most 400: one sentence naming what the standing brief does not cover — cut every clause that names a figure, a path or a command, the brief re-measures those itself`)
const DEFAULT_LENSES = [
  { name: 'behaviour', brief: 'What the range changes, driven: each door, refusal, count or guard the messages claim, exercised with the input it names on every grid or path it applies to; anything legitimate now refused; any live-path behaviour changed where no test drives it; every citation of a spec, rule or topic read as written.' },
  { name: 'guards', brief: `Every test and assertion the range adds or changes: does it refuse what its door refuses, can it pass vacuously (an absence, a substring, a double that never runs), does each probe verdict a message or ${reportDir}/probes.md records reproduce through the case it names with a mutation that parses, and is every test double the engine suite must classify classified.` },
]
const lenses = Array.isArray(args.lenses) && args.lenses.length ? args.lenses : DEFAULT_LENSES
for (const l of lenses) {
  if (!l.name || !l.brief || !/^[a-z0-9-]+$/.test(l.name)) throw new Error(`lens needs a slug name and a brief: ${JSON.stringify(l)}`)
}
if (new Set(lenses.map((l) => l.name)).size !== lenses.length) throw new Error(`lens names must be distinct: ${lenses.map((l) => l.name).join(', ')}`)

// --- shared with pre-review.js and re-review.js; tests/test_review_workflows.py holds GRADING and RULES equal across the three ---
const GRADING = `Critical = a defect that reaches the operator as a traceback, silently degrades a report, refuses something legitimate, instructs the operator to destroy or invalidate data, or changes live-trade-path behaviour no test drives; a count that reads 0 over a set that misses the violation's usual shape; a guard that passes when it should refuse. Important = a claim a commit message makes that does not reproduce with the command it quotes, a probe verdict earned by something other than the guard it names, a number typed rather than pasted from the run it describes, a test that can pass vacuously, prose that, acted on as written, breaks something no test stops, or a change that alters behaviour or a guard's reach whatever its size. Minor = everything else in prose: wrong, dead, self-contradictory, naming a site a reader cannot find, or a comment or docstring a reader would not act on. One exception to the two grades above: a shape a guard misses that no tracked file, script or operator's ordinary typing produces is Minor, reported with the search that found none.`
const SCOPE = `Re-run a probe only through the case its message records (a \`-k\` case), never a whole test file; re-derive a number only where the range's correctness rests on it; never run the full suite, prose-chars or the whole count list — they are CI's and the author's. About 40 tool calls: when the range is graded, stop and write.`
const RULES = `The standing lines below this paragraph bind you, "the brief" in them being this prompt; what a reader adds to them: READ-ONLY in the repo checkout, \`.local/\` included — gitignored is not outside it: no edits, no commits, no checkout, no stash; the data root under data/ is unversioned and read-only for you. You read a range, you do not coordinate. Never run \`ansible-playbook\` in any form, against localhost or any inventory, the commit gate's syntax check the lines allow included: a play rendered against this workstation is a play run on it.`
const CHECKOUT = (label) => `Run every git command with \`-C ${repo}\`. Probes and drives run in a detached worktree of your own at the tip — \`git -C ${repo} worktree add --detach ${reportDir}/wt-${label} ${tip}\`, whose first \`uv run\` syncs it (about two minutes) — never in the checkout and never in another agent's worktree: a sibling's mutation probe rewrites its tree while it runs. Remove yours with \`git worktree remove --force\` before you finish.`

// --- schemas -----------------------------------------------------------------------------------
const FINDING = {
  type: 'object',
  properties: {
    severity: { type: 'string', enum: ['Critical', 'Important', 'Minor'] },
    path: { type: 'string', description: 'repo-relative path, or a commit sha for a message finding' },
    line: { type: 'integer', description: '1-based line, read off a numbering command over the file at the tip (for example `git -C <repo> show <tip>:<path> | grep -n \'<words>\'`), never counted from a diff hunk\'s header; 0 when the finding has no line' },
    claim: { type: 'string', description: 'one sentence, the defect as a claim' },
    evidence: { type: 'string', description: 'what was run or read, and what it showed' },
    consequence: { type: 'string', description: 'what goes wrong if the claim stands' },
  },
  required: ['severity', 'path', 'line', 'claim', 'evidence', 'consequence'],
}
const REPORT = {
  type: 'object',
  properties: {
    verdict: { type: 'string', description: 'three sentences at most, including whether the range is pushable' },
    findings: { type: 'array', items: FINDING },
    executed: { type: 'array', items: { type: 'string' }, description: 'every command relied on, with its summary line' },
    reportPath: { type: 'string' },
  },
  required: ['verdict', 'findings', 'executed', 'reportPath'],
}
const VERDICT = {
  type: 'object',
  properties: {
    refuted: { type: 'boolean', description: 'true when the finding does not hold as claimed; default to true when uncertain' },
    reason: { type: 'string', description: 'the command or reading that decides it' },
  },
  required: ['refuted', 'reason'],
}

// --- prompts -----------------------------------------------------------------------------------
// One report per lens per read, as pre-review's and re-review's: a fixed path lets a branch's second review overwrite its first.
const lensPath = (name) => `${reportDir}/${name}-${tip}.md`

const readerPrompt = (lens) => `You are one of ${lenses.length} independent readers, a different agent from the author, of \`git log ${range}\` at tip \`${tip}\` in ${repo}. ${RULES} ${CHECKOUT(`read-${lens.name}`)} ${SCOPE} Grading: ${GRADING}

${LINES}

YOUR LENS — ${lens.name}: ${lens.brief} The other lenses are ${lenses.filter((o) => o.name !== lens.name).map((o) => o.name).join(', ') || 'none'}; leave their ground to them. The pre-review has graded the range's prose, read its message claims and run nothing: every mutate-probe verdict a message in the range records, and every one ${reportDir}/probes.md records for a commit of the range (an absent file is no verdict, and no finding), is yours to re-run through its case (the guards lens), grade prose only where acting on it as written breaks something, and re-measure a claim only where the range's correctness rests on it.${drive ? ` Beyond the standing brief, drive this: ${drive}` : ''}

Ask of every surface the range adds or keeps whether it should exist at all, before asking whether it is true: a surface that should not exist outranks every truth finding about it. Read \`git diff ${range}\` first, then each commit message. Write a Markdown report to ${lensPath(lens.name)} with \`## Verdict\`, \`## Findings\` (one \`### [Severity] path:line — claim\` heading per finding with evidence and a \`Consequence:\` line) and \`## Executed\`, then return the structured output with the same findings; the report and the structure must agree.`

const refutePrompt = (f) => `You are the skeptic. ${RULES} ${CHECKOUT(`refute-${f.id}`)} ${SCOPE}

${LINES}

A reader graded this ${f.severity}: at \`${f.path}:${f.line}\` — ${f.claim}
Its evidence: ${f.evidence}
Its consequence: ${f.consequence}

Try to REFUTE it: reproduce what the evidence claims, and decide whether the claim holds as stated at this tip — including whether its consequence follows (a test that stops it, a pre-branch behaviour that was no better). Default to refuted=true when you cannot make it hold. Return the structured output; write nothing to the repo.`

// --- Ledger: the order of reviews, refused rather than remembered --------------------------------------
const ledgerPath = `${reportDir}/ledger.jsonl`
if (!Array.isArray(ledger) || ledger.some((e) => !e || typeof e !== 'object')) throw new Error(`review refuses ${tip}: \`ledger\` is not the array \`uv run python infra/scripts/review-ledger.py read ${reportDir} --tip ${tip}\` prints — pass it`)
// A pre-review covers one tip: the one it read, compared as written, short or long — never an ancestor of it — or a later tip whose tree and commit messages are that tip's, a re-dated or re-signed commit having moved the name and nothing the pre-review grades. A fold-check covers the tip it checked and no other: a moved tip re-runs the script.
const sameSha = (a, b) => typeof a === 'string' && typeof b === 'string' && (a === b || (a.length >= 7 && b.length >= 7 && (a.startsWith(b) || b.startsWith(a))))
const sameTip = (e) => sameSha(e.tip, tip)
const readAtBase = (e) => typeof e.range === 'string' && /^[0-9a-f]{7,64}\.\.[0-9a-f]{7,64}$/.test(e.range) && ledger.some((p) => p.kind === 'pre-review' && sameSha(p.tip, e.range.split('..')[0]))
if (ledger.some((e) => e.against !== undefined && !sameTip({ tip: e.against }))) throw new Error(`review refuses ${tip}: ${ledgerPath} was read against another tip — read it again with --tip ${tip}`)
if (!ledger.some((e) => (e.kind === 'pre-review' && (sameTip(e) || e.sameTreeAndMessages === true)) || (e.kind === 'fold-check' && sameTip(e) && readAtBase(e)))) throw new Error(`review refuses ${tip}: ${ledgerPath} records no pre-review of this tip, nor a fold-check of it beside a pre-review of its base — run pre-review on it first, over the amended commit alone after a message-only amend, and run the \`append\` command it returns; a fold of a pre-review's ship texts alone is checked by infra/scripts/fold-check.py instead`)

// --- Read: one reader per lens; the union needs all of them, so the barrier is right ------------
phase('Read')
const opts = (label, phaseName, effort) => ({ label, phase: phaseName, agentType: 'general-purpose', effort, model: model || 'opus' })
const reports = (await parallel(lenses.map((l) => () => agent(readerPrompt(l), { ...opts(`read:${l.name}`, 'Read', 'high'), schema: REPORT })))).map((r, i) => (r ? { ...r, lens: lenses[i].name } : null))
const dropped = lenses.filter((_, i) => !reports[i]).map((l) => l.name)
if (dropped.length) log(`readers that returned nothing: ${dropped.join(', ')}`)
const live = reports.filter(Boolean)
if (!live.length) throw new Error('no reader returned a report')

// --- the union: cluster on path:line, keep the maximum severity, never re-grade downward; every lens's wording is kept
const RANK = { Critical: 3, Important: 2, Minor: 1 }
const key = (f) => `${f.path}:${f.line}`
const union = new Map()
for (const r of live) {
  for (const f of r.findings) {
    const k = key(f)
    const prev = union.get(k)
    if (!prev) union.set(k, { ...f, lenses: [r.lens], claims: [{ lens: r.lens, severity: f.severity, claim: f.claim }] })
    else {
      prev.lenses.push(r.lens)
      prev.claims.push({ lens: r.lens, severity: f.severity, claim: f.claim })
      if (RANK[f.severity] > RANK[prev.severity]) Object.assign(prev, { severity: f.severity, claim: f.claim, evidence: f.evidence, consequence: f.consequence })
    }
  }
}
const findings = [...union.values()].sort((a, b) => RANK[b.severity] - RANK[a.severity]).map((f, i) => ({ ...f, id: i + 1 }))
const count = (sev, list) => list.filter((f) => f.severity === sev).length
log(`union over ${live.length} lenses: ${count('Critical', findings)} Critical / ${count('Important', findings)} Important / ${count('Minor', findings)} Minor`)

// --- Refute: one skeptic per Critical and Important; a finding dies when the skeptic refutes it ------
phase('Refute')
const graded = (
  await parallel(
    findings.map((f) => () =>
      f.severity === 'Minor'
        ? Promise.resolve({ ...f, refuted: false, skeptic: null })
        : agent(refutePrompt(f), { ...opts(`refute:${f.id}`, 'Refute', 'medium'), schema: VERDICT }).then((v) => {
            if (!v) log(`finding ${f.id}: the skeptic returned nothing; it stands unrefuted`)
            return { ...f, refuted: Boolean(v && v.refuted), skeptic: v }
          }),
    ),
  )
).filter(Boolean)
const standing = graded.filter((f) => !f.refuted)
log(`after refutation: ${count('Critical', standing)} Critical / ${count('Important', standing)} Important / ${count('Minor', standing)} Minor standing, ${graded.length - standing.length} refuted`)

// --- Refutation: the `append` command below appends it to each report ----------------------------
// The lenses write their reports before any skeptic runs, and a skeptic writes nothing to the repo, so without this block
// each lens report heads every refuted finding by its first severity, and its next reader reports one this read answered.
const oneLine = (t) => String(t == null ? '' : t).replace(/\s+/g, ' ').replace(/\|/g, '\\|').slice(0, 300)
const refutation = graded.length
  ? `## Refutation\n\nWritten after the skeptics ran, over the union of every lens; a row here outranks the severity in a heading above.\n\n| # | severity | site | lenses | verdict |\n| --- | --- | --- | --- | --- |\n${graded
      .map((f) => `| ${f.id} | ${f.severity} | \`${f.path}:${f.line}\` | ${f.lenses.join(', ')} | ${f.severity === 'Minor' ? 'no skeptic: a Minor is reported, never refuted' : f.refuted ? `REFUTED — ${oneLine(f.skeptic && f.skeptic.reason)}` : `stands — ${oneLine(f.skeptic && f.skeptic.reason) || 'the skeptic could not refute it'}`} |`)
      .join('\n')}`
  : '## Refutation\n\nNo finding was graded, so no skeptic ran.'
for (const r of live) if (r.reportPath && r.reportPath !== lensPath(r.lens)) log(`lens ${r.lens} says it wrote ${r.reportPath}, not ${lensPath(r.lens)}: the refutation block goes to the path this workflow names`)

const refutationPath = `${reportDir}/refutation-${tip}.md`
const append = `uv run python infra/scripts/review-ledger.py append ${reportDir} --kind review --range ${range} --tip ${tip} --refutation ${refutationPath} ${live.map((r) => `--report ${lensPath(r.lens)}`).join(' ')}`
log('ROW: not appended by this read — write the returned `refutation` to `refutationPath`, then run the returned `append`')

return {
  range,
  tip,
  row: { kind: 'review', range, tip },
  refutation,
  refutationPath,
  append,
  lenses: live.map((r) => ({ name: r.lens, verdict: r.verdict, reportPath: lensPath(r.lens), executed: r.executed })),
  droppedLenses: dropped,
  counts: { Critical: count('Critical', standing), Important: count('Important', standing), Minor: count('Minor', standing), refuted: graded.length - standing.length },
  findings: graded,
}
