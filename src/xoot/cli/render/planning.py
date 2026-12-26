"""The text form of `xoot lane` and `xoot timetable`."""

from xoot.cli.render.text import clean, table
from xoot.server.schemas.lane_entry import LaneEntry, LaneStep
from xoot.server.schemas.lanes_output import LanesOutput
from xoot.server.schemas.time_entry import TimeEntry
from xoot.server.schemas.timetable_output import TimetableOutput


def render_lanes(output: LanesOutput) -> str:
    """
    Render each lane as a short block.

    Args:
        - output (LanesOutput): the lanes.

    Returns:
        - text (str): the blocks, or "(no lanes)".
    """
    if not output.lanes:
        return "(no lanes)"
    return "\n\n".join(_lane(lane) for lane in output.lanes)


def lane_rows(lanes: list[LaneEntry]) -> str:
    """
    Render lanes as a table, one line each, for the brief.

    Args:
        - lanes (list[LaneEntry]): the lanes.

    Returns:
        - text (str): the table.
    """
    rows = [
        (
            lane.label,
            "on" if lane.enabled else "off",
            lane.now.key if lane.now else "(queue used up)",
            lane.following.key if lane.following else "-",
        )
        for lane in lanes
    ]
    return table(("lane", "", "now", "then"), rows)


def render_timetable(output: TimetableOutput) -> str:
    """
    Render the timetable as a table under today's date.

    Args:
        - output (TimetableOutput): the timetable.

    Returns:
        - text (str): the table, or "(no due dates)".
    """
    if not output.entries:
        return "(no due dates)"
    return f"today: {output.today}\n{time_rows(output.entries)}"


def time_rows(entries: list[TimeEntry]) -> str:
    """
    Render timetable entries as a table.

    Args:
        - entries (list[TimeEntry]): the entries.

    Returns:
        - text (str): the table.
    """
    rows = [
        (
            str(entry.due),
            entry.status,
            _when(entry),
            entry.key,
            entry.progress or "-",
            clean(entry.title) + _remarks(entry),
        )
        for entry in entries
    ]
    return table(("due", "status", "when", "key", "progress", "title"), rows)


def _lane(lane: LaneEntry) -> str:
    lines = [
        f"{lane.label} ({'on' if lane.enabled else 'off'})",
        f"  now:   {_step(lane.now) if lane.now else '(queue used up)'}",
    ]
    if lane.following:
        lines.append(f"  then:  {_step(lane.following)}")
    lines.append(f"  queue: {', '.join(step.key for step in lane.queue) or '-'}")
    if lane.repos:
        lines.append(f"  repos: {clean(lane.repos)}")
    if lane.note:
        lines.append(f"  note:  {clean(lane.note)}")
    return "\n".join(lines)


def _step(step: LaneStep) -> str:
    return f"{step.key}  {clean(step.title)}"


def _when(entry: TimeEntry) -> str:
    if entry.days_left is None:
        return f"closed {entry.done_on}"
    if entry.days_left < 0:
        return f"{-entry.days_left}d over"
    return "today" if entry.days_left == 0 else f"{entry.days_left}d left"


def _remarks(entry: TimeEntry) -> str:
    remarks = []
    if entry.start is not None:
        remarks.append(f"starts {entry.start}")
    if entry.moves:
        times = "once" if entry.moves == 1 else f"{entry.moves} times"
        remarks.append(f"moved {times}, first {entry.first_due}")
    if entry.later_than is not None:
        remarks.append(f"due after {entry.later_than}")
    return f"  [{'; '.join(remarks)}]" if remarks else ""
