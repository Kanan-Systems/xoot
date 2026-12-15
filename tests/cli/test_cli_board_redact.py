"""`xoot board redact`: confirmation without content, output, refusals."""

from collections.abc import Callable
from typing import Any

import pytest

from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.repositories.board import message_db
from xoot.services.board_messages import post
from xoot.services.board_seats import join
from xoot.services.redaction_service import REDACTED
from xoot.store.store import Store

SECRET = "board-secret-91de"


@pytest.fixture(name="message_id")
def fixture_message_id(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> int:
    """One message in project xoot whose body carries SECRET."""
    goal = make_item(project, ItemKind.GOAL)
    session = "session-api-0001"
    join(
        store,
        project.id,
        SeatRequest(goal_id=goal.id, label="api", session=session, client=Client.CODE),
    )
    return post(
        store, project.id, session, MessageRequest(title="t", body=f"b {SECRET}")
    ).id


def _body(store: Store, project: Project, message_id: int) -> str:
    with store.read() as conn:
        message = message_db.get(conn, project.id, message_id)
    assert message is not None
    return message.body


@pytest.mark.parametrize("given", ["{id}", "#{id}"])
def test_redacts_after_confirmation(
    xoot: Any, store: Store, project: Project, message_id: int, given: str
) -> None:
    """y confirms; the prompt and output name the id and field, never the text."""
    run = xoot(
        "board", "redact", given.format(id=message_id), "body", "--project", "xoot",
        answer="y",
    )  # fmt: skip
    assert run.code == 0, run.err
    assert f"redact the body of board message #{message_id}" in run.err
    assert run.out == f"redacted body of board message #{message_id}\n"
    assert SECRET not in run.out + run.err
    assert _body(store, project, message_id) == REDACTED


def test_no_changes_nothing(
    xoot: Any, store: Store, project: Project, message_id: int
) -> None:
    """Anything but y leaves the message as it was."""
    run = xoot(
        "board", "redact", str(message_id), "body", "--project", "xoot", answer="n"
    )
    assert run.code == 1
    assert SECRET in _body(store, project, message_id)


@pytest.mark.parametrize(
    ("argv", "code"),
    [
        (["0", "body"], 2),
        (["x", "body"], 2),
        (["1", "reason"], 2),
        (["999", "body", "--yes"], 1),
    ],
)
def test_refusals(xoot: Any, message_id: int, argv: list[str], code: int) -> None:
    """Bad ids and fields are usage errors; an unknown message is refused."""
    del message_id
    run = xoot("board", "redact", *argv, "--project", "xoot")
    assert run.code == code, run.err
