"""
`xoot board hook` never stands between the user and a prompt: it prints
board lines when it can and otherwise prints nothing, exits 0, and leaves
the database exactly as it found it.
"""

import io
import json
import os
import sqlite3
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from xoot.cli import exit_codes
from xoot.cli.__main__ import main
from xoot.cli.commands import board_hook
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.services.board_seats import join
from xoot.store.migrator import SCHEMA_VERSION
from xoot.store.store import Store

SESSION = "6f1c2a9e-0d4b-4e7a-9c1f-3b2d8e5a7c40"

type Hook = Callable[..., tuple[int, str, str]]


@pytest.fixture(name="hook")
def fixture_hook(
    db_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> Hook:
    """Factory: feed a payload to `xoot --db <test db> board hook`."""

    def run(payload: Any = None, *, raw: str | None = None) -> tuple[int, str, str]:
        text = raw if raw is not None else json.dumps(payload)
        monkeypatch.setattr(sys, "stdin", io.StringIO(text))
        code = main(["--db", str(db_path), "board", "hook"])
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return run


def event(name: str = "SessionStart", cwd: str = "/work/xoot") -> dict[str, str]:
    """A hook payload as Claude Code sends it."""
    return {"hook_event_name": name, "session_id": SESSION, "cwd": cwd, "source": "x"}


def silent(result: tuple[int, str, str]) -> bool:
    """Exit 0 with nothing on either stream."""
    return result == (exit_codes.OK, "", "")


def test_prints_the_token_and_unread_line(
    hook: Hook, store: Store, project: Project, make_item: Callable[..., Item]
) -> None:
    """End to end through main(): the lines reach stdout, exit 0."""
    goal = make_item(project, ItemKind.GOAL)
    join(
        store,
        project.id,
        SeatRequest(goal_id=goal.id, label="api", session=SESSION, client=Client.CODE),
    )
    store.close()
    code, out, err = hook(event())
    assert (code, err) == (exit_codes.OK, "")
    assert out == (
        f"xoot board: your board token is {SESSION}. Pass it as board_token to "
        "the board_* tools (board_join takes a seat on a goal).\n"
    )
    assert silent(hook(event("UserPromptSubmit")))


def test_a_missing_database_is_not_created(hook: Hook, db_path: Path) -> None:
    """Outside xoot, or before the first run, the hook writes nothing to disk."""
    assert silent(hook(event()))
    assert not db_path.exists()
    assert not db_path.parent.exists()


@pytest.mark.parametrize("offset", [-1, 1])
def test_another_schema_version_is_left_alone(
    hook: Hook, db_path: Path, project: Project, store: Store, offset: int
) -> None:
    """An older database is not migrated from a prompt, nor a newer one read."""
    del project
    store.close()
    raw = sqlite3.connect(db_path)
    raw.execute(f"PRAGMA user_version = {SCHEMA_VERSION + offset}")
    raw.close()
    assert silent(hook(event()))
    raw = sqlite3.connect(db_path)
    assert raw.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION + offset
    raw.close()


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not json",
        "[1, 2]",
        '{"hook_event_name": "SessionStart"}',
        '{"hook_event_name": "SessionStart", "session_id": 7, "cwd": "/work/xoot"}',
    ],
)
def test_bad_payloads_print_nothing(
    hook: Hook, project: Project, store: Store, raw: str
) -> None:
    """Malformed or incomplete input is not an error the user ever sees."""
    del project
    store.close()
    assert silent(hook(raw=raw))


def test_an_oversized_payload_prints_nothing(
    hook: Hook, project: Project, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past STDIN_MAX the payload is dropped unread."""
    del project
    store.close()
    payload = json.dumps(event())
    monkeypatch.setattr(board_hook, "STDIN_MAX", len(payload) - 1)
    assert silent(hook(raw=payload))


def test_an_unsafe_database_is_not_opened(
    hook: Hook, db_path: Path, project: Project, store: Store
) -> None:
    """A group-readable file fails the same privacy check Store.open runs."""
    del project
    store.close()
    assert hook(event())[1]
    os.chmod(db_path, 0o640)
    assert silent(hook(event()))


def test_an_unexpected_error_prints_nothing(
    hook: Hook, project: Project, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even a bug in the notice costs only the notice."""
    del project
    store.close()
    assert hook(event())[1]

    def broken(*_: object) -> list[str]:
        raise RuntimeError("boom")

    monkeypatch.setattr(board_hook, "notice_lines", broken)
    assert silent(hook(event()))


def test_the_hook_does_not_write(
    hook: Hook, db_path: Path, project: Project, store: Store
) -> None:
    """The file's bytes are the same before and after a run."""
    del project
    store.checkpoint()
    store.close()
    before = db_path.read_bytes()
    hook(event())
    hook(event("UserPromptSubmit"))
    assert db_path.read_bytes() == before


@pytest.mark.parametrize("value", ["off", "OFF", " off "])
def test_opt_out_silences_the_hook(
    hook: Hook,
    project: Project,
    store: Store,
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    """XOOT_BOARD_HOOK=off prints nothing even inside a project."""
    del project
    store.close()
    assert hook(event())[1]
    monkeypatch.setenv(board_hook.OPT_OUT, value)
    assert silent(hook(event()))
