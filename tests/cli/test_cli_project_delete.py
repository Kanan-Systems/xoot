"""`xoot project delete`: typed confirmation, backup, output and refusals."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.project.project import Project
from xoot.services.board_messages import post
from xoot.services.board_seats import join
from xoot.services.project_reads import list_projects
from xoot.store.backup import delete_backup_path
from xoot.store.store import Store


def _prefixes(store: Store) -> list[str]:
    return [o.project.key_prefix for o in list_projects(store)]


def test_typing_the_prefix_deletes(
    xoot: Any, store: Store, secret_item: Item, other_project: Project, db_path: Path
) -> None:
    """The prompt shows counts, never content; the prefix confirms."""
    del secret_item, other_project
    run = xoot("project", "delete", "xo", answer="xoot")
    assert run.code == 0, run.err
    assert "delete project xoot ('xoot'): 1 items, 0 decisions" in run.err
    assert "0 board seats, 0 board messages" in run.err
    assert "this cannot be undone" in run.err
    assert "Type xoot to confirm:" in run.err
    assert "cli-secret" not in run.err + run.out
    backup = delete_backup_path(db_path, "xoot")
    assert run.out == (
        "deleted project xoot: 1 items, 0 decisions, 5 history events, "
        "0 board seats, 0 board messages removed\n"
        f"backup: {backup}\n"
    )
    assert backup.exists()
    assert _prefixes(store) == ["nova"]


def test_a_wrong_answer_changes_nothing(
    xoot: Any,
    secret_item: Item,
    row_counts: Callable[[], dict[str, int]],
    db_path: Path,
) -> None:
    """y is not enough: only the exact prefix confirms."""
    del secret_item
    before = row_counts()
    for answer in ("y", "yes", "XOOT", "xo"):
        run = xoot("project", "delete", "xoot", answer=answer)
        assert run.code == 1
        assert run.err.endswith(
            "error: ConfirmationError: aborted; nothing was written\n"
        )
    assert row_counts() == before
    assert not delete_backup_path(db_path, "xoot").exists()


def test_without_a_terminal_yes_is_required(
    xoot: Any, project: Project, row_counts: Callable[[], dict[str, int]]
) -> None:
    """No TTY and no --yes is refused before anything is written."""
    del project
    before = row_counts()
    run = xoot("project", "delete", "xoot")
    assert run.code == 1
    assert "pass --yes to confirm" in run.err
    assert row_counts() == before


def test_json_and_no_backup(
    xoot: Any, store: Store, project: Project, db_path: Path
) -> None:
    """--json prints the result model; --no-backup writes no copy."""
    del project
    run = xoot("--json", "project", "delete", "xoot", "--yes", "--no-backup")
    assert run.code == 0, run.err
    result = run.json()
    assert result["key_prefix"] == "xoot"
    assert result["backup"] is None and result["purged"] is True
    assert result["removed"]["aliases"] == 1 and result["removed"]["paths"] == 1
    assert not delete_backup_path(db_path, "xoot").exists()
    assert _prefixes(store) == []


def test_the_project_must_be_named(xoot: Any, project: Project) -> None:
    """No PROJECT is a usage error; an unknown one is refused."""
    del project
    assert xoot("project", "delete", "--yes").code == 2
    run = xoot("project", "delete", "nope", "--yes")
    assert run.code == 1
    assert "ProjectResolutionError" in run.err


def test_the_prompt_counts_the_board(
    xoot: Any, store: Store, secret_item: Item, project: Project
) -> None:
    """Seats and messages are named in the prompt and the result, not their text."""
    join(
        store,
        project.id,
        SeatRequest(
            goal_id=secret_item.id,
            label="api",
            session="session-api-0001",
            client=Client.CODE,
        ),
    )
    post(
        store,
        project.id,
        "session-api-0001",
        MessageRequest(title="board-secret-title", body="board-secret-body"),
    )
    run = xoot("project", "delete", "xoot", "--no-backup", answer="xoot")
    assert run.code == 0, run.err
    assert "1 board seats, 1 board messages" in run.err
    assert "1 board seats, 1 board messages removed" in run.out
    assert "board-secret" not in run.err + run.out
