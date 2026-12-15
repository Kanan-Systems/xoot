"""
Migration 0004: a 1.0 database (schema 3) gains project_purge, keeps every
row, and its event log and item aliases still refuse ordinary deletes.
"""

import sqlite3
from pathlib import Path

import pytest

from xoot.models.event.actor import Actor
from xoot.models.event.actor_kind import ActorKind
from xoot.models.event.client import Client
from xoot.models.event.write_context import WriteContext
from xoot.models.item.item_create import ItemCreate
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project_registration import ProjectRegistration
from xoot.services.item_service import create_item
from xoot.services.project_service import register_project
from xoot.services.subtree_service import apply_reparent
from xoot.store import migrator
from xoot.store.backup import backup_path
from xoot.store.migrator import load_migrations, user_version
from xoot.store.store import Store

USER = Actor(kind=ActorKind.USER, client=Client.CLI)
TABLES = ("project", "workflow", "item", "item_alias", "event", "decision")


@pytest.fixture(name="at_0004", autouse=True)
def fixture_at_0004(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cut the shipped set at 0004, so a later migration cannot mask this one."""
    upto = load_migrations()[:3]
    monkeypatch.setattr(migrator, "load_migrations", lambda: upto)
    monkeypatch.setattr(migrator, "SCHEMA_VERSION", 4)


def _version_3(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A database as xoot 1.0 left it, with an item alias from a move."""
    upto = load_migrations()[:2]
    with monkeypatch.context() as patch:
        patch.setattr(migrator, "load_migrations", lambda: upto)
        patch.setattr(migrator, "SCHEMA_VERSION", 3)
        with Store.open(db_path) as store:
            assert user_version(store.conn) == 3
            project = register_project(
                store, ProjectRegistration(key_prefix="xoot", name="xoot"), USER
            )
            ctx = WriteContext(actor=USER)

            def make(kind: ItemKind, parent: int | None = None) -> int:
                request = ItemCreate(kind=kind, title=str(kind), parent_id=parent)
                return create_item(store, project.id, request, ctx)[0].id

            first = make(ItemKind.GOAL)
            second = make(ItemKind.GOAL)
            batch = make(ItemKind.BATCH, first)
            apply_reparent(store, batch, second, 1, ctx)


def _counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in TABLES
    }


def test_upgrade_keeps_rows_and_backs_up(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every row survives; the pre-v4 copy is the version 3 file."""
    _version_3(db_path, monkeypatch)
    raw = sqlite3.connect(db_path)
    try:
        before = _counts(raw)
    finally:
        raw.close()
    assert before["item_alias"] == 1
    with Store.open(db_path) as store:
        assert user_version(store.conn) == 4
        assert _counts(store.conn) == before
        purge = store.conn.execute("SELECT count(*) FROM project_purge").fetchone()
    assert purge[0] == 0
    copy = sqlite3.connect(backup_path(db_path, 4))
    try:
        assert copy.execute("PRAGMA user_version").fetchone()[0] == 3
    finally:
        copy.close()


def test_upgraded_log_and_aliases_still_refuse_deletes(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a purge row both triggers fire, with their 0002 messages."""
    _version_3(db_path, monkeypatch)
    Store.open(db_path).close()
    raw = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="event is append-only"):
            raw.execute("DELETE FROM event")
        with pytest.raises(sqlite3.IntegrityError, match="item aliases are permanent"):
            raw.execute("DELETE FROM item_alias")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            raw.execute("UPDATE event SET client = 'cli' WHERE id = 1")
    finally:
        raw.close()


def test_a_purge_row_opens_only_its_own_project(
    db_path: Path, monkeypatch: pytest.MonkeyPatch, user: Actor
) -> None:
    """Inside one transaction, a purge row allows deletes for that project only."""
    _version_3(db_path, monkeypatch)
    with Store.open(db_path) as store:
        other = register_project(
            store, ProjectRegistration(key_prefix="nova", name="nova"), user
        )
    raw = sqlite3.connect(db_path, autocommit=True)
    try:
        raw.execute("BEGIN IMMEDIATE")
        raw.execute("INSERT INTO project_purge (project_id) VALUES (1)")
        raw.execute("DELETE FROM event WHERE project_id = 1")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            raw.execute("DELETE FROM event WHERE project_id = ?", (other.id,))
        raw.execute("ROLLBACK")
        assert raw.execute(
            "SELECT count(*) FROM event WHERE project_id = 1"
        ).fetchone()[0]
    finally:
        raw.close()
