"""
Taking and leaving seats on the shared board, and relating goals.

A label is a role ("backend"), not one conversation: a session that asks
for a seated label takes it over, so the role's unread messages reach
whichever conversation now plays it. A session holds one seat at a time, so
switching labels leaves the old one. The board writes no events; it is
coordination between conversations, not the project's history.
"""

import hashlib
import sqlite3
from datetime import UTC, datetime

from xoot.exceptions.board_error import BoardError
from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.seat_changed_error import SeatChangedError
from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.goal_relation import GoalRelation
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.seat_request import SeatRequest
from xoot.models.board.seat_result import SeatResult
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.repositories.board import relation_db, seat_db
from xoot.services.id_checks import check_id
from xoot.services.lookups import require_item, require_project
from xoot.store.store import Store

# Sending to "all" addresses every seat, so no seat may be called that.
EVERYONE = "all"
HOLDER_LENGTH = 12


def join(store: Store, project_id: int, request: SeatRequest) -> SeatResult:
    """
    Seat a session on a goal under a label, and record its goal relations.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - request (SeatRequest): goal, label, session, client and relations.

    Returns:
        - result (SeatResult): the seat, whether the label was taken over,
          the session's earlier seat it left, and the relations recorded.

    Raises:
        - BoardError: the label is reserved, or a goal is not a goal.
        - InvalidIdError: an id is not an int id.
        - NotFoundError: the project or a goal does not exist.
        - CrossProjectError: a goal is in another project.
    """
    check_id("project_id", project_id)
    check_id("goal_id", request.goal_id)
    for draft in request.relations:
        check_id("to_item_id", draft.to_item_id)
    if request.label == EVERYONE:
        raise BoardError(f"the label {EVERYONE} is reserved for messages to every seat")
    now = datetime.now(UTC)
    with store.write() as conn:
        require_project(conn, project_id)
        goal = require_goal(conn, project_id, request.goal_id)
        seat, took_over, left = _seat(conn, project_id, goal, request, now)
        relations = tuple(
            _relate(conn, seat, goal, draft, now) for draft in request.relations
        )
    return SeatResult(seat=seat, took_over=took_over, left=left, relations=relations)


def leave(store: Store, project_id: int, session: str) -> BoardSeat:
    """
    Free the session's seat; its messages and reads are kept.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - session (str): the session holding a seat.

    Returns:
        - seat (BoardSeat): the seat as left.

    Raises:
        - BoardError: the session holds no seat.
        - InvalidIdError: project_id is not an int id.
    """
    check_id("project_id", project_id)
    now = datetime.now(UTC)
    with store.write() as conn:
        seat = require_seat(conn, project_id, session)
        return seat_db.leave(conn, seat.id, now)


def holder_of(session: str) -> str:
    """
    Fingerprint the session holding a seat, without revealing it.

    The dashboard shows and sends this back when freeing a seat, so a seat
    another conversation has taken over since the page loaded is refused.

    Args:
        - session (str): the session token.

    Returns:
        - holder (str): HOLDER_LENGTH lowercase hex digits.
    """
    return hashlib.sha256(session.encode()).hexdigest()[:HOLDER_LENGTH]


def free(store: Store, project_id: int, seat_id: int, holder: str) -> BoardSeat:
    """
    Free a seat on the user's behalf, as board_leave would for its session.

    For seats left behind by conversations that ended without leaving.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - seat_id (int): the seat.
        - holder (str): holder_of the session the caller saw on the seat.

    Returns:
        - seat (BoardSeat): the seat as left.

    Raises:
        - NotFoundError: no such seat in the project.
        - SeatChangedError: the seat has left, or another session holds it now.
        - InvalidIdError: an id is not an int id.
    """
    check_id("project_id", project_id)
    check_id("seat_id", seat_id)
    now = datetime.now(UTC)
    with store.write() as conn:
        seat = seat_db.get(conn, seat_id)
        if seat is None or seat.project_id != project_id:
            raise NotFoundError("board seat", seat_id)
        if seat.left_at is not None:
            raise SeatChangedError(f"seat {seat.label} has already left")
        if holder_of(seat.session) != holder:
            raise SeatChangedError(
                f"seat {seat.label} is now held by another conversation; reload"
            )
        return seat_db.leave(conn, seat.id, now)


def require_seat(conn: sqlite3.Connection, project_id: int, session: str) -> BoardSeat:
    """
    Fetch the session's active seat or refuse.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - session (str): the session token.

    Returns:
        - seat (BoardSeat): the seat.

    Raises:
        - BoardError: the session holds no seat in the project.
    """
    seat = seat_db.by_session(conn, project_id, session)
    if seat is None:
        raise BoardError("this session holds no seat; call board_join first")
    return seat


def require_goal(conn: sqlite3.Connection, project_id: int, item_id: int) -> Item:
    """
    Fetch an item of the project that must be a goal.

    Args:
        - conn (sqlite3.Connection): open connection.
        - project_id (int): the project.
        - item_id (int): the item.

    Returns:
        - goal (Item): the goal.

    Raises:
        - BoardError: the item is not a goal.
        - NotFoundError: no such item.
        - CrossProjectError: the item is in another project.
    """
    item = require_item(conn, item_id, project_id)
    if item.kind is not ItemKind.GOAL:
        raise BoardError(f"{item.key} is not a goal; seats and relations are per goal")
    return item


def _seat(
    conn: sqlite3.Connection,
    project_id: int,
    goal: Item,
    request: SeatRequest,
    now: datetime,
) -> tuple[BoardSeat, bool, BoardSeat | None]:
    mine = seat_db.by_session(conn, project_id, request.session)
    held = seat_db.by_label(conn, project_id, request.label)
    left = None
    if held is not None and mine is not None and held.id != mine.id:
        # Leave first: the session can then move to the held seat without
        # two active seats sharing it.
        left = seat_db.leave(conn, mine.id, now)
    target = held if held is not None else mine
    if target is None:
        seat = seat_db.insert(
            conn,
            project_id=project_id,
            goal_item_id=goal.id,
            label=request.label,
            session=request.session,
            client=request.client,
            now=now,
        )
        return seat, False, None
    seat = seat_db.reseat(
        conn,
        target.id,
        goal_item_id=goal.id,
        label=request.label,
        session=request.session,
        client=request.client,
    )
    return seat, held is not None and held.session != request.session, left


def _relate(
    conn: sqlite3.Connection,
    seat: BoardSeat,
    goal: Item,
    draft: RelationDraft,
    now: datetime,
) -> GoalRelation:
    other = require_goal(conn, seat.project_id, draft.to_item_id)
    if other.id == goal.id:
        raise BoardError(f"{goal.key} cannot be related to itself")
    return relation_db.put(
        conn,
        project_id=seat.project_id,
        from_item_id=goal.id,
        to_item_id=other.id,
        kind=draft.kind,
        reason=draft.reason,
        seat_id=seat.id,
        now=now,
    )
