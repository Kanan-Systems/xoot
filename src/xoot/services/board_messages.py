"""
Posting, reading and acknowledging board messages.

Reading is pull-only: nothing is pushed into a conversation. A seat lists
what it has not read (titles only), opens one message when it needs the
body, which marks it read, and acknowledges the rest without opening them.
"""

import sqlite3
from datetime import UTC, datetime

from xoot.exceptions.board_error import BoardError
from xoot.models.board.board_message import BoardMessage
from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.message_request import MessageRequest
from xoot.repositories.board import message_db, seat_db
from xoot.services.board_seats import require_seat
from xoot.services.id_checks import check_id
from xoot.store.store import Store

UNREAD_MAX = 50


def post(
    store: Store, project_id: int, session: str, request: MessageRequest
) -> BoardMessage:
    """
    Send a message from the session's seat.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - session (str): the session holding a seat.
        - request (MessageRequest): addressee, reply, title and body.

    Returns:
        - message (BoardMessage): the stored message.

    Raises:
        - BoardError: no seat for the session, no seat with the label, a
          message to itself, or a reply to a message it cannot see.
        - InvalidIdError: an id is not an int id.
    """
    check_id("project_id", project_id)
    if request.reply_to_id is not None:
        check_id("reply_to_id", request.reply_to_id)
    now = datetime.now(UTC)
    with store.write() as conn:
        sender = require_seat(conn, project_id, session)
        reply = None
        if request.reply_to_id is not None:
            reply = _visible(conn, sender, request.reply_to_id)
        return message_db.insert(
            conn,
            sender=sender,
            to_seat_id=_addressee(conn, sender, request.to_label, reply),
            reply_to_id=request.reply_to_id,
            title=request.title,
            body=request.body,
            now=now,
        )


def open_message(
    store: Store, project_id: int, session: str, message_id: int
) -> BoardMessage:
    """
    Return one message in full and mark it read.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - session (str): the session holding a seat.
        - message_id (int): the message.

    Returns:
        - message (BoardMessage): the message.

    Raises:
        - BoardError: no seat for the session, or the message is not one the
          seat can see.
        - InvalidIdError: an id is not an int id.
    """
    check_id("project_id", project_id)
    check_id("message_id", message_id)
    now = datetime.now(UTC)
    with store.write() as conn:
        seat = require_seat(conn, project_id, session)
        message = _visible(conn, seat, message_id)
        message_db.mark_read(conn, seat, [message.id], now)
        return message


def ack(store: Store, project_id: int, session: str, message_ids: list[int]) -> int:
    """
    Mark messages read without opening them.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - session (str): the session holding a seat.
        - message_ids (list[int]): messages the seat can see.

    Returns:
        - count (int): how many distinct messages were named.

    Raises:
        - BoardError: no seat for the session, or a message it cannot see;
          then nothing is marked.
        - InvalidIdError: an id is not an int id.
    """
    check_id("project_id", project_id)
    for message_id in message_ids:
        check_id("message_id", message_id)
    distinct = sorted(set(message_ids))
    now = datetime.now(UTC)
    with store.write() as conn:
        seat = require_seat(conn, project_id, session)
        for message_id in distinct:
            _visible(conn, seat, message_id)
        message_db.mark_read(conn, seat, distinct, now)
    return len(distinct)


def unread_summary(
    conn: sqlite3.Connection, seat: BoardSeat
) -> list[tuple[BoardSeat, int]]:
    """
    Count a seat's unread messages per sending seat.

    Args:
        - conn (sqlite3.Connection): open connection.
        - seat (BoardSeat): the reader.

    Returns:
        - counts (list[tuple[BoardSeat, int]]): each sender (left or not)
          and how many of its messages are unread.
    """
    counts = []
    for sender_id, count in message_db.unread_by_sender(conn, seat):
        sender = seat_db.get(conn, sender_id)
        if sender is not None:
            counts.append((sender, count))
    return counts


def _visible(
    conn: sqlite3.Connection, seat: BoardSeat, message_id: int
) -> BoardMessage:
    message = message_db.get(conn, seat.project_id, message_id)
    if message is None or not message_db.can_see(conn, seat, message_id):
        raise BoardError(f"message {message_id} is not on this seat's board")
    return message


def _addressee(
    conn: sqlite3.Connection,
    sender: BoardSeat,
    to_label: str | None,
    reply: BoardMessage | None,
) -> int | None:
    if to_label is not None:
        seat = seat_db.by_label(conn, sender.project_id, to_label)
        if seat is None:
            raise BoardError(f"no seat is labelled {to_label}")
        if seat.id == sender.id:
            raise BoardError("a seat cannot send a message to itself")
        return seat.id
    if reply is None:
        return None
    if reply.from_seat_id == sender.id:
        # Following up on its own message: same addressee as before.
        return reply.to_seat_id
    original = seat_db.get(conn, reply.from_seat_id)
    if original is None or original.left_at is not None:
        raise BoardError(
            f"the seat that sent message {reply.id} has left; name a seat to send to"
        )
    return original.id
