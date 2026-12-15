"""
The board hook's context lines: the token on SessionStart inside a project,
the per-sender unread line, and nothing at all everywhere else.
"""

from collections.abc import Callable

import pytest

from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.services.board_messages import ack, post
from xoot.services.board_notice import (
    SESSION_START,
    USER_PROMPT_SUBMIT,
    notice_lines,
)
from xoot.services.board_seats import join, leave
from xoot.store.store import Store

API = "session-api-0001"
UI = "session-ui-00001"
DOCS = "session-docs-001"
CWD = "/work/xoot/src"
SECRET = "notice-secret-3b9e"

type Seat = Callable[[str, str], BoardSeat]


@pytest.fixture(name="seat")
def fixture_seat(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> Seat:
    """Factory: seat a session under a label on a goal of its own."""

    def make(label: str, session: str) -> BoardSeat:
        goal = make_item(project, ItemKind.GOAL, title=f"{label} {SECRET}")
        request = SeatRequest(
            goal_id=goal.id, label=label, session=session, client=Client.CODE
        )
        return join(store, project.id, request).seat

    return make


def send(store: Store, project: Project, session: str, to: str | None) -> int:
    """Post a message whose title and body carry SECRET; returns its id."""
    request = MessageRequest(to_label=to, title=f"t {SECRET}", body=f"b {SECRET}")
    return post(store, project.id, session, request).id


def lines(store: Store, event: str, session: str, cwd: str = CWD) -> list[str]:
    """The hook's lines for one event."""
    with store.read() as conn:
        return notice_lines(conn, event, session, cwd)


def test_session_start_gives_the_token_inside_a_project(
    store: Store, project: Project
) -> None:
    """Any directory under a registered path gets the token line."""
    del project
    assert lines(store, SESSION_START, API) == [
        f"xoot board: your board token is {API}. Pass it as board_token to the "
        "board_* tools (board_join takes a seat on a goal)."
    ]


@pytest.mark.parametrize("cwd", ["/elsewhere", "/work/xoot2", "/work", "work/xoot"])
def test_nothing_outside_a_project(store: Store, project: Project, cwd: str) -> None:
    """Unregistered, sibling-prefix, parent and relative directories get nothing."""
    del project
    assert not lines(store, SESSION_START, API, cwd)


@pytest.mark.parametrize("session", ["short", "has space-12", "x;rm -rf /", "a" * 129])
def test_nothing_for_an_unusable_session_id(
    store: Store, project: Project, session: str
) -> None:
    """An id the board tools would refuse is never echoed into context."""
    del project
    assert not lines(store, SESSION_START, session)


@pytest.mark.parametrize("event", ["Stop", "PreCompact", "sessionstart", ""])
def test_nothing_for_other_events(
    store: Store, project: Project, seat: Seat, event: str
) -> None:
    """Only SessionStart and UserPromptSubmit print."""
    del project
    seat("api", API)
    assert not lines(store, event, API)


def test_prompt_is_silent_without_a_seat_or_unread(
    store: Store, project: Project, seat: Seat
) -> None:
    """No seat, or a seat with nothing unread, prints nothing on a prompt."""
    assert not lines(store, USER_PROMPT_SUBMIT, API)
    seat("api", API)
    seat("ui", UI)
    send(store, project, API, "ui")
    assert not lines(store, USER_PROMPT_SUBMIT, API)


def test_one_sender(store: Store, project: Project, seat: Seat) -> None:
    """One sender gives its count, label and goal key, never the text."""
    seat("api", API)
    seat("ui", UI)
    send(store, project, API, "ui")
    send(store, project, API, "ui")
    assert lines(store, USER_PROMPT_SUBMIT, UI) == [
        "xoot board: 2 unread from api (goal-1). Call board_read to list them."
    ]


def test_several_senders_and_messages_to_all(
    store: Store, project: Project, seat: Seat
) -> None:
    """Senders are listed with a total; a message to all counts for each reader."""
    seat("api", API)
    seat("ui", UI)
    seat("docs", DOCS)
    send(store, project, API, "ui")
    send(store, project, API, "ui")
    send(store, project, DOCS, None)
    (line,) = lines(store, USER_PROMPT_SUBMIT, UI)
    assert line == (
        "xoot board: 3 unread: 2 from api (goal-1), 1 from docs (goal-3). "
        "Call board_read to list them."
    )
    assert SECRET not in line


def test_acknowledged_messages_drop_out(
    store: Store, project: Project, seat: Seat
) -> None:
    """Once read, a message no longer counts."""
    seat("api", API)
    seat("ui", UI)
    first = send(store, project, API, "ui")
    send(store, project, API, "ui")
    ack(store, project.id, UI, [first])
    assert lines(store, USER_PROMPT_SUBMIT, UI) == [
        "xoot board: 1 unread from api (goal-1). Call board_read to list them."
    ]


def test_session_start_adds_the_unread_line_for_a_seated_session(
    store: Store, project: Project, seat: Seat
) -> None:
    """After /compact or a resume the seat's unread count comes with the token."""
    seat("api", API)
    seat("ui", UI)
    send(store, project, API, "ui")
    token, unread = lines(store, SESSION_START, UI)
    assert UI in token
    assert unread.startswith("xoot board: 1 unread from api (goal-1)")


def test_a_left_sender_still_counts(store: Store, project: Project, seat: Seat) -> None:
    """Messages outlive their sender's seat, under the label it had."""
    seat("api", API)
    seat("ui", UI)
    send(store, project, API, "ui")
    leave(store, project.id, API)
    assert lines(store, USER_PROMPT_SUBMIT, UI) == [
        "xoot board: 1 unread from api (goal-1). Call board_read to list them."
    ]


def test_a_left_reader_is_silent(store: Store, project: Project, seat: Seat) -> None:
    """A session that left its seat gets no unread line."""
    seat("api", API)
    seat("ui", UI)
    send(store, project, API, "ui")
    leave(store, project.id, UI)
    assert not lines(store, USER_PROMPT_SUBMIT, UI)
