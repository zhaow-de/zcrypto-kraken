"""Every prompt `zcrypto-plan-review` dispatches carries the standing lines.

`references/standing-lines.md` is where a dispatch is told what it never runs and never reads. A template takes it
through its `{COMMON}` line, `references/review-common.md` holding the `{STANDING}` line, and a brief through
`launch-read.py brief`; a prompt neither reaches sends an agent that was not told."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
SKILL = _ROOT / ".claude" / "skills" / "zcrypto-plan-review"
_spec = importlib.util.spec_from_file_location("launch_read", _ROOT / "infra" / "scripts" / "launch-read.py")
launch_read = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launch_read)

_RENDERED = re.compile(r"[Rr]ender `references/([a-z-]+\.md)`")
_TOKEN = re.compile(r"(?m)^\{COMMON\}$")
_STANDING = re.compile(r"(?m)^\{STANDING\}$")
_LINES, _COMMON = "standing-lines.md", "review-common.md"
# No template: `launch-read.py brief --contract` appends it to a brief with the lines.
_BRIEFED = {"implementer-contract.md"}
# Each `## ` section named here is a prompt of its own, a missing one returned; any other template is one prompt whole.
_SECTIONED = {"floor-passes.md": ("exec", "blind", "scoped")}
# Rendered in three parts with the block as the third, so no token stands in the file: its first line is the recipe.
_APPENDED = {"lenses.md": "then the common block"}


def rendered(skill: str) -> list[str]:
    """The `references/` templates the skill's procedure renders, by file name."""
    return sorted(set(_RENDERED.findall(skill)))


def without(token: re.Pattern[str], name: str, text: str) -> list[str]:
    """The prompts of one template that hold no line of their own for the token: a section's heading, or the file's name."""
    if name in _SECTIONED:
        parts = re.split(r"(?m)^## (.+)\n", text)
        bodies = dict(zip(parts[1::2], parts[2::2]))
        return [heading for heading in dict.fromkeys((*_SECTIONED[name], *bodies)) if not token.search(bodies.get(heading, ""))]
    return [] if token.search(text) else [name]


def without_the_block(name: str, text: str) -> list[str]:
    """The prompts of one template the common block does not reach."""
    if name in _APPENDED:
        return [] if _APPENDED[name] in text.splitlines()[0] else [name]
    return without(_TOKEN, name, text)


def untold(texts: dict[str, str]) -> list[str]:
    """The prompts among the files of `references/`, by name, that the standing lines reach neither through a
    `{STANDING}` line of their own nor through a common block that holds one."""
    carried = not without(_STANDING, _COMMON, texts.get(_COMMON, ""))
    missing = [] if carried else [_COMMON]
    for name, text in texts.items():
        if name in {_LINES, _COMMON, *_BRIEFED}:
            continue
        direct = without(_STANDING, name, text)
        through = without_the_block(name, text) if carried else direct
        missing += [prompt if prompt == name else f"{name} §{prompt}" for prompt in direct if prompt in through]
    return sorted(missing)


def _references() -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in sorted((SKILL / "references").glob("*.md"))}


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


def test_the_standing_lines_reach_every_prompt_under_references():
    assert untold(_references()) == [], "give each prompt named a `{COMMON}` line, or a `{STANDING}` line of its own"


def test_a_prompt_the_lines_do_not_reach_is_named():
    lines, common = {_LINES: "## Standing lines\n\n- One.\n"}, {_COMMON: "## Evidence\n\n{STANDING}\n"}
    assert untold({**lines, **common, "pin.md": "Read.\n\n{COMMON}\n", "lenses.md": "# render it, then the common block\n"}) == []
    assert untold({**lines, **common, "new.md": "You are a reader.\n"}) == ["new.md"]
    assert untold({**lines, **common, "new.md": "You are a reader.\n\n{STANDING}\n"}) == []
    assert untold({**lines, **common, "new.md": "Open `references/standing-lines.md` and {STANDING} first.\n"}) == ["new.md"]
    told_nothing = {_COMMON: "## Evidence\n\nSee {STANDING}.\n", "pin.md": "Read.\n\n{COMMON}\n", "own.md": "{STANDING}\n"}
    assert untold({**lines, **told_nothing}) == ["pin.md", _COMMON]
    assert untold({**lines, "pin.md": "Read.\n\n{COMMON}\n"}) == ["pin.md", _COMMON]
    sectioned = "# head\n\n## exec\n\n{COMMON}\n\n## blind\n\n{STANDING}\n\n## scoped\n\nRead-only.\n"
    assert untold({**lines, **common, "floor-passes.md": sectioned}) == ["floor-passes.md §scoped"]
    assert untold({**lines, **common, "implementer-contract.md": "# Implementer contract\n"}) == []


def test_the_lines_are_plain_bullets_under_the_heading_their_carriers_look_for():
    text = _references()[_LINES]
    head, blank, *bullets = text.splitlines()
    assert (head, blank) == ("## Standing lines", "") and len(bullets) >= 2
    assert all(line.startswith("- ") for line in bullets), "one bullet a line: the file is appended to hand-written briefs"
    assert not re.search(r"\{[A-Z_]+\}", text), "the lines are substituted into a render that refuses a surviving token"


def test_a_briefed_reference_is_the_file_launch_read_appends_with_the_lines():
    assert {launch_read.CONTRACT} == {SKILL / "references" / name for name in _BRIEFED}
    assert launch_read.STANDING_LINES == SKILL / "references" / _LINES
    assert "no `## Standing lines` block is incomplete" in _references()[launch_read.CONTRACT.name]


def test_the_skill_says_which_file_each_block_token_takes():
    skill = _skill()
    for token, name in (("COMMON", _COMMON), ("STANDING", _LINES)):
        assert f"`{{{token}}}` the text of `references/{name}`" in skill
    assert "it carries `{STANDING}`, `{OUT}` and `{BLAST_RADIUS}` of its own" in skill, (
        "a token inside the block is rendered after it"
    )
