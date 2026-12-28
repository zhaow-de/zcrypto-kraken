"""The hard trial budgets and the bucket each family spends from; design in docs/specs/00133-t0222-trial-attempts-design.md."""

from __future__ import annotations

# Master plan §12's budgets: B shared by its families and P1 unbudgeted (docs/specs/00133 D5, which cites both rulings),
# S the short side's (docs/specs/00177 D9), R the coin ranking's (docs/specs/00180 D9), M the perpetuals programme's
# (docs/specs/00185-perps-programme-design.md D6).
BUCKET_OF: dict[str, str | None] = {
    "A1": "A",
    "B1": "B",
    "B2": "B",
    "B3": "B",
    "B4": "B",
    "C3": "C",
    "P1": None,
    "S1": "S",
    "R1": "R",
    "M1": "M",
    "M2": "M",
    "M3": "M",
}
BUDGET: dict[str, int] = {"A": 40, "B": 25, "C": 10, "S": 3, "R": 1, "M": 10}
# A family's own count inside its bucket. What the caps leave of a bucket is assigned on the owner's word alone: a try from
# it raises a cap here, or adds a family with its own, in a pull request that quotes that word. Of M's six, three are the
# design's reserve and three are what M1 left: its funding read closed the family, and its cap is 0
# (docs/research/10.phase4-decisions.md, [iter-237] and the [00185] entry on its three tries).
FAMILY_CAP: dict[str, int] = {"M1": 0, "M2": 3, "M3": 1}
