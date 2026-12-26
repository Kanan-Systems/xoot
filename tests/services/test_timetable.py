"""Time goals: statuses against a fixed day, moves counted, progress and order."""

from collections.abc import Callable
from datetime import date, timedelta

import pytest

from xoot.exceptions.planning_error import PlanningError
from xoot.models.event.write_context import WriteContext
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.item.item_update import ItemUpdate
from xoot.models.project.project import Project
from xoot.services.item_service import get_item, update_item
from xoot.services.timetable_service import clear_time_goal, set_time_goal, timetable
from xoot.store.store import Store

TODAY = date(2027, 1, 15)


def day(offset: int) -> date:
    """TODAY plus some days."""
    return TODAY + timedelta(days=offset)


@pytest.fixture(name="goal")
def fixture_goal(project: Project, make_item: Callable[..., Item]) -> Item:
    """One goal to put on the timetable."""
    return make_item(project, ItemKind.GOAL, title="launch")


@pytest.mark.parametrize(
    ("due", "start", "status"),
    [
        (-1, None, "late"),
        (0, None, "due_soon"),
        (3, None, "due_soon"),
        (4, None, "on_track"),
        (9, 1, "planned"),
        (9, 0, "on_track"),
        (2, 1, "due_soon"),
    ],
)
def test_open_statuses(  # pylint: disable=too-many-arguments
    store: Store,
    project: Project,
    goal: Item,
    *,
    due: int,
    start: int | None,
    status: str,
) -> None:
    """Each boundary day falls on the right side."""
    set_time_goal(store, goal.id, day(due), None if start is None else day(start))
    with store.read() as conn:
        assert [r.status for r in timetable(conn, project.id, TODAY)] == [status]


def test_closing_meets_or_misses_the_date(
    store: Store, project: Project, goal: Item, ctx: WriteContext
) -> None:
    """The day of the state change counts, not of a later edit."""
    today = date.today()
    set_time_goal(store, goal.id, today)
    update_item(store, goal.id, goal.version, ItemUpdate(state="done"), ctx)
    raw_day = "2000-01-02T12:00:00.000000Z"
    with store.write() as conn:
        # An edit long after the close must not move done_on.
        conn.execute("UPDATE item SET updated_at = ? WHERE id = ?", (raw_day, goal.id))
    with store.read() as conn:
        assert not timetable(conn, project.id, today)
        (row,) = timetable(conn, project.id, today, include_closed=True)
    assert (row.status, row.done_on) == ("met", today)
    set_time_goal(store, goal.id, today - timedelta(days=1))
    with store.read() as conn:
        (row,) = timetable(conn, project.id, today, include_closed=True)
    assert row.status == "missed"


def test_dropped_items_are_neither(
    store: Store, project: Project, goal: Item, ctx: WriteContext
) -> None:
    """Dropping work is not missing its date."""
    set_time_goal(store, goal.id, day(-9))
    update_item(store, goal.id, goal.version, ItemUpdate(state="dropped"), ctx)
    with store.read() as conn:
        (row,) = timetable(conn, project.id, TODAY, include_closed=True)
    assert row.status == "dropped"


def test_moves_are_counted_against_the_first_date(store: Store, goal: Item) -> None:
    """Setting the same date again is no move; the start is kept."""
    set_time_goal(store, goal.id, day(5), day(1))
    set_time_goal(store, goal.id, day(5))
    set_time_goal(store, goal.id, day(8))
    moved = set_time_goal(store, goal.id, day(6))
    assert (moved.first_due_on, moved.moves, moved.start_on) == (day(5), 2, day(1))


def test_a_start_after_the_due_date_is_refused(store: Store, goal: Item) -> None:
    """Also when only the due date moves before the stored start."""
    with pytest.raises(PlanningError, match="after it is due"):
        set_time_goal(store, goal.id, day(1), day(2))
    set_time_goal(store, goal.id, day(5), day(3))
    with pytest.raises(PlanningError, match="after it is due"):
        set_time_goal(store, goal.id, day(2))


def test_clear_takes_the_item_off(store: Store, project: Project, goal: Item) -> None:
    """Clearing twice is harmless, and touches the item in no way."""
    set_time_goal(store, goal.id, day(5))
    assert clear_time_goal(store, goal.id) is True
    assert clear_time_goal(store, goal.id) is False
    assert get_item(store, goal.id) == goal
    with store.read() as conn:
        assert not timetable(conn, project.id, TODAY)


def test_order_progress_and_parent_conflicts(
    store: Store, project: Project, work_tree: tuple[Item, ...], ctx: WriteContext
) -> None:
    """Earliest first; a batch counts its subtasks; a child due after its
    goal names the goal."""
    goal, batch, first, _ = work_tree
    update_item(store, first.id, first.version, ItemUpdate(state="done"), ctx)
    set_time_goal(store, batch.id, day(20))
    set_time_goal(store, goal.id, day(10))
    with store.read() as conn:
        rows = timetable(conn, project.id, TODAY)
    assert [
        (r.item.key, r.children_done, r.children_total, r.later_than) for r in rows
    ] == [("goal-1", 0, 1, None), ("goal-1/batch-1", 1, 2, "goal-1")]
