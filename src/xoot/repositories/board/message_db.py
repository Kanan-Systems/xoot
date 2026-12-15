"""
SQL access for board messages and who has read them.

A seat sees a message addressed to it, and a message to everyone sent by
another seat after it was seated: a conversation that joins late is not
told about what was said before it arrived.
"""

import sqlite3
from datetime import datetime

from xoot.exceptions.stale_write_error import StaleWriteError
from xoot.models.board.board_message import BoardMessage
from xoot.models.board.board_seat import BoardSeat
from xoot.models.fields import format_timestamp
from xoot.repositories.stored_row import from_row

_SELECT = (
    "SELECT m.id, m.project_id, m.from_seat_id, m.to_seat_id, m.reply_to_id, "
    "m.title, m.body, m.created_at FROM board_message AS m"
)
# What a seat (:seat, seated at :since) can see; never its own messages.
_VISIBLE = (
    "m.project_id = :project AND m.from_seat_id <> :seat AND ("
    "m.to_seat_id = :seat OR (m.to_seat_id IS NULL AND m.created_at >= :since))"
)
_UNREAD = (
    "NOT EXISTS (SELECT 1 FROM board_read AS r "
    "WHERE r.message_id = m.id AND r.seat_id = :seat)"
)


def _seat_args(seat: BoardSeat) -> dict[str, object]:
    return {
        "project": seat.project_id,
        "seat": seat.id,
        "since": format_timestamp(seat.created_at),
    }


def insert(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    *,
    sender: BoardSeat,
    to_seat_id: int | None,
    reply_to_id: int | None,
    title: str,
    body: str,
    now: datetime,
) -> BoardMessage:
    """
    Store a message.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - sender (BoardSeat): the seat it comes from.
        - to_seat_id (int | None): the addressee, or None for every seat.
        - reply_to_id (int | None): the message it answers.
        - title (str): the short line readers see first.
        - body (str): the text.
        - now (datetime): the write's timestamp.

    Returns:
        - message (BoardMessage): the stored message.
    """
    row = conn.execute(
        "INSERT INTO board_message (project_id, from_seat_id, to_seat_id, "
        "reply_to_id, title, body, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
        "RETURNING id",
        (
            sender.project_id,
            sender.id,
            to_seat_id,
            reply_to_id,
            title,
            body,
            format_timestamp(now),
        ),
    ).fetchone()
    message = get(conn, sender.project_id, int(row[0]))
    if message is None:
        raise StaleWriteError("a board message vanished inside its own transaction")
    return message


def get(
    conn: sqlite3.Connection, project_id: int, message_id: int
) -> BoardMessage | None:
    """
    Fetch a message of a project by id.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - message_id (int): message id.

    Returns:
        - message (BoardMessage | None): the message, or None.
    """
    row = conn.execute(
        f"{_SELECT} WHERE m.project_id = ? AND m.id = ?", (project_id, message_id)
    ).fetchone()
    return None if row is None else from_row(BoardMessage, "board_message", row)


def can_see(conn: sqlite3.Connection, seat: BoardSeat, message_id: int) -> bool:
    """
    Whether a seat may read a message: addressed to it, or sent by it.

    Args:
        - conn (sqlite3.Connection): open connection.
        - seat (BoardSeat): the reader.
        - message_id (int): the message.

    Returns:
        - visible (bool): True when the seat may read it.
    """
    row = conn.execute(
        "SELECT 1 FROM board_message AS m WHERE m.id = :message AND "
        f"(({_VISIBLE}) OR (m.project_id = :project AND m.from_seat_id = :seat))",
        {**_seat_args(seat), "message": message_id},
    ).fetchone()
    return row is not None


def unread(conn: sqlite3.Connection, seat: BoardSeat, limit: int) -> list[BoardMessage]:
    """
    List the messages a seat has not read, oldest first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - seat (BoardSeat): the reader.
        - limit (int): the most to return.

    Returns:
        - messages (list[BoardMessage]): the unread messages.
    """
    rows = conn.execute(
        f"{_SELECT} WHERE {_VISIBLE} AND {_UNREAD} ORDER BY m.id LIMIT :limit",
        {**_seat_args(seat), "limit": limit},
    ).fetchall()
    return [from_row(BoardMessage, "board_message", row) for row in rows]


def unread_by_sender(
    conn: sqlite3.Connection, seat: BoardSeat
) -> list[tuple[int, int]]:
    """
    Count a seat's unread messages per sending seat.

    Args:
        - conn (sqlite3.Connection): open connection.
        - seat (BoardSeat): the reader.

    Returns:
        - counts (list[tuple[int, int]]): (sender seat id, unread count), by
          sender id.
    """
    rows = conn.execute(
        f"SELECT m.from_seat_id, count(*) FROM board_message AS m "
        f"WHERE {_VISIBLE} AND {_UNREAD} GROUP BY m.from_seat_id "
        "ORDER BY m.from_seat_id",
        _seat_args(seat),
    ).fetchall()
    return [(int(row[0]), int(row[1])) for row in rows]


def mark_read(
    conn: sqlite3.Connection, seat: BoardSeat, message_ids: list[int], now: datetime
) -> None:
    """
    Record that a seat has read messages; reading twice changes nothing.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - seat (BoardSeat): the reader.
        - message_ids (list[int]): messages the seat can see.
        - now (datetime): the write's timestamp.
    """
    conn.executemany(
        "INSERT OR IGNORE INTO board_read (project_id, message_id, seat_id, "
        "read_at) VALUES (?, ?, ?, ?)",
        [(seat.project_id, mid, seat.id, format_timestamp(now)) for mid in message_ids],
    )


def recent(conn: sqlite3.Connection, project_id: int, limit: int) -> list[BoardMessage]:
    """
    List a project's newest messages, whoever they are for, newest first.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - limit (int): the most to return.

    Returns:
        - messages (list[BoardMessage]): the messages.
    """
    rows = conn.execute(
        f"{_SELECT} WHERE m.project_id = ? ORDER BY m.id DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [from_row(BoardMessage, "board_message", row) for row in rows]


def totals(conn: sqlite3.Connection, project_id: int) -> tuple[int, int, int]:
    """
    Count a project's messages and reads, and give its newest message id.

    Messages and reads are only ever added, so together these change
    whenever either does.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.

    Returns:
        - totals (tuple[int, int, int]): message count, newest message id
          (0 when none), read count.
    """
    messages, newest = conn.execute(
        "SELECT count(*), coalesce(max(id), 0) FROM board_message "
        "WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    reads = conn.execute(
        "SELECT count(*) FROM board_read WHERE project_id = ?", (project_id,)
    ).fetchone()[0]
    return int(messages), int(newest), int(reads)


def reads_of(
    conn: sqlite3.Connection, project_id: int, message_ids: list[int]
) -> list[tuple[int, int, str]]:
    """
    List who has read the given messages, and when.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - message_ids (list[int]): the messages.

    Returns:
        - reads (list[tuple[int, int, str]]): (message id, seat id, read_at
          as stored), by message then time.
    """
    if not message_ids:
        return []
    # One bound parameter per id; the dashboard asks for at most a few hundred.
    marks = ", ".join("?" for _ in message_ids)
    rows = conn.execute(
        "SELECT message_id, seat_id, read_at FROM board_read "
        f"WHERE project_id = ? AND message_id IN ({marks}) "
        "ORDER BY message_id, read_at",
        (project_id, *message_ids),
    ).fetchall()
    return [(int(row[0]), int(row[1]), str(row[2])) for row in rows]


def set_text(
    conn: sqlite3.Connection, project_id: int, message_id: int, field: str, text: str
) -> None:
    """
    Overwrite a message's title or body.

    Args:
        - conn (sqlite3.Connection): connection inside a write transaction.
        - project_id (int): the project.
        - message_id (int): the message.
        - field (str): "title" or "body".
        - text (str): the new text.

    Raises:
        - ValueError: field is neither title nor body.
    """
    # The column name cannot be a bound parameter; it comes from this
    # fixed pair, never from input.
    if field not in ("title", "body"):
        raise ValueError(f"not a message text field: {field}")
    conn.execute(
        f"UPDATE board_message SET {field} = ? WHERE project_id = ? AND id = ?",
        (text, project_id, message_id),
    )
