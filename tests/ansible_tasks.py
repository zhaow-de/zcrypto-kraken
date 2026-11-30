"""What the converge-guard tests and the role tests beside them share: the task-file readers, Ansible's own templar
over a task's conditions, and the role paths more than one of their files reads.

A path named only here maps to no test under `infra/scripts/consumers.sh --direct`, so each test file that reaches
one through this module names it in its own docstring."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

REPO = Path(__file__).resolve().parents[1]
ANSIBLE = REPO / "infra" / "ansible"


def load_tasks(path: Path) -> list[dict]:
    # play lists (site.yml/bootstrap.yml) and role task lists parse identically; find_task recurses
    # into block/pre_tasks/tasks either way.
    return yaml.safe_load(path.read_text())


def find_task(tasks: list[dict], name: str) -> dict:
    for t in tasks:
        if t.get("name") == name:
            return t
        for key in ("block", "pre_tasks", "tasks"):
            if key in t:
                try:
                    return find_task(t[key], name)
                except KeyError:
                    continue
    raise KeyError(name)


def truthy(expr, variables: dict) -> bool:
    from ansible.template import trust_as_template

    t = Templar(loader=DataLoader(), variables=variables)
    if isinstance(expr, list):
        return all(truthy(e, variables) for e in expr)
    # `that:` and `when:` are conditionals: ansible evaluates them as expressions, not as `{{ }}`
    # templates, and the two paths read a string literal's escapes differently.
    return bool(t.evaluate_conditional(trust_as_template(expr)))


def assert_that(task: dict) -> list[str]:
    that = task["ansible.builtin.assert"]["that"]
    return that if isinstance(that, list) else [that]


def when_conditions(task: dict) -> list[str]:
    # a `when:` list is ANDed by Ansible, which is exactly what truthy() does with a list.
    when = task.get("when", [])
    return when if isinstance(when, list) else [when]


def set_facts(task: dict, variables: dict) -> dict:
    # set_fact renders on the template path, where a bare `{{ }}` keeps its native type.
    from ansible.template import trust_as_template

    t = Templar(loader=DataLoader(), variables=variables)
    return {k: t.template(trust_as_template(v)) for k, v in task["ansible.builtin.set_fact"].items()}


def refreshes_the_apt_cache(task: dict) -> bool:
    for key, args in task.items():
        module = key.rsplit(".", 1)[-1]
        if not isinstance(args, dict):
            continue
        if module in ("apt", "package") and (args.get("update_cache") or args.get("cache_valid_time")):
            return True
        if module == "apt_repository" and args.get("update_cache", True):
            return True
    shell = " ".join(str(task.get(key, "")) for key in ("ansible.builtin.command", "ansible.builtin.shell"))
    return bool(re.search(r"\bapt(-get)?\s+update\b", shell))


def task_index(tasks: list[dict], name: str) -> int:
    # Positional, top-level only -- ORDER is the property under test, and find_task's recursion into
    # block/pre_tasks would return a task whose index says nothing about the role's own sequence.
    for i, t in enumerate(tasks):
        if t.get("name") == name:
            return i
    raise KeyError(name)


CAPTURE = ANSIBLE / "roles" / "capture" / "tasks" / "main.yml"


# --- window floor from the boundary cycle's completion (spec 00083 D6) --------------------------
# When the boundary's cycle-HH.json already carries completed_at, the floor BECOMES completed_at+300
# in place of B+1800 -- usually earlier, LATER when the cycle itself ran long.
# Absent probe, failed probe, or garbage stdout -> the CONSERVATIVE B+1800 floor.

BOUNDARY = 1785744000  # 2026-08-03 08:00:00 UTC, divisible by 14400


# --- engine-role guards. Fixture keys carry the `engine_` prefix ansible-lint's
# var-naming[no-role-prefix] forces on every role-registered var -- the keys ARE the guard's
# variable names, so they cannot diverge from the committed YAML.
ENGINE = ANSIBLE / "roles" / "engine" / "tasks" / "main.yml"


def _render(text: str, variables: dict):
    from ansible.template import trust_as_template

    return Templar(loader=DataLoader(), variables=variables).template(trust_as_template(text))


# --- ops-role guards. `ops_` fixture keys for the same var-naming reason as the engine block above.
# The ops role's convention (roles/ops/defaults/main.yml: ops_image_digest has NO default) is that a
# digestless config/alloy-only converge SKIPS every image-consuming task, so each guard here carries
# `when: ops_image_digest is defined` -- refusing such a converge is a broken role, not a strict one.
OPS = ANSIBLE / "roles" / "ops" / "tasks" / "main.yml"


NAS = ANSIBLE / "roles" / "nas" / "tasks" / "main.yml"


def iter_tasks(tasks: list[dict], inherited: tuple[str, ...] = ()) -> list[tuple[dict, tuple[str, ...]]]:
    # Leaves only, each carrying the `when:` its enclosing blocks impose — Ansible's own inheritance,
    # so a task gated by its block reads as gated and a block never reads as a task in its own right.
    out: list[tuple[dict, tuple[str, ...]]] = []
    for t in tasks:
        gates = inherited + tuple(str(c) for c in when_conditions(t))
        children = [t[k] for k in ("block", "rescue", "always") if k in t]
        if children:
            for child in children:
                out.extend(iter_tasks(child, gates))
        else:
            out.append((t, gates))
    return out


def _first_balanced_group(expr: str, start: int = 0) -> str:
    open_at = expr.index("(", start)
    depth = 0
    for i in range(open_at, len(expr)):
        depth += {"(": 1, ")": -1}.get(expr[i], 0)
        if depth == 0:
            return expr[open_at : i + 1]
    raise AssertionError(f"unbalanced parentheses from {open_at} in {expr!r}")


# --- the zcache mesh (roles/cache_link).
CACHE_LINK = ANSIBLE / "roles" / "cache_link"
CACHE_LINK_TASKS = CACHE_LINK / "tasks" / "main.yml"


# --- the cache role ---
CACHE = ANSIBLE / "roles" / "cache" / "tasks" / "main.yml"
