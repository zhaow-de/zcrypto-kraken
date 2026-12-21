"""Record 35's Tier 6 reading beside the frozen `cli/research/subjects.py`, which merges `TIER6_RECORD35_SUBJECTS` into its
registry (docs/specs/00184-record35-tier6-design.md): the second batch's build and keys for record 35 under this module's
spec, so its reading's `spec_hash` is that spec's. Its columns are the batch module's, which the shared build reads; this
module has none.

The module's import and `_subject` read no file and import no test module, since each container's start-up imports this
module through the subjects registry in an image with neither `docs/` nor `tests/`. They leave out the record's control
too, a controller's tool that the start-up case of `tests/test_research_subjects_contract.py` keeps out of that closure.
"""

from __future__ import annotations

from cli.research import subjects_tier6_batch2
from cli.research.subject_core import _ASSETS, Subject

_SPEC = "docs/specs/00184-record35-tier6-design.md"

# The record's control's literal, pasted whole from its `literal` mode's output: record 35's matching combinations in grid
# order, more than one where a tie agreed at both columns. With no entry there is no subject.
MATCHED: dict[int, tuple[tuple[int, ...], ...]] = {}


def _subject(combinations: tuple[tuple[int, ...], ...]) -> Subject:
    return Subject(
        "tier6-35",
        (1440,),
        _ASSETS,
        subjects_tier6_batch2._tier6_build(35, combinations),
        spec=_SPEC,
        metric_keys=subjects_tier6_batch2.reading_keys(35, combinations),
        seeds=(42,),
    )


TIER6_RECORD35_SUBJECTS: dict[str, Subject] = {f"tier6-{r}": _subject(c) for r, c in MATCHED.items()}
