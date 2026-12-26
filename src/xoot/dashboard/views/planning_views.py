"""
The Lanes and Timeline tabs: what each lane is on, every dated item, and
the writes the user makes there. Each write answers with the whole view.
"""

import sqlite3

from xoot.dashboard.requests.lane_update_request import LaneUpdateRequest
from xoot.dashboard.requests.time_goal_request import TimeGoalRequest
from xoot.dashboard.schemas.lanes_view import LaneSeatView, LanesView, LaneView
from xoot.dashboard.views.lookup import item_of, project_of
from xoot.dashboard.views.write_views import Work
from xoot.models.board.board_seat import BoardSeat
from xoot.models.event.write_context import WriteContext
from xoot.models.fields import format_timestamp
from xoot.models.item.item import Item
from xoot.models.planning.lane_change import LaneChange
from xoot.models.planning.lane_position import LanePosition
from xoot.models.project.project import Project
from xoot.repositories.board import message_db, seat_db
from xoot.server.key_book import KeyBook
from xoot.server.planning_render import progress_text, timetable_output
from xoot.server.render import item_summary
from xoot.server.schemas.timetable_output import TimetableOutput
from xoot.services.backlog_reads import backlog_items
from xoot.services.lane_reads import lane_for_seat, lane_positions
from xoot.services.lane_service import set_lane
from xoot.services.lookups import active_workflow
from xoot.services.timetable_service import (
    child_progress,
    clear_time_goal,
    set_time_goal,
)
from xoot.store.store import Store


def lanes_view(conn: sqlite3.Connection, prefix: str) -> LanesView:
    """
    Show a project's lanes.

    Args:
        - conn (sqlite3.Connection): a connection inside a read transaction.
        - prefix (str): the project prefix from the path.

    Returns:
        - view (LanesView): every lane, with its seats and their unread.

    Raises:
        - ApiError: 404, no such project.
    """
    project = project_of(conn, prefix)
    positions = lane_positions(conn, project.id)
    if not positions:
        return LanesView(project=project.key_prefix, lanes=[])
    seats: dict[int, list[BoardSeat]] = {}
    for seat in seat_db.active(conn, project.id):
        position = lane_for_seat(positions, seat.label)
        if position is not None:
            seats.setdefault(position.lane.id, []).append(seat)
    backlog = backlog_items(conn, project.id)
    return LanesView(
        project=project.key_prefix,
        lanes=[
            _lane(conn, project, position, seats.get(position.lane.id, []), backlog)
            for position in positions
        ],
    )


def timetable_view(conn: sqlite3.Connection, prefix: str) -> TimetableOutput:
    """
    Show a project's timetable, closed items included.

    Args:
        - conn (sqlite3.Connection): a connection inside a read transaction.
        - prefix (str): the project prefix from the path.

    Returns:
        - view (TimetableOutput): every dated item, earliest due date first.

    Raises:
        - ApiError: 404, no such project.
    """
    return timetable_output(conn, project_of(conn, prefix), include_closed=True)


def update_lane_work(
    prefix: str, label: str, request: LaneUpdateRequest, ctx: WriteContext
) -> Work[LanesView]:
    """
    Pause or resume a lane, or replace its queue (lane_service.set_lane).

    Args:
        - prefix (str): the project prefix from the path.
        - label (str): the lane's label from the path.
        - request (LaneUpdateRequest): the change, and the lane as seen.
        - ctx (WriteContext): the dashboard user.

    Returns:
        - work (Work[LanesView]): changes the lane, then shows them all.
    """

    def work(store: Store) -> LanesView:
        with store.read() as conn:
            project = project_of(conn, prefix)
            queue = None
            if request.queue is not None:
                queue = tuple(item_of(conn, project, key).id for key in request.queue)
        change = LaneChange(label=label, enabled=request.enabled, queue=queue)
        set_lane(store, project.id, change, ctx.actor, seen=request.seen)
        with store.read() as conn:
            return lanes_view(conn, prefix)

    return work


def time_goal_work(
    prefix: str, key: str, request: TimeGoalRequest
) -> Work[TimetableOutput]:
    """
    Set, move or clear an item's dates.

    Args:
        - prefix (str): the project prefix from the path.
        - key (str): the item key from the path.
        - request (TimeGoalRequest): both dates as they should be.

    Returns:
        - work (Work[TimetableOutput]): stores them, then shows the timetable.
    """

    def work(store: Store) -> TimetableOutput:
        with store.read() as conn:
            item_id = item_of(conn, project_of(conn, prefix), key).id
        if request.due is None:
            clear_time_goal(store, item_id)
        else:
            set_time_goal(
                store,
                item_id,
                request.due,
                request.start,
                keep_start=False,
                undo=request.undo,
            )
        with store.read() as conn:
            return timetable_view(conn, prefix)

    return work


def _lane(
    conn: sqlite3.Connection,
    project: Project,
    position: LanePosition,
    seats: list[BoardSeat],
    backlog: list[Item],
) -> LaneView:
    book = KeyBook(conn)
    lane = position.lane
    progress = None
    open_backlog = 0
    if position.steps:
        now = position.steps[0]
        definition = active_workflow(conn, project).definition
        progress = progress_text(*child_progress(conn, definition, now))
        open_backlog = sum(item.parent_id == now.id for item in backlog)
    return LaneView(
        label=lane.label,
        enabled=lane.enabled,
        repos=lane.repos,
        note=lane.note,
        updated_at=format_timestamp(lane.updated_at),
        steps=[item_summary(book, item) for item in position.steps],
        queue=[item_summary(book, item) for item in position.queue],
        progress=progress,
        open_backlog=open_backlog,
        seats=[
            LaneSeatView(
                label=seat.label,
                unread=sum(n for _, n in message_db.unread_by_sender(conn, seat)),
            )
            for seat in seats
        ],
    )
