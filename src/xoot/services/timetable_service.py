"""
Time goals: the date an item should be done by, and how it stands today.

Dates are local calendar days: "due Friday" means the user's Friday, so the
UTC time an item was closed is converted before it is compared.
"""

import sqlite3
from datetime import UTC, date, datetime

from xoot.exceptions.planning_error import PlanningError
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.planning.time_goal import TimeGoal
from xoot.models.planning.time_row import TimeRow
from xoot.models.planning.time_status import TimeStatus
from xoot.models.workflow.category import TERMINAL_CATEGORIES, Category
from xoot.models.workflow.workflow_definition import WorkflowDefinition
from xoot.repositories.event import event_db
from xoot.repositories.item import item_db
from xoot.repositories.planning import time_goal_db
from xoot.services.id_checks import check_id
from xoot.services.lookups import active_workflow, require_item, require_project
from xoot.store.store import Store

DUE_SOON_DAYS = 3


def set_time_goal(  # pylint: disable=too-many-arguments
    store: Store,
    item_id: int,
    due_on: date,
    start_on: date | None = None,
    *,
    keep_start: bool = True,
    undo: bool = False,
) -> TimeGoal:
    """
    Give an item a due date, or move the one it has.

    Args:
        - store (Store): the database.
        - item_id (int): the item.
        - due_on (date): when it should be done.
        - start_on (date | None): when its work starts.
        - keep_start (bool): what a start_on of None means: keep the stored
          start, or, when False, have none.
        - undo (bool): this takes back the last move, a slip of the mouse
          say, so that move is uncounted instead of a second one counted.

    Returns:
        - goal (TimeGoal): the stored time goal.

    Raises:
        - PlanningError: the start is after the due date.
        - InvalidIdError: item_id is not an int id.
        - NotFoundError: no such item.
    """
    check_id("item_id", item_id)
    now = datetime.now(UTC)
    with store.write() as conn:
        item = require_item(conn, item_id)
        stored = time_goal_db.get(conn, item_id)
        if start_on is None and stored is not None and keep_start:
            start_on = stored.start_on
        if start_on is not None and start_on > due_on:
            raise PlanningError(
                f"{item.key} would start on {start_on}, after it is due on {due_on}"
            )
        moves = 0 if stored is None else stored.moves
        if stored is not None and stored.due_on != due_on:
            moves = max(0, moves - 1) if undo else moves + 1
        goal = TimeGoal(
            item_id=item_id,
            project_id=item.project_id,
            start_on=start_on,
            due_on=due_on,
            first_due_on=due_on if stored is None else stored.first_due_on,
            moves=moves,
            updated_at=now,
        )
        time_goal_db.put(conn, goal)
        return goal


def clear_time_goal(store: Store, item_id: int) -> bool:
    """
    Take an item off the timetable.

    Args:
        - store (Store): the database.
        - item_id (int): the item.

    Returns:
        - removed (bool): False when it had no time goal.

    Raises:
        - InvalidIdError: item_id is not an int id.
        - NotFoundError: no such item.
    """
    check_id("item_id", item_id)
    with store.write() as conn:
        require_item(conn, item_id)
        return time_goal_db.delete(conn, item_id)


def timetable(
    conn: sqlite3.Connection, project_id: int, today: date, include_closed: bool = False
) -> list[TimeRow]:
    """
    List a project's items with a time goal, earliest due date first.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.
        - today (date): the user's calendar day.
        - include_closed (bool): also list done and dropped items.

    Returns:
        - rows (list[TimeRow]): the timetable.

    Raises:
        - NotFoundError: no such project.
    """
    goals = time_goal_db.of_project(conn, project_id)
    if not goals:
        return []
    definition = active_workflow(conn, require_project(conn, project_id)).definition
    due = {goal.item_id: goal.due_on for goal in goals}
    rows = []
    for goal in goals:
        item = require_item(conn, goal.item_id)
        category = _category(definition, item)
        closed = category in TERMINAL_CATEGORIES
        if closed and not include_closed:
            continue
        done_on = _closed_on(conn, item) if closed else None
        done, total = child_progress(conn, definition, item)
        rows.append(
            TimeRow(
                item=item,
                goal=goal,
                status=_status(category, goal, done_on, today),
                done_on=done_on,
                children_done=done,
                children_total=total,
                later_than=_later_than(conn, item, due),
            )
        )
    return rows


def _category(definition: WorkflowDefinition, item: Item) -> Category | None:
    return definition.for_kind(item.kind).category_of(item.state)


def _status(
    category: Category | None, goal: TimeGoal, done_on: date | None, today: date
) -> TimeStatus:
    if category is Category.DROPPED:
        return TimeStatus.DROPPED
    if done_on is not None:
        return TimeStatus.MET if done_on <= goal.due_on else TimeStatus.MISSED
    if today > goal.due_on:
        return TimeStatus.LATE
    if (goal.due_on - today).days <= DUE_SOON_DAYS:
        return TimeStatus.DUE_SOON
    if goal.start_on is not None and today < goal.start_on:
        return TimeStatus.PLANNED
    return TimeStatus.ON_TRACK


def _closed_on(conn: sqlite3.Connection, item: Item) -> date:
    """The local day of the last state change; later edits do not count."""
    changed = event_db.last_state_change(conn, item.id)
    return (item.updated_at if changed is None else changed).astimezone().date()


def child_progress(
    conn: sqlite3.Connection, definition: WorkflowDefinition, item: Item
) -> tuple[int, int]:
    """
    Count an item's direct children: batches of a goal, subtasks of a batch.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - definition (WorkflowDefinition): the project's workflow.
        - item (Item): the item.

    Returns:
        - counts (tuple[int, int]): how many are done, of how many that were
          not dropped.
    """
    children = [
        _category(definition, child)
        for child in item_db.list_children(conn, item.project_id, [item.id])
        if child.kind is not ItemKind.BACKLOG
    ]
    dropped = children.count(Category.DROPPED)
    return children.count(Category.DONE), len(children) - dropped


def _later_than(
    conn: sqlite3.Connection, item: Item, due: dict[int, date]
) -> str | None:
    """The nearest item above that is due before this one."""
    above = item.parent_id
    while above is not None:
        parent = require_item(conn, above)
        if above in due and due[above] < due[item.id]:
            return parent.key
        above = parent.parent_id
    return None
