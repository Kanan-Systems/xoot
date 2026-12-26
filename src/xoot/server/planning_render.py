"""Rendering lanes and the timetable for the tools and the CLI."""

import sqlite3
from datetime import date

from xoot.models.item.item import Item
from xoot.models.planning.time_row import TimeRow
from xoot.models.project.project import Project
from xoot.server.schemas.lane_entry import LaneEntry, LaneStep
from xoot.server.schemas.lanes_output import LanesOutput
from xoot.server.schemas.time_entry import TimeEntry
from xoot.server.schemas.timetable_output import TimetableOutput
from xoot.services.lane_reads import lane_positions
from xoot.services.timetable_service import timetable


def lane_entries(conn: sqlite3.Connection, project_id: int) -> list[LaneEntry]:
    """
    Render every lane of a project.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.

    Returns:
        - entries (list[LaneEntry]): the lanes by label.
    """
    return [
        LaneEntry(
            label=position.lane.label,
            enabled=position.lane.enabled,
            now=_step(position.steps[0]) if position.steps else None,
            following=_step(position.steps[1]) if len(position.steps) > 1 else None,
            queue=[_step(item) for item in position.queue],
            repos=position.lane.repos,
            note=position.lane.note,
        )
        for position in lane_positions(conn, project_id)
    ]


def lanes_output(conn: sqlite3.Connection, project: Project) -> LanesOutput:
    """
    Build the lane list of a project.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project (Project): the project.

    Returns:
        - output (LanesOutput): the lanes.
    """
    return LanesOutput(project=project.key_prefix, lanes=lane_entries(conn, project.id))


def time_entries(
    conn: sqlite3.Connection, project_id: int, today: date, include_closed: bool = False
) -> list[TimeEntry]:
    """
    Render a project's timetable rows.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.
        - today (date): the user's calendar day.
        - include_closed (bool): also list done and dropped items.

    Returns:
        - entries (list[TimeEntry]): the rows, earliest due date first.
    """
    return [
        _time_entry(row, today)
        for row in timetable(conn, project_id, today, include_closed)
    ]


def timetable_output(
    conn: sqlite3.Connection, project: Project, include_closed: bool = False
) -> TimetableOutput:
    """
    Build a project's timetable as of today.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project (Project): the project.
        - include_closed (bool): also list done and dropped items.

    Returns:
        - output (TimetableOutput): the timetable.
    """
    today = date.today()
    return TimetableOutput(
        project=project.key_prefix,
        today=today,
        entries=time_entries(conn, project.id, today, include_closed),
    )


def progress_text(done: int, total: int) -> str | None:
    """
    Word an item's progress over its children.

    Args:
        - done (int): how many are done.
        - total (int): of how many.

    Returns:
        - text (str | None): "2 of 5 done", or None without children.
    """
    return f"{done} of {total} done" if total else None


def _step(item: Item) -> LaneStep:
    return LaneStep(key=item.key, title=item.title, state=item.state)


def _time_entry(row: TimeRow, today: date) -> TimeEntry:
    return TimeEntry(
        key=row.item.key,
        kind=row.item.kind,
        title=row.item.title,
        state=row.item.state,
        status=row.status,
        start=row.goal.start_on,
        due=row.goal.due_on,
        days_left=None if row.done_on else (row.goal.due_on - today).days,
        first_due=row.goal.first_due_on,
        moves=row.goal.moves,
        done_on=row.done_on,
        progress=progress_text(row.children_done, row.children_total),
        later_than=row.later_than,
    )
