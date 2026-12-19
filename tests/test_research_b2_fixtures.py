"""`_patching` and `_recording` reach a name on every module of `SUBJECT_MODULES` that binds it, and refuse a name those
modules bind to different objects or that none binds."""

from __future__ import annotations

import pytest

from cli.research import subject_core, subjects, subjects_c3
from tests.research_b2_fixtures import SUBJECT_MODULES, _patching, _recording

NAME = "_fixture_probe"


def _bind(monkeypatch, value, *modules) -> None:
    for module in modules:
        monkeypatch.setattr(module, NAME, value, raising=False)


def test_patching_sets_every_subject_module_that_binds_the_name_and_no_other(monkeypatch):
    real, stub = object(), object()
    _bind(monkeypatch, real, subject_core, subjects_c3)

    _patching(monkeypatch, NAME, stub)

    assert {module.__name__: vars(module).get(NAME) for module in SUBJECT_MODULES} == {
        module.__name__: stub if module in (subject_core, subjects_c3) else None for module in SUBJECT_MODULES
    }


def test_patching_refuses_a_name_two_subject_modules_bind_to_different_objects(monkeypatch):
    _bind(monkeypatch, object(), subject_core)
    _bind(monkeypatch, object(), subjects_c3)

    with pytest.raises(AssertionError) as refused:
        _patching(monkeypatch, NAME, object())

    assert str(refused.value) == (
        f"{NAME} is bound to different objects in cli.research.subject_core, cli.research.subjects_c3: name the module"
    )


def test_patching_refuses_a_name_no_subject_module_binds(monkeypatch):
    with pytest.raises(AssertionError) as refused:
        _patching(monkeypatch, NAME, object())

    assert str(refused.value) == f"no subject module binds {NAME}"


def test_recording_wraps_every_binding_module_in_one_wrapper_keeping_the_calls_in_order(monkeypatch):
    def real(x, y=2):
        return x + y

    _bind(monkeypatch, real, subject_core, subjects_c3)

    calls = _recording(monkeypatch, NAME, lambda arguments, result: result * 10)

    assert subjects_c3._fixture_probe(1) == 30
    assert subject_core._fixture_probe(4, y=1) == 50
    assert calls == [({"x": 1, "y": 2}, 30), ({"x": 4, "y": 1}, 50)]
    assert subject_core._fixture_probe is subjects_c3._fixture_probe and NAME not in vars(subjects)


def test_recording_on_a_named_module_wraps_that_module_alone(monkeypatch):
    def real(x):
        return x

    _bind(monkeypatch, real, subject_core, subjects_c3)

    calls = _recording(monkeypatch, NAME, lambda arguments, result: result, module=subjects_c3)

    assert subjects_c3._fixture_probe(3) == 3 and subject_core._fixture_probe is real
    assert calls == [({"x": 3}, 3)]


def test_recording_refuses_a_name_two_subject_modules_bind_to_different_objects(monkeypatch):
    _bind(monkeypatch, lambda x: x, subject_core)
    _bind(monkeypatch, lambda x: x, subjects_c3)

    with pytest.raises(AssertionError) as refused:
        _recording(monkeypatch, NAME, lambda arguments, result: result)

    assert str(refused.value) == (
        f"{NAME} is bound to different objects in cli.research.subject_core, cli.research.subjects_c3: name the module"
    )
