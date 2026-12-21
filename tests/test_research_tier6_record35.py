"""Record 35's Tier 6 subject of `cli/research/subjects_tier6_record35.py`: the second batch's build for record 35 under
its own spec, built on the batch tests' 600-bar daily synthetic set."""

from __future__ import annotations

from pathlib import Path

import pytest

from cli.registry.observed import ObservedReader
from cli.registry.record import validate_metrics
from cli.research import subjects_tier6_batch2
from cli.research.subjects_tier6_record35 import MATCHED, TIER6_RECORD35_SUBJECTS, _subject
from tests.test_research_tier6_batch2 import _TEN, _write

pytestmark = pytest.mark.retired

# Record 35's first two grid combinations: a key set counted from the first alone misses the second's names.
_TWO = ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2))


@pytest.fixture(scope="module")
def sets(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("tier6-record35") / "data"
    _write(root, 1440)
    return root


def _cells(build) -> list:
    return [cell.cell_contents for cell in build.__closure__]


def test_the_subject_is_record_35s_batch_build_under_this_spec():
    subject = _subject(_TWO)

    assert (subject.name, subject.intervals, subject.assets, subject.seeds) == ("tier6-35", (1440,), _TEN, (42,))
    assert subject.spec == "docs/specs/00184-record35-tier6-design.md"
    assert subject.metric_keys == subjects_tier6_batch2.reading_keys(35, _TWO)
    assert subject.build.__code__ is subjects_tier6_batch2._tier6_build(35, _TWO).__code__
    assert _cells(subject.build) == [_TWO, 35]
    assert (subject.verdict, subject.no_verdict, subject.incumbent, subject.family, subject.n_trials) == (None,) * 5
    assert set(TIER6_RECORD35_SUBJECTS) == {f"tier6-{r}" for r in MATCHED}
    assert {name: _cells(s.build) for name, s in TIER6_RECORD35_SUBJECTS.items()} == {
        f"tier6-{r}": [c, r] for r, c in MATCHED.items()
    }


def test_the_subject_evaluates_and_returns_its_declared_keys(sets):
    subject = _subject(_TWO)

    metrics = subject.build(ObservedReader(sets), "ohlc-test", None)

    assert set(metrics) == subject.metric_keys
    validate_metrics(metrics, subject.name)
