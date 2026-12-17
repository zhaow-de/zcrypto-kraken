"""The hard trial budgets and the bucket each family spends from; design in docs/specs/00133-t0222-trial-attempts-design.md."""

from __future__ import annotations

# Master plan §12's budgets: B shared by its families and P1 unbudgeted (docs/specs/00133 D5, which cites both rulings),
# S the short side's (docs/specs/00177 D9), R the coin ranking's (docs/specs/00180 D9).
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
}
BUDGET: dict[str, int] = {"A": 40, "B": 25, "C": 10, "S": 3, "R": 1}
