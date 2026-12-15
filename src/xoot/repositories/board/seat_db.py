"""
SQL access for board seats.

Only a seat without left_at is active: the active ones hold their label and
session (partial unique indexes), a left one only keeps its history.
"""

import sqlite3
from datetime import datetime

from xoot.exceptions.stale_write_error import StaleWriteError
from xoot.models.board.board_seat import BoardSeat
from xoot.models.event.client import Client
from xoot.models.fields import format_timestamp
from xoot.repositories.stored_row import from_row

_SELECT = (
    "SELECT id, project_id, goal_item_id, label, session, client, created_at, "
    "left_at FROM board_seat"
)


def insert(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    *,
    project_id: int,
    goal_item_id: int,
    label: str,
    session: str,
    client: Client,
    now: datetime,
) -> BoardSeat:
    """
    Seat a conversation on a goal.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - project_id (int): the project.
        - goal_item_id (int): the goal it works on.
        - label (str): the name others address it by.
        - session (str): the token it is found again by.
        - client (Client): chat or code.
        - now (datetime): the write's timestamp.

    Returns:
        - seat (BoardSeat): the stored seat.
    """
    row = conn.execute(
        "INSERT INTO board_seat (project_id, goal_item_id, label, session, "
        "client, created_at) VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
        (project_id, goal_item_id, label, session, str(client), format_timestamp(now)),
    ).fetchone()
    return _require(conn, int(row[0]))


def get(conn: sqlite3.Connection, seat_id: int) -> BoardSeat | None:
    """
    Fetch a seat by id, left or not.

    Args:
        - conn (sqlite3.Connection): open connection.
        - seat_id (int): seat id.

    Returns:
        - seat (BoardSeat | None): the seat, or None.
    """
    row = conn.execute(f"{_SELECT} WHERE id = ?", (seat_id,)).fetchone()
    return None if row is None else from_row(BoardSeat, "board_seat", row)


def by_session(
    conn: sqlite3.Connection, project_id: int, session: str
) -> BoardSeat | None:
    """
    Fetch the active seat a session holds.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - session (str): the session token.

    Returns:
        - seat (BoardSeat | None): the seat, or None.
    """
    row = conn.execute(
        f"{_SELECT} WHERE project_id = ? AND session = ? AND left_at IS NULL",
        (project_id, session),
    ).fetchone()
    return None if row is None else from_row(BoardSeat, "board_seat", row)


def by_label(conn: sqlite3.Connection, project_id: int, label: str) -> BoardSeat | None:
    """
    Fetch the active seat with a label.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - label (str): the label.

    Returns:
        - seat (BoardSeat | None): the seat, or None.
    """
    row = conn.execute(
        f"{_SELECT} WHERE project_id = ? AND label = ? AND left_at IS NULL",
        (project_id, label),
    ).fetchone()
    return None if row is None else from_row(BoardSeat, "board_seat", row)


def active(conn: sqlite3.Connection, project_id: int) -> list[BoardSeat]:
    """
    List a project's active seats, oldest first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - seats (list[BoardSeat]): the seats.
    """
    rows = conn.execute(
        f"{_SELECT} WHERE project_id = ? AND left_at IS NULL ORDER BY id",
        (project_id,),
    ).fetchall()
    return [from_row(BoardSeat, "board_seat", row) for row in rows]


def reseat(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    seat_id: int,
    *,
    goal_item_id: int,
    label: str,
    session: str,
    client: Client,
) -> BoardSeat:
    """
    Point an active seat at a goal, label and session; its id, messages and
    reads stay, so a role keeps its history across conversations.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - seat_id (int): the seat.
        - goal_item_id (int): the goal.
        - label (str): the label.
        - session (str): the session now holding it.
        - client (Client): chat or code.

    Returns:
        - seat (BoardSeat): the updated seat.
    """
    conn.execute(
        "UPDATE board_seat SET goal_item_id = ?, label = ?, session = ?, "
        "client = ? WHERE id = ? AND left_at IS NULL",
        (goal_item_id, label, session, str(client), seat_id),
    )
    return _require(conn, seat_id)


def leave(conn: sqlite3.Connection, seat_id: int, now: datetime) -> BoardSeat:
    """
    Free an active seat's label and session.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - seat_id (int): the seat.
        - now (datetime): the write's timestamp.

    Returns:
        - seat (BoardSeat): the left seat.
    """
    conn.execute(
        "UPDATE board_seat SET left_at = ? WHERE id = ? AND left_at IS NULL",
        (format_timestamp(now), seat_id),
    )
    return _require(conn, seat_id)


def _require(conn: sqlite3.Connection, seat_id: int) -> BoardSeat:
    seat = get(conn, seat_id)
    if seat is None:
        raise StaleWriteError("a board seat vanished inside its own transaction")
    return seat


def of_project(conn: sqlite3.Connection, project_id: int) -> list[BoardSeat]:
    """
    List every seat of a project, left ones included, oldest first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - seats (list[BoardSeat]): the seats.
    """
    rows = conn.execute(
        f"{_SELECT} WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    return [from_row(BoardSeat, "board_seat", row) for row in rows]
