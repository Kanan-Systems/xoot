"""Migration 0006: a 1.3 database (schema 5) gains lanes and time goals."""

import sqlite3
from pathlib import Path

import pytest

from xoot.models.event.actor import Actor
from xoot.models.project.project_registration import ProjectRegistration
from xoot.services.project_service import register_project
from xoot.store import migrator
from xoot.store.backup import backup_path
from xoot.store.migrator import load_migrations, user_version
from xoot.store.store import Store

NEW = {"lane", "lane_queue", "time_goal"}
SQL_TABLES = "SELECT name FROM sqlite_schema WHERE type = 'table'"


def test_upgrade_adds_empty_tables_and_backs_up(
    db_path: Path, user: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The project survives; the copy taken first is still at version 5."""
    upto = load_migrations()[:4]
    with monkeypatch.context() as patch:
        patch.setattr(migrator, "load_migrations", lambda: upto)
        patch.setattr(migrator, "SCHEMA_VERSION", 5)
        with Store.open(db_path) as store:
            register_project(
                store, ProjectRegistration(key_prefix="xoot", name="xoot"), user
            )
    with Store.open(db_path) as store:
        assert user_version(store.conn) == 6
        tables = {row[0] for row in store.conn.execute(SQL_TABLES)}
        assert NEW <= tables
        names = store.conn.execute("SELECT key_prefix FROM project").fetchall()
        assert [row[0] for row in names] == ["xoot"]
    copy = sqlite3.connect(backup_path(db_path, 6))
    try:
        assert user_version(copy) == 5
        assert not NEW & {row[0] for row in copy.execute(SQL_TABLES)}
    finally:
        copy.close()
