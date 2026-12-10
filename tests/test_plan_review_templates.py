"""Every template `zcrypto-plan-review` renders as a dispatch prompt carries the common block.

`references/review-common.md` is where a dispatch is told what it never runs and never reads; a template rendered
without it sends an agent that was not told."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "zcrypto-plan-review"

_RENDERED = re.compile(r"[Rr]ender `references/([a-z-]+\.md)`")
_TOKEN = re.compile(r"(?m)^\{COMMON\}$")
# Each `## ` section named here is a prompt of its own, a missing one returned; any other template is one prompt whole.
_SECTIONED = {"floor-passes.md": ("exec", "blind", "scoped")}
# Rendered in three parts with the block as the third, so no token stands in the file: its first line is the recipe.
_APPENDED = {"lenses.md": "then the common block"}


def rendered(skill: str) -> list[str]:
    """The `references/` templates the skill's procedure renders, by file name."""
    return sorted(set(_RENDERED.findall(skill)))


def without_the_block(name: str, text: str) -> list[str]:
    """The prompts of one template the common block does not reach: a section's heading, or the file's name."""
    if name in _APPENDED:
        return [] if _APPENDED[name] in text.splitlines()[0] else [name]
    if name in _SECTIONED:
        parts = re.split(r"(?m)^## (.+)\n", text)
        bodies = dict(zip(parts[1::2], parts[2::2]))
        return [heading for heading in dict.fromkeys((*_SECTIONED[name], *bodies)) if not _TOKEN.search(bodies.get(heading, ""))]
    return [] if _TOKEN.search(text) else [name]


def _skill() -> str:
    return (SKILL / "SKILL.md").read_text(encoding="utf-8")


def test_the_skill_renders_the_four_templates_the_cases_below_read():
    assert rendered(_skill()) == ["fixer.md", "floor-passes.md", "lenses.md", "pin.md"]


def test_the_sections_named_are_the_ones_the_skill_renders():
    assert set(re.findall(r"§([a-z]+)", _skill())) == set(_SECTIONED["floor-passes.md"])


@pytest.mark.parametrize("name", rendered(_skill()))
def test_every_rendered_template_carries_the_common_block(name):
    text = (SKILL / "references" / name).read_text(encoding="utf-8")
    assert without_the_block(name, text) == [], f"references/{name} renders a prompt with no {{COMMON}} line"


def test_a_section_without_the_token_is_named_and_a_token_inside_a_sentence_is_none():
    sectioned = "# head\n\n## exec\n\n{COMMON}\n\n## blind\n\nRead-only.\n\n## scoped\n\nSee {COMMON} above.\n"
    assert without_the_block("floor-passes.md", sectioned) == ["blind", "scoped"]
    assert without_the_block("floor-passes.md", sectioned.replace("## exec", "### exec")) == ["exec", "blind", "scoped"]
    assert without_the_block("fixer.md", "## Constraints\n\n- one\n\n## Report\n") == ["fixer.md"]
    assert without_the_block("fixer.md", "## Constraints\n\n{COMMON}\n\n## Report\n") == []
    assert without_the_block("lenses.md", "# Lens prompts — render the shared head, then ONE lens\n") == ["lenses.md"]
