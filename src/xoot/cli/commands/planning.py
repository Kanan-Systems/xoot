"""`xoot lane`, `xoot timetable` and `xoot due`: lanes and time goals."""

import argparse

from xoot.cli import exit_codes
from xoot.cli.commands.common import USER, project_of
from xoot.cli.console import Console
from xoot.cli.render.planning import render_lanes, render_timetable
from xoot.models.planning.lane_change import LaneChange
from xoot.server.planning_render import lanes_output, timetable_output
from xoot.services.key_resolver import item_by_key
from xoot.services.lane_service import remove_lane, set_lane
from xoot.services.project_scope import unqualified
from xoot.services.timetable_service import clear_time_goal, set_time_goal
from xoot.store.store import Store


def run_lane_list(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Print the project's lanes and what each one is on now.

    Args:
        - args (argparse.Namespace): --project.
        - store (Store): the database.
        - console (Console): output.

    Returns:
        - code (int): OK.

    Raises:
        - ProjectResolutionError: no project matched.
    """
    project, _ = project_of(args, store)
    with store.read() as conn:
        console.result(lanes_output(conn, project), render_lanes)
    return exit_codes.OK


def run_lane_set(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Create or change a lane, then print the lanes.

    Args:
        - args (argparse.Namespace): the label, --queue, --repos, --note,
          --on or --off, and --project.
        - store (Store): the database.
        - console (Console): output.

    Returns:
        - code (int): OK.

    Raises:
        - ProjectResolutionError: no project matched.
        - NotFoundError: a queued key names no item.
        - PlanningError: an item is queued twice, here or in another lane.
        - QualifierError: the keys name another project than --project.
        - pydantic.ValidationError: a value breaks the lane's limits.
    """
    project, _ = project_of(args, store, args.queue or ())
    queue = None
    if args.queue is not None:
        with store.read() as conn:
            queue = tuple(
                item_by_key(conn, project.id, unqualified(key)).id for key in args.queue
            )
    change = LaneChange(
        label=args.label,
        enabled=args.enabled,
        repos=args.repos,
        note=args.note,
        queue=queue,
    )
    set_lane(store, project.id, change, USER)
    with store.read() as conn:
        console.result(lanes_output(conn, project), render_lanes)
    return exit_codes.OK


def run_lane_remove(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Remove a lane after confirmation, then print the ones left.

    Args:
        - args (argparse.Namespace): the label, --project and --yes.
        - store (Store): the database.
        - console (Console): output and the confirmation prompt.

    Returns:
        - code (int): OK.

    Raises:
        - ProjectResolutionError: no project matched.
        - NotFoundError: no such lane.
        - ConfirmationError: the removal was not confirmed.
    """
    project, _ = project_of(args, store)
    # A label that is no slug names no lane; refuse it before echoing it.
    label = LaneChange(label=args.label).label
    console.confirm(
        [
            f"remove lane {label} of project {project.key_prefix}",
            "its queue, repos and note are deleted; the queued items stay",
        ],
        args.yes,
    )
    remove_lane(store, project.id, label, USER)
    with store.read() as conn:
        console.result(lanes_output(conn, project), render_lanes)
    return exit_codes.OK


def run_timetable(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Print the project's items with a due date.

    Args:
        - args (argparse.Namespace): --all and --project.
        - store (Store): the database.
        - console (Console): output.

    Returns:
        - code (int): OK.

    Raises:
        - ProjectResolutionError: no project matched.
    """
    project, _ = project_of(args, store)
    with store.read() as conn:
        console.result(timetable_output(conn, project, args.all), render_timetable)
    return exit_codes.OK


def run_due(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Set, move or clear an item's due date, then print the timetable.

    Args:
        - args (argparse.Namespace): the key, the date or --clear, --start
          and --project.
        - store (Store): the database.
        - console (Console): output.

    Returns:
        - code (int): OK.

    Raises:
        - ProjectResolutionError: no project matched.
        - NotFoundError: the key names no item.
        - PlanningError: the start is after the due date.
        - QualifierError: the key names another project than --project.
    """
    project, _ = project_of(args, store, [args.key])
    with store.read() as conn:
        item_id = item_by_key(conn, project.id, unqualified(args.key)).id
    if args.clear:
        clear_time_goal(store, item_id)
    else:
        set_time_goal(store, item_id, args.date, args.start)
    with store.read() as conn:
        console.result(timetable_output(conn, project), render_timetable)
    return exit_codes.OK
