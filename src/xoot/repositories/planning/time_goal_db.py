"""SQL access for time goals."""

import sqlite3

from xoot.models.planning.time_goal import TimeGoal
from xoot.repositories.stored_row import from_row

_COLUMNS = "item_id, project_id, start_on, due_on, first_due_on, moves, updated_at"


def get(conn: sqlite3.Connection, item_id: int) -> TimeGoal | None:
    """
    Fetch an item's time goal.

    Args:
        - conn (sqlite3.Connection): open connection.
        - item_id (int): the item.

    Returns:
        - goal (TimeGoal | None): the time goal, or None.
    """
    row = conn.execute(
        f"SELECT {_COLUMNS} FROM time_goal WHERE item_id = ?", (item_id,)
    ).fetchone()
    return None if row is None else from_row(TimeGoal, "time_goal", row)


def of_project(conn: sqlite3.Connection, project_id: int) -> list[TimeGoal]:
    """
    List a project's time goals, earliest due date first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - goals (list[TimeGoal]): the time goals.
    """
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM time_goal WHERE project_id = ? "
        "ORDER BY due_on, item_id",
        (project_id,),
    ).fetchall()
    return [from_row(TimeGoal, "time_goal", row) for row in rows]


def put(conn: sqlite3.Connection, goal: TimeGoal) -> None:
    """
    Store an item's time goal, replacing the one it has.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - goal (TimeGoal): the full row.
    """
    conn.execute(
        "INSERT INTO time_goal (item_id, project_id, start_on, due_on, "
        "first_due_on, moves, updated_at) VALUES (:item_id, :project_id, "
        ":start_on, :due_on, :first_due_on, :moves, :updated_at) "
        "ON CONFLICT (item_id) DO UPDATE SET start_on = excluded.start_on, "
        "due_on = excluded.due_on, moves = excluded.moves, "
        "updated_at = excluded.updated_at",
        goal.model_dump(mode="json"),
    )


def delete(conn: sqlite3.Connection, item_id: int) -> bool:
    """
    Remove an item's time goal.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - item_id (int): the item.

    Returns:
        - removed (bool): False when it had none.
    """
    cursor = conn.execute("DELETE FROM time_goal WHERE item_id = ?", (item_id,))
    return cursor.rowcount == 1
