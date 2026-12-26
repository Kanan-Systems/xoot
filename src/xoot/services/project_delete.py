"""
User-only deletion of a whole project: its items, decisions, history,
aliases, paths, workflows and pending confirm tokens.

The event log and item aliases refuse deletes unless their project has a
project_purge row (migration 0004). The delete inserts that row, removes
every row of the project and then the purge row, all in one transaction,
so no other write ever sees a half-deleted project and no purge row
survives the commit. Items and decisions, and a project and its active
workflow, reference each other, so foreign keys are checked at commit
rather than per statement.

Before the delete, under the same write lock, the database is copied to
<name>.pre-delete-<prefix> unless the user skips it. Every connection runs
with secure_delete on, and a WAL checkpoint follows, so the removed text is
gone from the files, not just from the rows.
"""

import sqlite3
from pathlib import Path

from xoot.exceptions.project_delete_error import ProjectDeleteError
from xoot.models.event.actor import Actor
from xoot.models.event.actor_kind import ActorKind
from xoot.models.project.project_deletion import ProjectDeletion, ProjectRowCounts
from xoot.services.id_checks import check_id
from xoot.services.lookups import require_project
from xoot.store.backup import backup_before_delete
from xoot.store.store import Store

# ProjectRowCounts field -> table. Every table has a project_id column.
_TABLES = {
    "items": "item",
    "decisions": "decision",
    "events": "event",
    "item_aliases": "item_alias",
    "aliases": "project_alias",
    "paths": "project_path",
    "workflows": "workflow",
    "confirm_tokens": "confirm_token",
    "board_seats": "board_seat",
    "board_messages": "board_message",
    "board_reads": "board_read",
    "goal_relations": "goal_relation",
    "lanes": "lane",
    "lane_queue": "lane_queue",
    "time_goals": "time_goal",
}
# Children before parents; deferred foreign keys cover the cycles.
_DELETE_ORDER = (
    "lane_queue",
    "lane",
    "time_goal",
    "confirm_token",
    "board_read",
    "board_message",
    "goal_relation",
    "board_seat",
    "event",
    "item_alias",
    "decision",
    "item",
    "project_alias",
    "project_path",
    "workflow",
)


def count_rows(store: Store, project_id: int) -> ProjectRowCounts:
    """
    Count what deleting a project would remove.

    Args:
        - store (Store): the database.
        - project_id (int): project id.

    Returns:
        - counts (ProjectRowCounts): the project's rows, per table.

    Raises:
        - InvalidIdError: project_id is not an int id.
        - NotFoundError: no such project.
    """
    check_id("project_id", project_id)
    with store.read() as conn:
        require_project(conn, project_id)
        return _counts(conn, project_id)


def delete_project(
    store: Store, project_id: int, actor: Actor, *, backup: bool
) -> ProjectDeletion:
    """
    Delete a project and every row it holds, in one transaction.

    Args:
        - store (Store): the database.
        - project_id (int): project id.
        - actor (Actor): who deletes; must be the user.
        - backup (bool): copy the database to <name>.pre-delete-<prefix>
          first, under the write lock.

    Returns:
        - deletion (ProjectDeletion): the prefix, the rows removed, the
          backup path and whether the WAL checkpoint completed.

    Raises:
        - InvalidIdError: project_id is not an int id.
        - ProjectDeleteError: the actor is not the user.
        - NotFoundError: no such project.
        - OSError: the backup could not be written; nothing was deleted.
    """
    check_id("project_id", project_id)
    if actor.kind is not ActorKind.USER:
        raise ProjectDeleteError(
            f"only the user may delete a project, not {actor.kind}"
        )
    backup_file: str | None = None
    with store.write() as conn:
        project = require_project(conn, project_id)
        if backup:
            backup_file = str(_backup(store, project.key_prefix))
        removed = _counts(conn, project_id)
        conn.execute("PRAGMA defer_foreign_keys = ON")
        conn.execute("INSERT INTO project_purge (project_id) VALUES (?)", (project_id,))
        for table in _DELETE_ORDER:
            # Table names come from the fixed tuple above, never from input.
            conn.execute(f"DELETE FROM {table} WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM project WHERE id = ?", (project_id,))
        conn.execute("DELETE FROM project_purge WHERE project_id = ?", (project_id,))
    purged = store.checkpoint()
    return ProjectDeletion(
        key_prefix=project.key_prefix,
        removed=removed,
        backup=backup_file,
        purged=purged,
    )


def _counts(conn: sqlite3.Connection, project_id: int) -> ProjectRowCounts:
    """Count each table's rows of the project, inside the caller's transaction."""
    return ProjectRowCounts(
        **{
            field: conn.execute(
                f"SELECT count(*) FROM {table} WHERE project_id = ?", (project_id,)
            ).fetchone()[0]
            for field, table in _TABLES.items()
        }
    )


def _backup(store: Store, prefix: str) -> Path:
    """
    Copy the database through a second connection.

    The store's own connection holds the write transaction, and SQLite's
    backup cannot read from it; under WAL the second connection sees the
    last commit, which no one can change while the lock is held.
    """
    source = sqlite3.connect(store.path)
    try:
        return backup_before_delete(source, store.path, prefix)
    finally:
        source.close()
