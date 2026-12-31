"""The research subjects no trial still to run evaluates. `tests/conftest.py` marks their cases `retired`: CI
deselects them (`-m "not retired"`), and the nightly `infra/scripts/data-gated-run.py` runs them with the rest of the
suite."""

from __future__ import annotations

import pytest

RETIRED_SUBJECTS = frozenset(
    {
        # The B1 family, closed.
        "b1-conditioning",
        "b1-window-only",
        "b1-hourly-rv",
        "b1-hourly-rv-preflight",
        "b1-volume-confirmation",
        "b1-volume-confirmation-preflight",
        "b1-hourly-channel-exits",
        "b1-hourly-channel-exits-preflight",
        # B2's finished trials and the readings beside them.
        "b2-funding-derisk",
        "b2-arm-a-bar",
        "b2-funding-derisk-full",
        "b2-funding-derisk-full-preflight",
        "b2-oi-derisk",
        "b2-oi-derisk-preflight",
        "b2-ratio-derisk",
        "b2-ratio-derisk-preflight",
        "b2-liq-derisk",
        "b2-liq-derisk-preflight",
        "b2-liq-tape-reading",
        "b2-liq-reentry",
        "b2-liq-reentry-preflight",
        "b2-funding-reentry",
        "b2-funding-reentry-preflight",
        "b2-signal-reading",
        "b2-second-signal-reading",
        "b2-rerisk-reading",
        "b2-liq-z3-derisk",
        "b2-liq-z3-derisk-preflight",
        # B4's finished trials and the reading beside them.
        "b4-ratio-legs",
        "b4-ratio-legs-preflight",
        "b4-leg-reading",
        "b4-sol-noborrow-rolling",
        "b4-sol-noborrow-rolling-preflight",
        # B3's finished trials.
        "b3-rank-tilt",
        "b3-rank-tilt-preflight",
        "b3-tilt-slow",
        "b3-tilt-slow-preflight",
        "b3-btc-overlay",
        "b3-btc-overlay-preflight",
        # C2's reading.
        "c2-lead-lag-reading",
        # C1's reading.
        "c1-maker-fill-reading",
        # C3's reading.
        "c3-onchain-reading",
        # The engine's execution-cost reading.
        "engine-cost-reading",
        # The deployable's re-pricing.
        "p1-reprice",
        # The Tier 6 readings, landed.
        "tier6-33",
        "tier6-34",
        "tier6-43",
        "tier6-44",
        "tier6-45",
        "tier6-46",
        "tier6-47",
        "tier6-48",
        "tier6-49",
        "tier6-50",
        "tier6-51",
        "tier6-52",
        "tier6-53",
        "tier6-54",
        "tier6-55",
        "tier6-56",
        "tier6-57",
        "tier6-58",
        "tier6-60",
        "tier6-61",
        "tier6-62",
        "tier6-64",
        "tier6-65",
        "tier6-67",
        "tier6-68",
        "tier6-69",
        # The second batch's Tier 6 readings, landed.
        "tier6-17",
        "tier6-18",
        "tier6-19",
        "tier6-20",
        "tier6-21",
        "tier6-22",
        "tier6-23",
        "tier6-24",
        "tier6-25",
        "tier6-26",
        "tier6-27",
        "tier6-28",
        "tier6-29",
        "tier6-30",
        "tier6-31",
        "tier6-32",
        "tier6-36",
        "tier6-37",
        "tier6-38",
        "tier6-39",
        "tier6-40",
        "tier6-41",
        "tier6-42",
        # Record 35's Tier 6 reading, landed.
        "tier6-35",
        # The funding read of family M1, landed.
        "m1-funding-read",
        # The first try of family M2, landed.
        "m2-sign-60d",
        # The second try of family M2, landed.
        "m2-hedge-30d",
        # The third try of family M2, landed.
        "m2-band-56d",
    }
)
# The file whose cases evaluate a subject named in a parameter; a subject's own test file outside the data-gated family
# is marked `retired` whole once its subject retires, tests/test_research_cost_keywords.py marks each entry by the subject
# it builds, and elsewhere a subject's name is a checker's data, as in the registry provenance cases, which CI keeps.
SUBJECT_TESTS = "test_research_subjects_contract.py"


def names_a_retired_subject(item: pytest.Item) -> bool:
    """A function specific to one retired subject that no parameter names carries `@pytest.mark.retired` itself."""
    callspec = getattr(item, "callspec", None)
    if callspec is None or item.path.name != SUBJECT_TESTS:
        return False
    return any(isinstance(value, str) and value in RETIRED_SUBJECTS for value in callspec.params.values())
