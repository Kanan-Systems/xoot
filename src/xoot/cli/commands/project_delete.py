"""`xoot project delete`: remove a project and everything it holds."""

import argparse

from xoot.cli import exit_codes
from xoot.cli.commands.common import USER, project_of
from xoot.cli.console import Console
from xoot.cli.render.projects import render_deletion
from xoot.services.project_delete import count_rows, delete_project
from xoot.store.backup import delete_backup_path
from xoot.store.store import Store

PURGE_HINT = (
    "the delete is committed, but another client kept the WAL from being "
    "truncated, so old rows may remain on disk; close clients such as "
    "xoot-mcp and run `xoot db vacuum`"
)


def run_delete(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Delete the named project, after the user types its key prefix.

    The project is named explicitly, never taken from the working
    directory. The prompt shows the prefix, the name and how many rows of
    each kind go, never an item's or decision's text.

    Args:
        - args (argparse.Namespace): the project, --no-backup and --yes.
        - store (Store): the database.
        - console (Console): output and the confirmation prompt.

    Returns:
        - code (int): OK, or UNAVAILABLE when the purge did not complete.

    Raises:
        - ProjectResolutionError: no project matched.
        - ConfirmationError: the delete was not confirmed.
        - OSError: the backup could not be written; nothing was deleted.
    """
    project, _ = project_of(args, store)
    counts = count_rows(store, project.id)
    backup = (
        "no backup is taken (--no-backup)"
        if args.no_backup
        else f"a copy is kept at {delete_backup_path(store.path, project.key_prefix)}"
    )
    console.confirm_typed(
        [
            f"delete project {project.key_prefix} ({project.name!r}): "
            f"{counts.items} items, {counts.decisions} decisions, "
            f"{counts.events} history events, {counts.aliases} aliases, "
            f"{counts.paths} paths, {counts.board_seats} board seats, "
            f"{counts.board_messages} board messages",
            "this cannot be undone",
            backup,
        ],
        project.key_prefix,
        args.yes,
    )
    result = delete_project(store, project.id, USER, backup=not args.no_backup)
    console.result(result, render_deletion)
    if not result.purged:
        console.warn(PURGE_HINT)
        return exit_codes.UNAVAILABLE
    return exit_codes.OK
