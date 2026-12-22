# Instrument checks — before a verdict counts
Measurement bugs produce plausible numbers — *artifacts asserting untruths*. So, for every claim a research run produces, unattended or by hand:
- **Prove the treatment engaged** before reading a result; bit-identical arms = a dead knob until proven otherwise.
- **Plausibility-gate every metric before it counts**: NaN/inf/degenerate values, zero trades or zero turnover under a live signal, identical numbers where seeds/windows/arms should differ, a Sharpe far above the family's literature bound — instrument suspects first, findings second.
- **New measurement code proves itself on known answers before its verdicts count**: a planted signal recovered, a null ≈ 0, an injected look-ahead caught, registry invariants intact. TDD applies to the harness *especially*.
- **Measure, never derive**: a count from arithmetic is not a measured count; a grep hit is not a finding until the line is read; "verified" means the command ran and its output is quoted.
- **A measurement bug is a first-class finding — with a retroactive audit** of every verdict that flowed through it. **A correction is itself a verdict** — same bug-hunt before recording it.
- **Never weaken a guardrail** so tonight's run finishes: a failing assert, tolerance, or QA warning is a finding, not an obstacle.
- **Skepticism is symmetric**: surprising wins get the same scrutiny as surprising kills.
