"""
Building BoardOutput: stored ids become goal keys and seat labels.

Every board tool answers with the same picture (who sits on which goal, how
the goals relate, what the caller has not read), so a conversation never
needs a second call to see where it stands.
"""

import sqlite3

from xoot.models.board.board_message import BoardMessage
from xoot.models.board.board_seat import BoardSeat
from xoot.models.fields import format_timestamp
from xoot.models.project.project import Project
from xoot.repositories.board import message_db, relation_db, seat_db
from xoot.repositories.item import item_db
from xoot.server.schemas.board_entries import MessageEntry, RelationEntry, SeatEntry
from xoot.server.schemas.board_output import BoardOutput
from xoot.services.board_messages import UNREAD_MAX

EVERY_SEAT = "all"


class BoardBook:
    """Goal keys and titles, and seat labels, looked up once per call."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """
        Bind the lookups to a connection.

        Args:
            - conn (sqlite3.Connection): a connection inside a transaction.
        """
        self.conn = conn
        self._goals: dict[int, tuple[str, str]] = {}
        self._labels: dict[int, str] = {}

    def goal(self, item_id: int) -> tuple[str, str]:
        """
        Return a goal's key and title.

        Args:
            - item_id (int): the goal's id.

        Returns:
            - goal (tuple[str, str]): key and title; "?" for a missing row.
        """
        if item_id not in self._goals:
            item = item_db.get(self.conn, item_id)
            self._goals[item_id] = (
                ("?", "?") if item is None else (item.key, item.title)
            )
        return self._goals[item_id]

    def label(self, seat_id: int | None) -> str:
        """
        Return a seat's label, left seats included.

        Args:
            - seat_id (int | None): the seat, or None for every seat.

        Returns:
            - label (str): the label, or "all" for None.
        """
        if seat_id is None:
            return EVERY_SEAT
        if seat_id not in self._labels:
            seat = seat_db.get(self.conn, seat_id)
            self._labels[seat_id] = "?" if seat is None else seat.label
        return self._labels[seat_id]


def seat_entry(book: BoardBook, seat: BoardSeat, you: BoardSeat | None) -> SeatEntry:
    """
    Describe a seat.

    Args:
        - book (BoardBook): the lookups.
        - seat (BoardSeat): the seat.
        - you (BoardSeat | None): the caller's seat, to mark it.

    Returns:
        - entry (SeatEntry): the seat by label and goal key.
    """
    key, title = book.goal(seat.goal_item_id)
    return SeatEntry(
        label=seat.label,
        goal=key,
        goal_title=title,
        client=str(seat.client),
        since=format_timestamp(seat.created_at),
        you=you is not None and you.id == seat.id,
    )


def message_entry(
    book: BoardBook, message: BoardMessage, with_body: bool = False
) -> MessageEntry:
    """
    Describe a message.

    Args:
        - book (BoardBook): the lookups.
        - message (BoardMessage): the message.
        - with_body (bool): include the body.

    Returns:
        - entry (MessageEntry): the message by id and labels.
    """
    return MessageEntry(
        id=message.id,
        sender=book.label(message.from_seat_id),
        to=book.label(message.to_seat_id),
        reply_to=message.reply_to_id,
        title=message.title,
        sent_at=format_timestamp(message.created_at),
        body=message.body if with_body else None,
    )


def board_output(  # pylint: disable=too-many-arguments
    conn: sqlite3.Connection,
    project: Project,
    session: str,
    *,
    message: BoardMessage | None = None,
    acknowledged: int | None = None,
    took_over: bool = False,
    left: str | None = None,
) -> BoardOutput:
    """
    Build the board as the session's seat sees it.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project (Project): the project.
        - session (str): the caller's session.
        - message (BoardMessage | None): a message to show in full.
        - acknowledged (int | None): how many messages board_ack marked.
        - took_over (bool): the label was taken from another session.
        - left (str | None): the label this session gave up.

    Returns:
        - output (BoardOutput): seats, relations and the caller's unread.
    """
    book = BoardBook(conn)
    you = seat_db.by_session(conn, project.id, session)
    seats = seat_db.active(conn, project.id)
    unread = [] if you is None else message_db.unread(conn, you, UNREAD_MAX + 1)
    return BoardOutput(
        project=project.key_prefix,
        board_token=session,
        seat=None if you is None else seat_entry(book, you, you),
        seats=[seat_entry(book, seat, you) for seat in seats],
        relations=[
            RelationEntry(
                from_goal=book.goal(r.from_item_id)[0],
                to_goal=book.goal(r.to_item_id)[0],
                kind=r.kind,
                reason=r.reason,
                by=book.label(r.seat_id),
            )
            for r in relation_db.of_project(conn, project.id)
        ],
        unread=[message_entry(book, m) for m in unread[:UNREAD_MAX]],
        unread_truncated=len(unread) > UNREAD_MAX,
        message=None if message is None else message_entry(book, message, True),
        acknowledged=acknowledged,
        took_over=took_over,
        left=left,
    )
