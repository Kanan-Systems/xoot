"""
Board messages: who they reach, replies, opening, acknowledging, and the
per-sender unread counts the notice hook reads.
"""

from collections.abc import Callable

import pytest

from xoot.exceptions.board_error import BoardError
from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.repositories.board import message_db
from xoot.services.board_messages import ack, open_message, post, unread_summary
from xoot.services.board_seats import join
from xoot.store.store import Store

API = "session-api-0001"
UI = "session-ui-00001"
DOCS = "session-docs-001"

type Seat = Callable[[str, str], BoardSeat]


@pytest.fixture(name="seat")
def fixture_seat(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> Seat:
    """Factory: seat a session under a label on a goal of its own."""

    def make(label: str, session: str) -> BoardSeat:
        goal = make_item(project, ItemKind.GOAL, title=label)
        request = SeatRequest(
            goal_id=goal.id, label=label, session=session, client=Client.CODE
        )
        return join(store, project.id, request).seat

    return make


def send(
    store: Store, session: str, to: str | None, title: str = "t", **extra: int
) -> int:
    """Post from a session; returns the message id."""
    request = MessageRequest(to_label=to, title=title, body="b", **extra)
    with store.read() as conn:
        project_id = conn.execute("SELECT id FROM project").fetchone()[0]
    return post(store, project_id, session, request).id


def unread_ids(store: Store, seat: BoardSeat) -> list[int]:
    """The seat's unread message ids, oldest first."""
    with store.read() as conn:
        fresh = message_db.unread(conn, seat, 50)
    return [m.id for m in fresh]


def test_a_message_reaches_only_its_addressee(store: Store, seat: Seat) -> None:
    """To a label: that seat sees it, a third seat does not, nor the sender."""
    api, ui, docs = seat("api", API), seat("ui", UI), seat("docs", DOCS)
    sent = send(store, API, "ui")
    assert unread_ids(store, ui) == [sent]
    assert not unread_ids(store, docs)
    assert not unread_ids(store, api)


def test_a_message_to_everyone_skips_late_joiners(store: Store, seat: Seat) -> None:
    """To all: every other seat seated at the time; one seated later is spared."""
    seat("api", API)
    ui = seat("ui", UI)
    sent = send(store, API, None)
    docs = seat("docs", DOCS)
    assert unread_ids(store, ui) == [sent]
    assert not unread_ids(store, docs)


def test_opening_marks_read(store: Store, project: Project, seat: Seat) -> None:
    """Opening returns the body and the message is no longer unread."""
    seat("api", API)
    ui = seat("ui", UI)
    sent = send(store, API, "ui", title="contract changed")
    opened = open_message(store, project.id, UI, sent)
    assert (opened.title, opened.body) == ("contract changed", "b")
    assert not unread_ids(store, ui)
    # Opening again is allowed and changes nothing.
    open_message(store, project.id, UI, sent)


def test_a_seat_cannot_open_what_it_cannot_see(
    store: Store, project: Project, seat: Seat
) -> None:
    """Another pair's message, or a missing one, reads as not on the board."""
    seat("api", API)
    seat("ui", UI)
    seat("docs", DOCS)
    private = send(store, API, "ui")
    for message_id in (private, private + 100):
        with pytest.raises(BoardError, match="not on this seat's board"):
            open_message(store, project.id, DOCS, message_id)


def test_ack_marks_without_opening(store: Store, project: Project, seat: Seat) -> None:
    """Acknowledged messages leave the unread list; duplicates count once."""
    seat("api", API)
    ui = seat("ui", UI)
    first, second = send(store, API, "ui"), send(store, API, "ui")
    assert ack(store, project.id, UI, [first, second, first]) == 2
    assert not unread_ids(store, ui)


def test_ack_is_all_or_nothing(store: Store, project: Project, seat: Seat) -> None:
    """One message the seat cannot see refuses the whole acknowledgement."""
    seat("api", API)
    ui = seat("ui", UI)
    seat("docs", DOCS)
    mine = send(store, API, "ui")
    theirs = send(store, API, "docs")
    with pytest.raises(BoardError):
        ack(store, project.id, UI, [mine, theirs])
    assert unread_ids(store, ui) == [mine]


def test_a_reply_goes_back_to_the_sender(store: Store, seat: Seat) -> None:
    """Without to, a reply reaches whoever sent the original, broadcast or not."""
    api = seat("api", API)
    seat("ui", UI)
    question = send(store, API, None)
    answer = send(store, UI, None, reply_to_id=question)
    assert unread_ids(store, api) == [answer]


def test_a_follow_up_keeps_the_addressee(store: Store, seat: Seat) -> None:
    """Replying to its own message reaches the same seat as before."""
    seat("api", API)
    ui = seat("ui", UI)
    first = send(store, API, "ui")
    second = send(store, API, None, reply_to_id=first)
    assert unread_ids(store, ui) == [first, second]


def test_post_refusals(store: Store, seat: Seat) -> None:
    """No seat, unknown label, to itself, and a reply to an unseen message."""
    seat("api", API)
    seat("ui", UI)
    seat("docs", DOCS)
    private = send(store, API, "ui")
    cases = [
        ("session-nobody-1", "api", {}, "holds no seat"),
        (API, "web", {}, "no seat is labelled web"),
        (API, "api", {}, "to itself"),
        (DOCS, None, {"reply_to_id": private}, "not on this seat's board"),
    ]
    for session, to, extra, message in cases:
        with pytest.raises(BoardError, match=message):
            send(store, session, to, **extra)


def test_unread_summary_counts_per_sender(store: Store, seat: Seat) -> None:
    """The notice's source: each sender with its unread count."""
    seat("api", API)
    ui = seat("ui", UI)
    seat("docs", DOCS)
    send(store, API, "ui")
    send(store, API, None)
    send(store, DOCS, "ui")
    with store.read() as conn:
        summary = unread_summary(conn, ui)
    assert [(sender.label, count) for sender, count in summary] == [
        ("api", 2),
        ("docs", 1),
    ]


def test_a_taken_over_label_inherits_unread(
    store: Store, project: Project, seat: Seat
) -> None:
    """The next conversation in a role reads what the last one left unread."""
    seat("api", API)
    ui = seat("ui", UI)
    sent = send(store, API, "ui")
    request = SeatRequest(
        goal_id=ui.goal_item_id,
        label="ui",
        session="session-ui-00002",
        client=Client.CODE,
    )
    join(store, project.id, request)
    assert open_message(store, project.id, "session-ui-00002", sent).id == sent
