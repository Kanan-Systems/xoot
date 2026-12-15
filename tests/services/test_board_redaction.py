"""
Redacting a board message: the text is overwritten in the row and gone from
the file after the checkpoint; only the user may do it.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from xoot.exceptions.invalid_id_error import InvalidIdError
from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.redaction_error import RedactionError
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.actor import Actor
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.repositories.board import message_db
from xoot.services.board_messages import post
from xoot.services.board_redaction import redact_message
from xoot.services.board_seats import join
from xoot.services.redaction_service import REDACTED
from xoot.store.store import Store

SECRET = "board-secret-5c1a"
API = "session-api-0001"


@pytest.fixture(name="message_id")
def fixture_message_id(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> int:
    """One message whose title and body carry SECRET; returns its id."""
    goal = make_item(project, ItemKind.GOAL)
    join(
        store,
        project.id,
        SeatRequest(goal_id=goal.id, label="api", session=API, client=Client.CODE),
    )
    request = MessageRequest(title=f"t {SECRET}", body=f"b {SECRET}")
    return post(store, project.id, API, request).id


def _text(store: Store, project: Project, message_id: int) -> tuple[str, str]:
    with store.read() as conn:
        message = message_db.get(conn, project.id, message_id)
    assert message is not None
    return message.title, message.body


@pytest.mark.parametrize("field", ["title", "body"])
def test_redacts_one_field(
    store: Store, project: Project, message_id: int, user: Actor, field: str
) -> None:
    """Only the named field changes, and the checkpoint completes."""
    result = redact_message(store, project.id, message_id, field, user)
    assert (result.message_id, result.field, result.purged) == (message_id, field, True)
    title, body = _text(store, project, message_id)
    assert (title == REDACTED) == (field == "title")
    assert (body == REDACTED) == (field == "body")


def test_the_text_leaves_the_file(
    store: Store, project: Project, message_id: int, user: Actor, db_path: Path
) -> None:
    """After both fields are redacted, no byte of the secret is on disk."""
    store.checkpoint()
    assert SECRET.encode() in db_path.read_bytes()
    redact_message(store, project.id, message_id, "title", user)
    redact_message(store, project.id, message_id, "body", user)
    for path in (db_path, db_path.with_name(db_path.name + "-wal")):
        if path.exists():
            assert SECRET.encode() not in path.read_bytes()


def test_only_the_user_may_redact(
    store: Store, project: Project, message_id: int, claude: Actor
) -> None:
    """Claude cannot erase what another conversation said."""
    with pytest.raises(RedactionError, match="only the user"):
        redact_message(store, project.id, message_id, "body", claude)
    assert SECRET in _text(store, project, message_id)[1]


def test_refusals(
    store: Store,
    project: Project,
    other_project: Project,
    message_id: int,
    user: Actor,
) -> None:
    """Another project's message, an unknown id and a bad id are refused."""
    with pytest.raises(NotFoundError):
        redact_message(store, other_project.id, message_id, "body", user)
    with pytest.raises(NotFoundError):
        redact_message(store, project.id, message_id + 1, "body", user)
    with pytest.raises(InvalidIdError):
        redact_message(store, project.id, 0, "body", user)


def test_an_empty_body_has_nothing_to_redact(
    store: Store, project: Project, message_id: int, user: Actor
) -> None:
    """An empty body is refused, as xoot redact refuses an empty field."""
    empty = post(store, project.id, API, MessageRequest(title="t", body="")).id
    del message_id
    with pytest.raises(RedactionError, match="no body"):
        redact_message(store, project.id, empty, "body", user)
