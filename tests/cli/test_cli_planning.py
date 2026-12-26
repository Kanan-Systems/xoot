"""`xoot lane`, `xoot timetable` and `xoot due` through main()."""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest

from xoot.models.item.item import Item
from xoot.models.project.project import Project

P = ("--project", "xoot")


@pytest.fixture(name="planned", autouse=True)
def fixture_planned(work_tree: tuple[Item, ...]) -> tuple[Item, ...]:
    """goal-1/batch-1 with two subtasks."""
    return work_tree


def test_lane_set_list_and_remove(xoot: Callable[..., Any], project: Project) -> None:
    """Set prints the lanes, list matches it, remove asks first."""
    del project
    made = xoot(
        "lane", "set", "lane1", "--queue", "goal-1/batch-1", "xoot:goal-1",
        "--note", "no prod\x1b[31m", *P,
    )  # fmt: skip
    assert made.code == 0, made.err
    assert "lane1 (on)\n  now:   goal-1/batch-1" in made.out
    assert "\x1b" not in made.out
    listed = xoot("--json", "lane", "list", *P).json()
    assert listed["project"] == "xoot"
    assert listed["lanes"][0]["now"]["key"] == "goal-1/batch-1"
    assert xoot("lane", "set", "lane1", "--off", *P).out.startswith("lane1 (off)")
    assert xoot("lane", "remove", "lane1", *P, answer="n").code == 1
    assert xoot("lane", "remove", "lane1", "--yes", *P).out == "(no lanes)\n"
    missing = xoot("lane", "remove", "lane1", "--yes", *P)
    assert (missing.code, missing.err.count("NotFoundError")) == (1, 1)


def test_lane_conflicts_name_the_other_lane(xoot: Callable[..., Any]) -> None:
    """The refusal says which keys and which lane."""
    xoot("lane", "set", "lane1", "--queue", "goal-1/batch-1", *P)
    refused = xoot("lane", "set", "lane2", "--queue", "goal-1/batch-1/subtask-1", *P)
    assert refused.code == 1
    assert refused.err == (
        "error: PlanningError: goal-1/batch-1/subtask-1 overlaps goal-1/batch-1, "
        "already in the queue of lane1\n"
    )


def test_due_set_move_clear(xoot: Callable[..., Any]) -> None:
    """The timetable shows days left, progress and the move."""
    today = date.today()
    first, moved = (str(today + timedelta(days=n)) for n in (5, 9))
    assert "5d left" in xoot("due", "goal-1/batch-1", first, *P).out
    out = xoot("due", "goal-1/batch-1", moved, "--start", str(today), *P).out
    assert f"today: {today}" in out
    assert "0 of 2 done" in out
    assert f"[starts {today}; moved once, first {first}]" in out
    brief = xoot("brief", *P).out
    assert "Timetable\n" in brief and "Lanes\n" not in brief
    assert xoot("due", "goal-1/batch-1", "--clear", *P).out == "(no due dates)\n"


@pytest.mark.parametrize(
    "argv",
    [
        ("due", "goal-1", "soon"),
        ("due", "goal-1"),
        ("due", "goal-1", "2027-01-15", "--clear"),
        ("lane", "set", "lane1", "--on", "--off"),
    ],
)
def test_usage_errors(xoot: Callable[..., Any], argv: tuple[str, ...]) -> None:
    """A bad date, no date, or two opposite options is a usage error."""
    assert xoot(*argv, *P).code == 2
