"""SQL access for lanes and their queues."""

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from xoot.models.fields import format_timestamp
from xoot.models.planning.lane import Lane
from xoot.repositories.stored_row import from_row

_COLUMNS = "id, project_id, label, enabled, repos, note, created_at, updated_at"


def of_project(conn: sqlite3.Connection, project_id: int) -> list[Lane]:
    """
    List a project's lanes by label.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - lanes (list[Lane]): the lanes.
    """
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM lane WHERE project_id = ? ORDER BY label",
        (project_id,),
    ).fetchall()
    return [from_row(Lane, "lane", row) for row in rows]


def by_label(conn: sqlite3.Connection, project_id: int, label: str) -> Lane | None:
    """
    Fetch a lane by its label.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - label (str): the label.

    Returns:
        - lane (Lane | None): the lane, or None.
    """
    row = conn.execute(
        f"SELECT {_COLUMNS} FROM lane WHERE project_id = ? AND label = ?",
        (project_id, label),
    ).fetchone()
    return None if row is None else from_row(Lane, "lane", row)


def put(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    *,
    project_id: int,
    label: str,
    enabled: bool,
    repos: str,
    note: str,
    now: datetime,
) -> Lane:
    """
    Store a lane, or replace the columns of the one with this label.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - project_id (int): the project.
        - label (str): the lane's label.
        - enabled (bool): on or off.
        - repos (str): where the lane works.
        - note (str): what always holds for the lane.
        - now (datetime): the write's timestamp.

    Returns:
        - lane (Lane): the stored lane.
    """
    row = conn.execute(
        "INSERT INTO lane (project_id, label, enabled, repos, note, created_at, "
        "updated_at) VALUES (:project_id, :label, :enabled, :repos, :note, :now, "
        ":now) ON CONFLICT (project_id, label) DO UPDATE SET "
        "enabled = excluded.enabled, repos = excluded.repos, note = excluded.note, "
        f"updated_at = excluded.updated_at RETURNING {_COLUMNS}",
        {
            "project_id": project_id,
            "label": label,
            "enabled": int(enabled),
            "repos": repos,
            "note": note,
            "now": format_timestamp(now),
        },
    ).fetchone()
    return from_row(Lane, "lane", row)


def queue(conn: sqlite3.Connection, lane_id: int) -> list[int]:
    """
    List a lane's queued item ids in order.

    Args:
        - conn (sqlite3.Connection): open connection.
        - lane_id (int): the lane.

    Returns:
        - item_ids (list[int]): the queue.
    """
    rows = conn.execute(
        "SELECT item_id FROM lane_queue WHERE lane_id = ? ORDER BY position",
        (lane_id,),
    ).fetchall()
    return [int(row[0]) for row in rows]


def replace_queue(
    conn: sqlite3.Connection, lane: Lane, item_ids: Sequence[int]
) -> None:
    """
    Replace a lane's queue.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - lane (Lane): the lane.
        - item_ids (Sequence[int]): the new queue, in order.
    """
    conn.execute("DELETE FROM lane_queue WHERE lane_id = ?", (lane.id,))
    conn.executemany(
        "INSERT INTO lane_queue (project_id, lane_id, position, item_id) "
        "VALUES (?, ?, ?, ?)",
        [
            (lane.project_id, lane.id, position, item_id)
            for position, item_id in enumerate(item_ids, start=1)
        ],
    )


def delete(conn: sqlite3.Connection, lane: Lane) -> None:
    """
    Remove a lane and its queue.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - lane (Lane): the lane.
    """
    replace_queue(conn, lane, ())
    conn.execute("DELETE FROM lane WHERE id = ?", (lane.id,))
