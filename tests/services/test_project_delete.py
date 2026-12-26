"""
Deleting a project removes every row it holds, and only those; the event
log and item aliases stay undeletable otherwise.
"""

import os
import sqlite3
import stat
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from xoot.cli.commands.common import USER
from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.project_delete_error import ProjectDeleteError
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.relation_kind import RelationKind
from xoot.models.board.seat_request import SeatRequest
from xoot.models.decision.decision_create import DecisionCreate
from xoot.models.event.actor import Actor
from xoot.models.event.client import Client
from xoot.models.event.write_context import WriteContext
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.item.item_update import ItemUpdate
from xoot.models.planning.lane_change import LaneChange
from xoot.models.project.project import Project
from xoot.services.board_messages import open_message, post
from xoot.services.board_seats import join
from xoot.services.confirm_service import issue_token
from xoot.services.decision_service import create_decision
from xoot.services.item_service import update_item
from xoot.services.lane_service import set_lane
from xoot.services.project_delete import count_rows, delete_project
from xoot.services.project_reads import list_projects
from xoot.services.subtree_service import apply_reparent
from xoot.services.timetable_service import set_time_goal
from xoot.store.backup import delete_backup_path
from xoot.store.store import Store

DIGEST = "d" * 64
PROJECT_TABLES = (
    "item",
    "decision",
    "event",
    "item_alias",
    "project_alias",
    "project_path",
    "workflow",
    "confirm_token",
    "board_seat",
    "goal_relation",
    "board_message",
    "board_read",
    "lane",
    "lane_queue",
    "time_goal",
)


@pytest.fixture(name="populate")
def fixture_populate(
    store: Store,
    ctx: WriteContext,
    make_item: Callable[..., Item],
    capture_on: Callable[..., Item],
) -> Callable[[Project], None]:
    """Factory: give a project every kind of row, the reference cycles included."""

    def populate(project: Project) -> None:
        goal = make_item(project, ItemKind.GOAL, title="goal")
        other = make_item(project, ItemKind.GOAL, title="other goal")
        batch = make_item(project, ItemKind.BATCH, title="batch", parent_id=goal.id)
        task = make_item(project, ItemKind.SUBTASK, title="task", parent_id=batch.id)
        capture_on(task)
        # A move leaves an item alias behind.
        apply_reparent(store, batch.id, other.id, batch.version, ctx)
        decision = create_decision(
            store, project.id, DecisionCreate(owner_item_id=task.id, title="d"), ctx
        )
        # The item now points at a decision that points back at it.
        with store.read() as conn:
            version = conn.execute(
                "SELECT version FROM item WHERE id = ?", (task.id,)
            ).fetchone()[0]
        update_item(
            store,
            task.id,
            version,
            ItemUpdate(state="awaiting_input", awaiting_decision_id=decision.id),
            ctx,
        )
        issue_token(store, project.id, "backlog_push", DIGEST, DIGEST, actor=USER)
        _planning(store, project, goal, ctx.actor)
        _board(store, project, goal, other)

    return populate


def _board(store: Store, project: Project, goal: Item, other: Item) -> None:
    """Two seats, a relation between their goals, a message and its read."""
    related = RelationDraft(
        to_item_id=other.id, kind=RelationKind.SHARES_CONTRACT, reason="the API"
    )
    for target, label, relations in ((goal, "api", (related,)), (other, "ui", ())):
        request = SeatRequest(
            goal_id=target.id,
            label=label,
            session=f"session-{label}-0001",
            client=Client.CODE,
            relations=relations,
        )
        join(store, project.id, request)
    sent = post(
        store,
        project.id,
        "session-api-0001",
        MessageRequest(to_label="ui", title="changed", body="the shape"),
    )
    open_message(store, project.id, "session-ui-0001", sent.id)


def _planning(store: Store, project: Project, goal: Item, user: Actor) -> None:
    """A lane with one queued item, which also has a due date."""
    change = LaneChange(label="api", queue=(goal.id,))
    set_lane(store, project.id, change, user)
    set_time_goal(store, goal.id, date(2027, 1, 15))


def _rows(conn: sqlite3.Connection, project_id: int) -> dict[str, int]:
    return {
        table: conn.execute(
            f"SELECT count(*) FROM {table} WHERE project_id = ?", (project_id,)
        ).fetchone()[0]
        for table in PROJECT_TABLES
    }


@pytest.fixture(name="populated")
def fixture_populated(
    project: Project,
    other_project: Project,
    populate: Callable[[Project], None],
) -> tuple[Project, Project]:
    """Two projects with items, decisions, aliases, history and a token."""
    populate(project)
    populate(other_project)
    return project, other_project


def test_delete_removes_every_row_of_the_project_only(
    store: Store, populated: tuple[Project, Project], user: Actor
) -> None:
    """The project's rows go; the other project's are untouched; FKs hold."""
    project, other = populated
    with store.read() as conn:
        before = _rows(conn, project.id)
        kept = _rows(conn, other.id)
    assert all(count > 0 for count in before.values()), before
    result = delete_project(store, project.id, user, backup=False)
    assert result.key_prefix == "xoot"
    assert result.removed.items == before["item"]
    assert result.removed.item_aliases == before["item_alias"]
    assert result.removed.confirm_tokens == before["confirm_token"]
    assert result.backup is None and result.purged
    with store.read() as conn:
        assert all(count == 0 for count in _rows(conn, project.id).values())
        assert _rows(conn, other.id) == kept
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT count(*) FROM project_purge").fetchone()[0] == 0
    assert [o.project.key_prefix for o in list_projects(store)] == ["nova"]


def test_ordinary_deletes_stay_refused_after_a_project_delete(
    store: Store, populated: tuple[Project, Project], user: Actor, db_path: Path
) -> None:
    """The triggers still guard the surviving project's log and aliases."""
    project, other = populated
    delete_project(store, project.id, user, backup=False)
    raw = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            raw.execute("DELETE FROM event WHERE project_id = ?", (other.id,))
        with pytest.raises(sqlite3.IntegrityError, match="permanent"):
            raw.execute("DELETE FROM item_alias WHERE project_id = ?", (other.id,))
    finally:
        raw.close()


def test_backup_holds_the_project_and_is_private(
    store: Store, populated: tuple[Project, Project], user: Actor, db_path: Path
) -> None:
    """The copy is taken before the delete, mode 0600, at the named path."""
    project, _ = populated
    result = delete_project(store, project.id, user, backup=True)
    path = delete_backup_path(db_path, "xoot")
    assert result.backup == str(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    copy = sqlite3.connect(path)
    try:
        names = [row[0] for row in copy.execute("SELECT key_prefix FROM project")]
    finally:
        copy.close()
    assert sorted(names) == ["nova", "xoot"]


def test_backup_replaces_a_planted_symlink(
    store: Store, project: Project, user: Actor, db_path: Path, tmp_path: Path
) -> None:
    """An old copy, or a symlink in its place, is removed, never followed."""
    target = tmp_path / "elsewhere"
    target.write_bytes(b"keep")
    os.symlink(target, delete_backup_path(db_path, "xoot"))
    delete_project(store, project.id, user, backup=True)
    assert target.read_bytes() == b"keep"
    assert not delete_backup_path(db_path, "xoot").is_symlink()


def test_claude_may_not_delete(
    store: Store, project: Project, claude: Actor, row_counts: Callable[[], dict]
) -> None:
    """Only the user deletes a project; nothing is written otherwise."""
    before = row_counts()
    with pytest.raises(ProjectDeleteError, match="only the user"):
        delete_project(store, project.id, claude, backup=True)
    assert row_counts() == before
    assert not delete_backup_path(store.path, "xoot").exists()


def test_unknown_project(store: Store, user: Actor) -> None:
    """A missing project is NotFoundError, for counts and for the delete."""
    with pytest.raises(NotFoundError):
        count_rows(store, 99)
    with pytest.raises(NotFoundError):
        delete_project(store, 99, user, backup=False)


def test_counts_match_what_the_delete_removes(
    store: Store, populated: tuple[Project, Project], user: Actor
) -> None:
    """The preview count is exactly what goes."""
    project, _ = populated
    counted = count_rows(store, project.id)
    assert delete_project(store, project.id, user, backup=False).removed == counted


def test_counts_cover_every_table_the_delete_empties(
    store: Store, populated: tuple[Project, Project]
) -> None:
    """The board's rows are counted too: no table goes uncounted."""
    project, _ = populated
    counted = count_rows(store, project.id)
    with store.read() as conn:
        rows = _rows(conn, project.id)
    assert sum(counted.model_dump().values()) == sum(rows.values())
    assert (
        counted.board_seats,
        counted.board_messages,
        counted.board_reads,
        counted.goal_relations,
    ) == (2, 1, 1, 1)


def test_a_purge_row_must_name_a_project(store: Store) -> None:
    """A purge row for a missing project is refused by its foreign key."""
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        store.conn.execute("INSERT INTO project_purge (project_id) VALUES (999)")
