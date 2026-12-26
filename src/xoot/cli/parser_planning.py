"""The `xoot lane`, `xoot timetable` and `xoot due` subcommands."""

import argparse
from datetime import date

from xoot.cli.commands import planning
from xoot.cli.parser_options import confirm, select


def add_planning(
    commands: argparse._SubParsersAction, common: argparse.ArgumentParser
) -> None:
    """
    Add the lane and time goal commands.

    Args:
        - commands (argparse._SubParsersAction): the top-level subparsers.
        - common (argparse.ArgumentParser): the shared --db/--json parent.
    """
    _lane(commands, common)
    timetable = commands.add_parser(
        "timetable", parents=[common], help="list the items with a due date"
    )
    timetable.add_argument(
        "--all", action="store_true", help="include done and dropped items"
    )
    select(timetable)
    timetable.set_defaults(handler=planning.run_timetable)
    due = commands.add_parser(
        "due",
        parents=[common],
        help="set, move or clear an item's due date",
        description=(
            "Give an item a due date, or move it. The first date is kept, and "
            "every later change is counted."
        ),
    )
    due.add_argument("key", metavar="KEY", help="an item key (or <prefix>:<key>)")
    when = due.add_mutually_exclusive_group(required=True)
    when.add_argument(
        "date", nargs="?", type=_date, metavar="DATE", help="due date, YYYY-MM-DD"
    )
    when.add_argument(
        "--clear", action="store_true", help="take the item off the timetable"
    )
    due.add_argument(
        "--start",
        type=_date,
        metavar="DATE",
        help="start date, YYYY-MM-DD (default: keep the stored one)",
    )
    select(due)
    due.set_defaults(handler=planning.run_due)


def _lane(
    commands: argparse._SubParsersAction, common: argparse.ArgumentParser
) -> None:
    group = commands.add_parser(
        "lane", help="list, set and remove lanes: standing streams of work"
    )
    actions = group.add_subparsers(dest="action", required=True, metavar="ACTION")
    listing = actions.add_parser(
        "list", parents=[common], help="show each lane and what it is on now"
    )
    select(listing)
    listing.set_defaults(handler=planning.run_lane_list)
    changed = actions.add_parser(
        "set",
        parents=[common],
        help="create or change a lane",
        description=(
            "Create the lane LABEL or change it; options left out keep their "
            "stored value. The lane works on the first open item of its queue "
            "and moves on by itself when that item closes. A goal in the queue "
            "stands for its open batches, in order."
        ),
    )
    changed.add_argument(
        "label", metavar="LABEL", help="the board label its sessions use, e.g. lane1"
    )
    changed.add_argument(
        "--queue",
        nargs="*",
        metavar="KEY",
        help="replace the queue with these item keys, in order; none empties it",
    )
    changed.add_argument("--repos", metavar="TEXT", help="where the lane works")
    changed.add_argument("--note", metavar="TEXT", help="what always holds for it")
    switch = changed.add_mutually_exclusive_group()
    switch.add_argument(
        "--on", dest="enabled", action="store_true", default=None, help="enable it"
    )
    switch.add_argument(
        "--off", dest="enabled", action="store_false", default=None, help="pause it"
    )
    select(changed)
    changed.set_defaults(handler=planning.run_lane_set)
    removed = actions.add_parser("remove", parents=[common], help="remove a lane")
    removed.add_argument("label", metavar="LABEL", help="the lane")
    select(removed)
    confirm(removed)
    removed.set_defaults(handler=planning.run_lane_remove)


def _date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a date, YYYY-MM-DD") from exc
