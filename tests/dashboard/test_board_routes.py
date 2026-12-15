"""
The Board tab's API: GET /board shows seats, relations and messages with
read state and never marks anything read; /changes carries the board mark;
POST .../free frees a seat only while the holder the page saw still holds it.
"""

import json
from collections.abc import Callable
from typing import Any

import pytest
from starlette.testclient import TestClient

from xoot.dashboard.views import board_views
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.relation_kind import RelationKind
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.services.board_messages import ack, post
from xoot.services.board_seats import holder_of, join, leave
from xoot.store.store import Store

BASE = "/api/v1/projects/xoot"
API = "session-api-0001"
UI = "session-ui-00001"
DOCS = "session-docs-001"
LATE = "session-late-001"
BODY = "<script>alert(1)</script> the body"


def _get(client: TestClient, path: str) -> Any:
    response = client.get(f"{BASE}{path}")
    assert response.status_code == 200, response.text
    return response.json()


def _free(client: TestClient, origin: str, seat_id: object, body: Any) -> Any:
    return client.post(
        f"{BASE}/board/seats/{seat_id}/free",
        content=json.dumps(body),
        headers={"origin": origin, "content-type": "application/json"},
    )


def _send(
    store: Store, project: Project, session: str, to: str | None, title: str
) -> int:
    request = MessageRequest(to_label=to, title=title, body=BODY)
    return post(store, project.id, session, request).id


@pytest.fixture(name="board")
def fixture_board(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> dict[str, int]:
    """
    api on goal-1, ui and docs on goal-2 (ui says goal-2 shares a contract
    with goal-1); api sends ui two messages, ui reads the first; docs sends
    one to all; then late joins on goal-3 and docs leaves. Returns seat ids.
    """
    goals = [make_item(project, ItemKind.GOAL, title=f"g{n}") for n in (1, 2, 3)]

    def seat(goal: Item, label: str, session: str, **extra: Any) -> int:
        request = SeatRequest(
            goal_id=goal.id, label=label, session=session, client=Client.CODE, **extra
        )
        return join(store, project.id, request).seat.id

    contract = RelationDraft(
        to_item_id=goals[0].id, kind=RelationKind.SHARES_CONTRACT, reason="api shape"
    )
    ids = {
        "api": seat(goals[0], "api", API),
        "ui": seat(goals[1], "ui", UI, relations=(contract,)),
        "docs": seat(goals[1], "docs", DOCS),
    }
    first = _send(store, project, API, "ui", "first")
    _send(store, project, API, "ui", "second")
    ack(store, project.id, UI, [first])
    _send(store, project, DOCS, None, "to all")
    ids["late"] = seat(goals[2], "late", LATE)
    leave(store, project.id, DOCS)
    return ids


def test_an_empty_board(client: TestClient, project: Project) -> None:
    """A project nobody sat down in has an empty board."""
    del project
    assert _get(client, "/board") == {
        "project": "xoot",
        "seats": [],
        "relations": [],
        "messages": [],
        "older": 0,
    }


def test_seats(client: TestClient, board: dict[str, int]) -> None:
    """Every seat, left ones too, with unread counts and a holder, no session."""
    view = _get(client, "/board")
    seats = {seat["label"]: seat for seat in view["seats"]}
    assert list(seats) == ["api", "ui", "docs", "late"]
    assert seats["ui"]["id"] == board["ui"]
    assert (seats["ui"]["goal"], seats["ui"]["goal_title"]) == ("goal-2", "g2")
    assert seats["ui"]["holder"] == holder_of(UI)
    assert {label: seat["unread"] for label, seat in seats.items()} == {
        "api": 1,
        "ui": 2,
        "docs": 0,
        "late": 0,
    }
    assert seats["docs"]["left_at"] is not None
    assert seats["api"]["left_at"] is None
    text = json.dumps(view)
    for session in (API, UI, DOCS, LATE):
        assert session not in text


def test_relations(client: TestClient, board: dict[str, int]) -> None:
    """A relation by goal keys and titles, with its reason and author."""
    del board
    (relation,) = _get(client, "/board")["relations"]
    assert {k: relation[k] for k in relation if k != "created_at"} == {
        "from_goal": "goal-2",
        "from_title": "g2",
        "to_goal": "goal-1",
        "to_title": "g1",
        "kind": "shares_contract",
        "reason": "api shape",
        "by": "ui",
    }


def test_messages_and_read_state(client: TestClient, board: dict[str, int]) -> None:
    """
    Newest first, bodies as stored; a direct message's reader and its
    addressee; a message to all is unread by the seats seated before it,
    not by a seat that joined later or one that left.
    """
    del board
    to_all, second, first = _get(client, "/board")["messages"]
    assert [m["title"] for m in (to_all, second, first)] == [
        "to all",
        "second",
        "first",
    ]
    assert (first["sender"], first["to"], first["body"]) == ("api", "ui", BODY)
    assert [r["label"] for r in first["read_by"]] == ["ui"]
    assert first["unread_by"] == []
    assert (second["read_by"], second["unread_by"]) == ([], ["ui"])
    assert (to_all["sender"], to_all["to"]) == ("docs", "all")
    assert to_all["unread_by"] == ["api", "ui"]


def test_viewing_marks_nothing_read(
    client: TestClient, board: dict[str, int], store: Store, project: Project
) -> None:
    """The dashboard is not a seat: unread stays unread however often it looks."""
    del board
    before = _get(client, "/board")
    _get(client, "/board")
    assert _get(client, "/board") == before
    with store.read() as conn:
        reads = conn.execute(
            "SELECT count(*) FROM board_read WHERE project_id = ?", (project.id,)
        ).fetchone()[0]
    assert reads == 1


def test_older_messages_are_counted(
    client: TestClient, board: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past MESSAGES_MAX the newest are shown and the rest counted."""
    del board
    monkeypatch.setattr(board_views, "MESSAGES_MAX", 2)
    view = _get(client, "/board")
    assert [m["title"] for m in view["messages"]] == ["to all", "second"]
    assert view["older"] == 1


def test_changes_carry_the_board_mark(
    client: TestClient, board: dict[str, int], store: Store, project: Project
) -> None:
    """A board write moves board_mark and leaves latest_event_id alone."""
    del board
    before = _get(client, "/changes")
    _send(store, project, UI, "api", "reply")
    after = _get(client, "/changes")
    assert after["latest_event_id"] == before["latest_event_id"]
    assert after["board_mark"] != before["board_mark"]


def test_free_a_seat(
    client: TestClient, launch: Any, board: dict[str, int], store: Store
) -> None:
    """Freeing answers with the board: the seat left, its messages kept, and
    no event written, as for every board write."""
    events = _event_count(store)
    response = _free(client, launch.origin, board["api"], {"holder": holder_of(API)})
    assert response.status_code == 200, response.text
    seats = {seat["label"]: seat for seat in response.json()["seats"]}
    assert seats["api"]["left_at"] is not None
    assert seats["api"]["unread"] == 0
    assert len(response.json()["messages"]) == 3
    assert _event_count(store) == events


def _event_count(store: Store) -> int:
    with store.read() as conn:
        return int(conn.execute("SELECT count(*) FROM event").fetchone()[0])


def test_free_refuses_a_taken_over_seat(
    client: TestClient,
    launch: Any,
    board: dict[str, int],
    store: Store,
    project: Project,
) -> None:
    """A holder that no longer matches is a 409 and the new holder stays."""
    seen = holder_of(API)
    goal_id = store.conn.execute(
        "SELECT id FROM item WHERE project_id = ? AND key = 'goal-1'", (project.id,)
    ).fetchone()[0]
    join(
        store,
        project.id,
        SeatRequest(
            goal_id=goal_id, label="api", session="session-new-0001", client=Client.CODE
        ),
    )
    response = _free(client, launch.origin, board["api"], {"holder": seen})
    assert response.status_code == 409
    assert response.json()["error"] == "SeatChangedError"
    assert "api" in response.json()["message"]
    seats = {seat["label"]: seat for seat in _get(client, "/board")["seats"]}
    assert seats["api"]["left_at"] is None


def test_free_refuses_a_left_seat(
    client: TestClient, launch: Any, board: dict[str, int]
) -> None:
    """docs already left: 409, not a second leave."""
    response = _free(client, launch.origin, board["docs"], {"holder": holder_of(DOCS)})
    assert response.status_code == 409
    assert response.json()["error"] == "SeatChangedError"


# (seat label, or a raw id; body; expected status)
BAD_FREES: list[tuple[str | int, dict[str, Any], int]] = [
    (9999, {"holder": "0" * 12}, 404),
    ("api", {"holder": "short"}, 422),
    ("api", {"holder": "Z" * 12}, 422),
    ("api", {"holder": "0" * 12, "extra": 1}, 422),
    ("api", {}, 422),
]


@pytest.mark.parametrize("case", BAD_FREES)
def test_free_refuses_bad_requests(
    client: TestClient,
    launch: Any,
    board: dict[str, int],
    case: tuple[str | int, dict[str, Any], int],
) -> None:
    """Unknown seats and malformed holders change nothing."""
    seat, body, status = case
    seat_id = board[seat] if isinstance(seat, str) else seat
    response = _free(client, launch.origin, seat_id, body)
    assert response.status_code == status, response.text
    labels = [
        s["label"] for s in _get(client, "/board")["seats"] if s["left_at"] is None
    ]
    assert labels == ["api", "ui", "late"]


def test_free_needs_a_numeric_seat_and_the_served_origin(
    client: TestClient, launch: Any, board: dict[str, int]
) -> None:
    """A non-numeric seat matches no write route; another origin is refused."""
    assert _free(client, launch.origin, "api", {"holder": "0" * 12}).status_code == 405
    foreign = _free(
        client, "http://evil.example", board["api"], {"holder": holder_of(API)}
    )
    assert foreign.status_code == 403
    seats = {seat["label"]: seat for seat in _get(client, "/board")["seats"]}
    assert seats["api"]["left_at"] is None
