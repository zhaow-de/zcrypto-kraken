export const meta = {
  name: 're-review',
  description: 'The single-lens review of a fix range',
  whenToUse: 'After the fixes of a review that left a Critical or Important standing, each its own commit, never an amend; at most two per branch — one still open after the second goes to the owner. args: what `infra/scripts/launch-read.py args re-review` prints',
  phases: [
    { title: 'Re-read', detail: 'one reader over the fix range with the open priors' },
    { title: 'Refute', detail: 'one skeptic per Critical and Important, new or reopened' },
  ],
}

// --- inputs ------------------------------------------------------------------------------------
const { repo, range, tip, prior, reportDir, ledger, left, reported, drive, model, standing: lines } = args || {}
const badModel = model != null && model !== 'opus' && model !== 'fable' // the gate's own floor for a whole-branch read; a grader's cap is the pre-review's
// A script reads no file: `launch-read.py args` hands the lines' text and `units`, its length, so a text cut on the way is refused.
const LINES = lines && typeof lines.text === 'string' && lines.text.startsWith('## Standing lines\n') && lines.text.length === lines.units ? lines.text : null
const NO_LINES = 'refused before any agent: `standing` is not the standing lines whole — pass the {text, units} object `uv run python infra/scripts/launch-read.py args` prints from .claude/skills/zcrypto-plan-review/references/standing-lines.md as printed, never a path and never a text retyped or cut'
if (!repo || !range || !tip || !Array.isArray(prior) || !reportDir || badModel || !LINES) {
  throw new Error(!LINES ? NO_LINES : 'args: {repo, range, tip, prior: [{id, severity, path, line, claim}], reportDir, ledger, standing, left?, reported?, drive?, model?: opus or fable, the read floor merge-gate.py holds}')
}
for (const p of prior) {
  if (!Number.isInteger(p.id) || !p.severity || !p.path || !Number.isInteger(p.line) || !p.claim) throw new Error(`prior finding needs integer id, severity, path, integer line, claim: ${JSON.stringify(p)}`)
  if (!['Critical', 'Important'].includes(p.severity)) throw new Error(`prior #${p.id} is ${p.severity}: a Minor is never a prior -- pass it in \`reported\` as context, fixed or left with its reason`)
  if (/\n/.test(p.claim)) throw new Error(`prior finding ${p.id}: claim is one line -- the full text stays in the prior review's report, which the reader can open`)
}
if (left && !/#\d+/.test(left)) throw new Error('left names each consciously-left prior by id (#<id>) with its reason')
if (drive && drive.length > 400) throw new Error(`drive is ${drive.length} characters, at most 400: one sentence naming what the standing brief does not cover — cut every clause that names a figure, a path or a command, the brief re-measures those itself`)

// One report per read, as pre-review's: a fixed path lets a branch's second re-review overwrite its first.
const reportPath = `${reportDir}/re-review-${tip}.md`

// --- shared with pre-review.js and review.js; tests/test_review_workflows.py holds GRADING and RULES equal across the three ---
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
const PRIOR = {
  type: 'object',
  properties: {
    id: { type: 'integer' },
    status: { type: 'string', enum: ['closed', 'left', 'open'] },
    by: { type: 'string', description: 'closed: the hunk or commit, the class the finding is an instance of — its text carriers AND the categories its input or state ranges over — and what was checked beyond the instance, or why it has no class beyond itself; left: the words of the author that leave it, with the reason shown to hold; open: why, a standing sibling or a reason that does not hold included' },
  },
  required: ['id', 'status', 'by'],
}
const REPORT = {
  type: 'object',
  properties: {
    verdict: { type: 'string', description: 'three sentences at most' },
    prior: { type: 'array', items: PRIOR, description: 'one entry per prior finding, every id accounted for' },
    findings: { type: 'array', items: FINDING, description: 'new findings in the range; a Minor is listed, never carried forward' },
    executed: { type: 'array', items: { type: 'string' }, description: 'every command relied on, with its summary line' },
    reportPath: { type: 'string' },
  },
  required: ['verdict', 'prior', 'findings', 'executed', 'reportPath'],
}
const VERDICT = {
  type: 'object',
  properties: { refuted: { type: 'boolean' }, reason: { type: 'string' } },
  required: ['refuted', 'reason'],
}

// --- prompts -----------------------------------------------------------------------------------
const priorList = prior.map((p) => `- #${p.id} [${p.severity}] ${p.path}:${p.line} — ${p.claim}`).join('\n')
const readerPrompt = `You are the scoped second reader, a different agent from the author, of the fix commits \`git log ${range}\` at tip \`${tip}\` in ${repo}. ${RULES} ${CHECKOUT('re-read')} ${SCOPE} Grading: ${GRADING}

${LINES}

The prior read's open findings, which these commits answer:
${priorList}

What the author names as consciously left, each by prior id with its reason (the reason is a claim this read rests on: check it against the tree): ${left || 'nothing'}
Minors the prior read reported, fixed or left with their reasons — context, not priors: ${reported || 'none'}

The pre-review has graded the range's prose, read its message claims and run nothing: every mutate-probe verdict a message in the fix range records, and every one ${reportDir}/probes.md records for a commit of the fix range (an absent file is no verdict, and no finding), is yours to re-run through its case, grade prose only where acting on it as written breaks something, and re-measure a claim only where the range's correctness rests on it.${drive ? ` Beyond the standing brief, drive this: ${drive}` : ''}

Read \`git diff ${range}\` first, then each commit message. Then walk every prior finding by id: closed (name the hunk or commit, AND name the class the finding is an instance of, both ways — the text (sibling spellings, other carriers of the same claim, other branches of the same condition) and the space (the categories the fixed code's input or state ranges over, judged against the invariant the fix restores) — and say what you checked beyond the instance the finding named; where the finding has no class beyond itself say that instead; a hunk that answers the finding as written and leaves a sibling standing has not closed it), left (only when the author's words above name it by id AND the reason holds against the tree), or open — a prior finding neither closed nor named as left is open; report it in the prior table only, since the workflow carries an open one forward itself. Grade anything else in the diff you would grade as a new finding; a Minor you list is context for the author's next pre-review, not a row for the next read. Write a Markdown report to ${reportPath} with \`## Verdict\`, \`## Prior findings\` (a table), \`## Findings\` and \`## Executed\`, then return the structured output; the report and the structure must agree.`

const refutePrompt = (f) => `You are the skeptic. ${RULES} ${CHECKOUT(`refute-${f.id}`)} ${SCOPE}

${LINES}

A reader graded this ${f.severity}: at \`${f.path}:${f.line}\` — ${f.claim}
Its evidence: ${f.evidence}
Its consequence: ${f.consequence}

${f.priorId === undefined ? '' : `This row reopens prior #${f.priorId}. Its first grading — ${f.firstGrading} — may well have been answered by the fix and is NOT the claim; what stands is why the reader left it open, the evidence above.\n\n`}Try to REFUTE it: reproduce what the evidence claims, and decide whether the claim holds as stated at this tip — including whether its consequence follows (a test that stops it, a pre-branch behaviour that was no better). Default to refuted=true when you cannot make it hold. Return the structured output; write nothing to the repo.`

// --- Ledger: the order of reviews, refused rather than remembered --------------------------------------
const ledgerPath = `${reportDir}/ledger.jsonl`
if (!Array.isArray(ledger) || ledger.some((e) => !e || typeof e !== 'object')) throw new Error(`re-review refuses ${tip}: \`ledger\` is not the array \`uv run python infra/scripts/review-ledger.py read ${reportDir} --tip ${tip}\` prints — pass it`)
// A pre-review covers one tip: the one it read, compared as written, short or long — never an ancestor of it — or a later tip whose tree and commit messages are that tip's, a re-dated or re-signed commit having moved the name and nothing the pre-review grades. A fold-check covers the tip it checked and no other: a moved tip re-runs the script.
const sameSha = (a, b) => typeof a === 'string' && typeof b === 'string' && (a === b || (a.length >= 7 && b.length >= 7 && (a.startsWith(b) || b.startsWith(a))))
const sameTip = (e) => sameSha(e.tip, tip)
const readAtBase = (e) => typeof e.range === 'string' && /^[0-9a-f]{7,64}\.\.[0-9a-f]{7,64}$/.test(e.range) && ledger.some((p) => p.kind === 'pre-review' && sameSha(p.tip, e.range.split('..')[0]))
if (ledger.some((e) => e.against !== undefined && !sameTip({ tip: e.against }))) throw new Error(`re-review refuses ${tip}: ${ledgerPath} was read against another tip — read it again with --tip ${tip}`)
if (!ledger.some((e) => e.kind === 'review')) throw new Error(`re-review refuses ${tip}: ${ledgerPath} records no review of this branch — a fix range follows a whole-branch review, never replaces it; a review that ran is recorded by the \`append\` command it returned`)
if (!ledger.some((e) => (e.kind === 'pre-review' && (sameTip(e) || e.sameTreeAndMessages === true)) || (e.kind === 'fold-check' && sameTip(e) && readAtBase(e)))) throw new Error(`re-review refuses ${tip}: ${ledgerPath} records no pre-review of this tip, nor a fold-check of it beside a pre-review of its base — run pre-review on the fix range first, over the amended commit alone after a message-only amend, and run the \`append\` command it returns; a fold of a pre-review's ship texts alone is checked by infra/scripts/fold-check.py instead`)

// --- Re-read -----------------------------------------------------------------------------------
phase('Re-read')
const opts = (label, phaseName, effort) => ({ label, phase: phaseName, agentType: 'general-purpose', effort, model: model || 'opus' })
const report = await agent(readerPrompt, { ...opts('re-read', 'Re-read', 'high'), schema: REPORT })
if (!report) throw new Error('the reader returned nothing')
const known = new Set(prior.map((p) => p.id))
const unknown = report.prior.filter((p) => !known.has(p.id)).map((p) => p.id)
if (unknown.length) log(`the reader's table names ids the caller never passed, ignored: ${unknown.join(', ')}`)
const seen = new Set()
report.prior = report.prior.filter((p) => known.has(p.id) && !seen.has(p.id) && seen.add(p.id))  // one row per prior id, the first wins
const accounted = new Set(report.prior.map((p) => p.id))
const unaccounted = prior.map((p) => p.id).filter((id) => !accounted.has(id))
if (unaccounted.length) log(`prior findings the reader did not account for: ${unaccounted.join(', ')} -- carried forward as open`)
const open = [...report.prior.filter((p) => p.status === 'open').map((p) => p.id), ...unaccounted]
const RANK = { Critical: 3, Important: 2, Minor: 1 }
const byId = new Map(prior.map((p) => [p.id, p]))
// A reopened prior goes to the skeptic as the reader's reason it is open -- a standing sibling, a left reason that fails -- not as the instance first graded, which the fix may well have answered.
const reopened = open.filter((id) => byId.has(id)).map((id) => { const why = (report.prior.find((p) => p.id === id) || { by: 'no reason given: the reader\'s table did not account for this prior, so nothing here says why it stands' }).by; return { ...byId.get(id), claim: `prior #${id} stands open`, evidence: why, consequence: 'the prior finding stands', priorId: id, firstGrading: byId.get(id).claim } })
const findings = [...report.findings, ...reopened].sort((a, b) => RANK[b.severity] - RANK[a.severity]).map((f, i) => ({ ...f, id: i + 1 }))
const count = (sev, list) => list.filter((f) => f.severity === sev).length
log(`prior: ${report.prior.filter((p) => p.status === 'closed').length} closed, ${report.prior.filter((p) => p.status === 'left').length} left, ${open.length} open; new: ${count('Critical', report.findings)} Critical / ${count('Important', report.findings)} Important / ${count('Minor', report.findings)} Minor, plus ${reopened.length} reopened`)

// --- Refute the Criticals and Importants, new or reopened: one skeptic each ---------------------------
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
log(`after refutation: ${count('Critical', standing)} Critical / ${count('Important', standing)} Important standing, ${count('Minor', standing)} Minor reported, ${graded.length - standing.length} refuted`)

// --- Refutation: the `append` command below appends it to each report ----------------------------
// The reader writes its report before any skeptic runs, and a skeptic writes nothing to the repo, so without this block
// the report at reportPath heads every refuted finding by its first severity, and its next reader reports one this read answered.
const oneLine = (t) => String(t == null ? '' : t).replace(/\s+/g, ' ').replace(/\|/g, '\\|').slice(0, 300)
const refutation = graded.length
  ? `## Refutation\n\nWritten after the skeptics ran; a row here outranks the severity in the heading above.\n\n| # | severity | site | verdict |\n| --- | --- | --- | --- |\n${graded
      .map((f) => `| ${f.id} | ${f.severity} | \`${f.path}:${f.line}\` | ${f.severity === 'Minor' ? 'no skeptic: a Minor is reported, never refuted' : f.refuted ? `REFUTED — ${oneLine(f.skeptic && f.skeptic.reason)}` : `stands — ${oneLine(f.skeptic && f.skeptic.reason) || 'the skeptic could not refute it'}`} |`)
      .join('\n')}`
  : '## Refutation\n\nNo finding was graded, so no skeptic ran.'
if (report.reportPath && report.reportPath !== reportPath) log(`the reader says it wrote ${report.reportPath}, not ${reportPath}: the refutation block goes to the path this workflow names`)

const refutationPath = `${reportDir}/refutation-${tip}.md`
const append = `uv run python infra/scripts/review-ledger.py append ${reportDir} --kind re-review --range ${range} --tip ${tip} --refutation ${refutationPath} --report ${reportPath}`
log('ROW: not appended by this read — write the returned `refutation` to `refutationPath`, then run the returned `append`')

return {
  range,
  tip,
  row: { kind: 're-review', range, tip },
  refutation,
  refutationPath,
  append,
  verdict: report.verdict,
  reportPath,
  executed: report.executed,
  prior: report.prior,
  unaccounted,
  open,
  counts: { Critical: count('Critical', standing), Important: count('Important', standing), Minor: count('Minor', standing), refuted: graded.length - standing.length },
  findings: graded,
}
