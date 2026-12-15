"""SQL access for goal relations."""

import sqlite3
from datetime import datetime

from xoot.exceptions.stale_write_error import StaleWriteError
from xoot.models.board.goal_relation import GoalRelation
from xoot.models.board.relation_kind import RelationKind
from xoot.models.fields import format_timestamp
from xoot.repositories.stored_row import from_row

_COLUMNS = "id, project_id, from_item_id, to_item_id, kind, reason, seat_id, created_at"


def put(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    *,
    project_id: int,
    from_item_id: int,
    to_item_id: int,
    kind: RelationKind,
    reason: str,
    seat_id: int,
    now: datetime,
) -> GoalRelation:
    """
    Store a relation, or replace the reason of the same pair and kind.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - project_id (int): the project.
        - from_item_id (int): the goal the relation is read from.
        - to_item_id (int): the other goal.
        - kind (RelationKind): how the first bears on the second.
        - reason (str): why.
        - seat_id (int): the seat that said so.
        - now (datetime): the write's timestamp.

    Returns:
        - relation (GoalRelation): the stored relation.
    """
    row = conn.execute(
        "INSERT INTO goal_relation (project_id, from_item_id, to_item_id, kind, "
        "reason, seat_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (project_id, from_item_id, to_item_id, kind) DO UPDATE SET "
        "reason = excluded.reason, seat_id = excluded.seat_id, "
        f"created_at = excluded.created_at RETURNING {_COLUMNS}",
        (
            project_id,
            from_item_id,
            to_item_id,
            str(kind),
            reason,
            seat_id,
            format_timestamp(now),
        ),
    ).fetchone()
    if row is None:
        raise StaleWriteError("a goal relation vanished inside its own transaction")
    return from_row(GoalRelation, "goal_relation", row)


def of_project(conn: sqlite3.Connection, project_id: int) -> list[GoalRelation]:
    """
    List a project's goal relations, oldest first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - relations (list[GoalRelation]): the relations.
    """
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM goal_relation WHERE project_id = ? ORDER BY id",
        (project_id,),
    ).fetchall()
    return [from_row(GoalRelation, "goal_relation", row) for row in rows]
