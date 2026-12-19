"""`zcrypto research eval` over B2's liquidations de-risk threshold, `b2-liq-z3-derisk` and its preflight, a closed
trial's subjects, retired whole.

Its tests reach `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`,
`cli/portfolio/builder.py`, `cli/portfolio/crossfreq_system.py`, `cli/portfolio/record44_legs.py`,
`cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/__init__.py`, `cli/validation/dsr.py` and
`tests/rolling_fixtures.py` through the research fixtures modules; each is named here so `infra/scripts/consumers.sh
--direct` maps it to this file."""

from __future__ import annotations

import pytest

from cli.__main__ import app
from cli.alpha.b2 import B2Config
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_b2
from tests.research_b2_fixtures import (
    _B2_ASSETS,
    _B2_LIQ_Z3,
    _B2_NEVER_SPIKES,
    _B2_OVERLAY_NO_VERDICT,
    _b2_overlay_dataset,
    _fake_benchmark,
    _fake_kill_bar,
    _overlay_metric_keys,
    _overlay_preflight_keys,
    _patching,
    _recording,
)
from tests.research_fixtures import _anchor, _as_trial, _rolling_set, runner

pytestmark = pytest.mark.retired


_B2_LIQ_Z3_SPEC = "docs/specs/00143-b2-liq-derisk-threshold-design.md"


@pytest.mark.parametrize("name", sorted(_B2_LIQ_Z3))
def test_the_b2_liq_z3_pair_declares_the_4h_grid_the_specs_keys_and_seeds_and_the_trial_alone_a_rule_and_a_count(name):
    signal_key, _, count = _B2_LIQ_Z3[name]
    trial, preflight = subjects.SUBJECTS[name], subjects.SUBJECTS[f"{name}-preflight"]
    builder = f"_build_{name.replace('-', '_')}"
    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        name,
        (240,),
        _B2_ASSETS,
        _B2_LIQ_Z3_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is getattr(subjects_b2, builder) and trial.metric_keys == _overlay_metric_keys(signal_key)
    assert (trial.verdict, trial.no_verdict, trial.incumbent) == (subjects_b2._b2_overlay_verdict, _B2_OVERLAY_NO_VERDICT, None)
    assert (trial.family, trial.n_trials) == ("B2", count)
    assert (preflight.name, preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == (
        f"{name}-preflight",
        (240,),
        _B2_ASSETS,
        _B2_LIQ_Z3_SPEC,
        (42,),
    )
    assert preflight.build is getattr(subjects_b2, f"{builder}_preflight")
    assert preflight.metric_keys == _overlay_preflight_keys(signal_key)
    assert (preflight.verdict, preflight.no_verdict, preflight.incumbent, preflight.family, preflight.n_trials) == (None,) * 5


@pytest.mark.parametrize("name", sorted({*_B2_LIQ_Z3, *(f"{name}-preflight" for name in _B2_LIQ_Z3)}))
def test_each_b2_liq_z3_subject_builds_on_the_specs_signal_threshold_and_count(monkeypatch, name):
    trial = name.removesuffix("-preflight")
    signal_key, threshold, count = _B2_LIQ_Z3[trial]
    compute = subjects_b2._b2_overlay_metrics if name == trial else subjects_b2._b2_overlay_preflight_metrics
    builds = []
    _patching(monkeypatch, "_b2_overlay_build", lambda *arguments, **costs: builds.append(arguments) or {})
    reader, window = object(), ("2024-01-01", "2024-06-30")

    subjects.SUBJECTS[name].build(reader, "ohlc-test", window, as_of="2026-10-03", accept_holes=True)

    instrument = (name, signal_key, subjects_b2._b2_liq_signal, threshold, compute, count)
    assert builds == [(*instrument, reader, "ohlc-test", window, "2026-10-03", True)]
    assert type(builds[0][3]) is float


@pytest.mark.parametrize("name", sorted(_B2_LIQ_Z3))
def test_the_b2_liq_z3_preflight_halves_above_its_threshold_and_never_builds_arm_b(tmp_path, monkeypatch, name):
    signal_key, threshold, count = _B2_LIQ_Z3[name]
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)

    def refused(*args, **kwargs):
        raise AssertionError("the pre-flight built arm B's positions or read the engagement rule")

    _patching(monkeypatch, "scale_positions", refused)
    _patching(monkeypatch, "_b2_engagement_threshold", refused)
    scalings = _recording(monkeypatch, "derisk_scales", lambda arguments, result: result)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)
    # ADA's spikes capped at 2.8, between 2.5 and 3.0: the threshold alone decides whether ADA engages.
    _recording(
        monkeypatch,
        "_b2_liq_signal",
        lambda arguments, result: result | {"ADA": [None if z is None else min(z, 2.8) for z in result["ADA"]]},
    )

    metrics = subjects.SUBJECTS[f"{name}-preflight"].build(ObservedReader(_b2_overlay_dataset(tmp_path)), "ohlc-test", None)

    ((scaled, _),) = scalings
    assert scaled["config"] == B2Config(z_threshold=threshold) and metrics["threshold"] == threshold
    assert [arguments["n_trials"] for arguments, _ in bars] == [count]
    assert set(metrics) == _overlay_preflight_keys(signal_key)
    engaged = metrics["engaged_per_asset"]
    assert engaged["ADA"] == engaged[_B2_NEVER_SPIKES] == 0 < sum(engaged.values())
    assert sum(engaged.values()) == sum(metrics["engaged_per_year"].values())


@pytest.mark.parametrize("name", sorted({*_B2_LIQ_Z3, *(f"{name}-preflight" for name in _B2_LIQ_Z3)}))
def test_a_b2_liq_z3_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the subject read a series before refusing --as-of")

    _patching(monkeypatch, "_capturing_union", read)
    args = ["research", "eval", "--subject", name, "--dataset", "ohlc-rolling", "--as-of", "2026-10-03"]

    result = runner.invoke(app, [*args, *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        f"{name} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a frozen "
        "--dataset"
    ) in result.output


@pytest.mark.parametrize("name", sorted(_B2_LIQ_Z3))
@pytest.mark.parametrize("plain", [True, False], ids=["plain-eval", "another-count"])
def test_the_b2_liq_z3_trial_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, name, plain):
    count = _B2_LIQ_Z3[name][2]
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    reads = _recording(monkeypatch, "_b2_overlay_inputs", lambda arguments, result: result)
    flags = [] if plain else ["--register", "--iteration", "iter-187", "--family", "B2", "--n-trials", str(count + 1)]
    refused = (
        f"{name} declares a verdict rule, so every run of it is a trial: run it with --register"
        if plain
        else f"--n-trials {count + 1} is not {count}, the count {name} declares and deflates at: pass --n-trials {count}"
    )

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output and reads == []
