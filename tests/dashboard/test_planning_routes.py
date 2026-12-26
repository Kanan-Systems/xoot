"""
The Lanes and Timeline tabs' API: what each lane is on, changes the user
makes there (refused when the lane changed meanwhile), dates set, moved and
cleared, and the planning mark that tells an open page to refresh.
"""

import json
from datetime import date
from typing import Any

import pytest
from starlette.testclient import TestClient

from xoot.models.board.message_request import MessageRequest
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.actor import Actor
from xoot.models.event.client import Client
from xoot.models.planning.lane_change import LaneChange
from xoot.models.project.project import Project
from xoot.services.board_messages import post
from xoot.services.board_seats import join
from xoot.services.lane_service import set_lane
from xoot.services.planning_mark import planning_mark
from xoot.services.timetable_service import set_time_goal
from xoot.store.store import Store

BASE = "/api/v1/projects/xoot"
BATCH = "goal-1/batch-1"


@pytest.fixture(name="lane")
def fixture_lane(store: Store, project: Project, user: Actor, seeded: Any) -> str:
    """lane1 on the seeded batch, whose only subtask is done."""
    change = LaneChange(label="lane1", repos="xoot", queue=(seeded.batch.id,))
    set_lane(store, project.id, change, user)
    return "lane1"


def _get(client: TestClient, path: str) -> Any:
    response = client.get(f"{BASE}{path}")
    assert response.status_code == 200, response.text
    return response.json()


def _patch(client: TestClient, launch: Any, path: str, body: Any) -> Any:
    return client.patch(
        f"{BASE}{path}",
        content=json.dumps(body),
        headers={"origin": launch.origin, "content-type": "application/json"},
    )


def _seen(client: TestClient) -> str:
    return str(_get(client, "/lanes")["lanes"][0]["updated_at"])


def test_no_lanes(client: TestClient, project: Project) -> None:
    """A project without lanes has an empty list."""
    del project
    assert _get(client, "/lanes") == {"project": "xoot", "lanes": []}


def test_a_lane_with_its_seats(
    client: TestClient, store: Store, project: Project, seeded: Any, lane: str
) -> None:
    """Now, progress, open backlog, and only the seats under its label."""
    for number, label in enumerate((lane, f"{lane}-build", "other"), start=1):
        request = SeatRequest(
            goal_id=seeded.goal.id,
            label=label,
            session=f"session-000{number}",
            client=Client.CODE,
        )
        join(store, project.id, request)
    message = MessageRequest(to_label=f"{lane}-build", title="t", body="b")
    post(store, project.id, "session-0001", message)
    (shown,) = _get(client, "/lanes")["lanes"]
    assert shown["label"] == lane
    assert [step["key"] for step in shown["steps"]] == [BATCH]
    assert shown["progress"] == "1 of 1 done"
    assert shown["open_backlog"] == 1
    assert shown["seats"] == [
        {"label": lane, "unread": 0},
        {"label": f"{lane}-build", "unread": 1},
    ]


def test_change_a_lane(client: TestClient, launch: Any, lane: str) -> None:
    """Pausing keeps the queue; a new queue replaces it, in order."""
    paused = _patch(
        client, launch, f"/lanes/{lane}", {"seen": _seen(client), "enabled": False}
    )
    assert paused.status_code == 200, paused.text
    (shown,) = paused.json()["lanes"]
    assert (shown["enabled"], shown["repos"]) == (False, "xoot")
    assert [item["key"] for item in shown["queue"]] == [BATCH]
    queue = [f"{BATCH}/backlog-1", "goal-1"]
    changed = _patch(
        client, launch, f"/lanes/{lane}", {"seen": _seen(client), "queue": queue}
    )
    (shown,) = changed.json()["lanes"]
    assert [item["key"] for item in shown["queue"]] == queue
    assert shown["enabled"] is False


def test_a_lane_changed_meanwhile_is_not_overwritten(
    client: TestClient, launch: Any, store: Store, project: Project, user: Actor
) -> None:
    """A page that shows an older lane cannot replace its queue."""
    set_lane(store, project.id, LaneChange(label="lane1"), user)
    seen = _seen(client)
    set_lane(store, project.id, LaneChange(label="lane1", note="new"), user)
    body = {"seen": seen, "queue": []}
    refused = _patch(client, launch, "/lanes/lane1", body)
    assert refused.status_code == 409
    assert refused.json()["error"] == "LaneChangedError"
    assert _get(client, "/lanes")["lanes"][0]["note"] == "new"


def test_an_overlap_is_refused_with_both_keys(
    client: TestClient, launch: Any, store: Store, project: Project, user: Actor,
    lane: str,
) -> None:  # fmt: skip
    # pylint: disable=too-many-arguments,too-many-positional-arguments
    """The refusal names the item and the lane that has it."""
    del lane
    set_lane(store, project.id, LaneChange(label="lane2"), user)
    seen = _get(client, "/lanes")["lanes"][1]["updated_at"]
    body = {"seen": seen, "queue": [f"{BATCH}/subtask-1"]}
    refused = _patch(client, launch, "/lanes/lane2", body)
    assert refused.status_code == 422
    assert refused.json()["message"] == (
        f"{BATCH}/subtask-1 overlaps {BATCH}, already in the queue of lane1"
    )


@pytest.mark.parametrize(
    ("label", "body", "status"),
    [
        ("lane1", {"seen": "x"}, 422),
        ("lane1", {"queue": []}, 422),
        ("lane1", {"seen": "x", "enabled": None}, 422),
        ("lane1", {"seen": "x", "queue": ["goal-1"] * 51}, 422),
        ("lane1", {"seen": "x", "note": "n"}, 422),
        ("lane1", {"seen": "x", "queue": ["goal-99"]}, 404),
        ("lane9", {"seen": "x", "enabled": True}, 404),
        ("Not a label", {"seen": "x", "enabled": True}, 422),
    ],
)
def test_bad_lane_changes(  # pylint: disable=too-many-arguments
    client: TestClient,
    launch: Any,
    *,
    lane: str,
    label: str,
    body: dict[str, Any],
    status: int,
) -> None:
    """Refused, and the lane stays as it was: the tab never creates one."""
    before = _get(client, "/lanes")
    assert before["lanes"][0]["label"] == lane
    assert _patch(client, launch, f"/lanes/{label}", body).status_code == status
    assert _get(client, "/lanes") == before


def test_dates_set_moved_and_cleared(
    client: TestClient, launch: Any, seeded: Any
) -> None:
    """Both dates are stored as sent; a missing start clears the stored one."""
    path = f"/timetable/{seeded.batch.key}"
    body = {"due": "2027-01-10", "start": "2027-01-01"}
    (entry,) = _patch(client, launch, path, body).json()["entries"]
    assert {name: entry[name] for name in body} == body
    assert entry["moves"] == 0
    (entry,) = _patch(client, launch, path, {"due": "2027-01-20"}).json()["entries"]
    assert (entry["start"], entry["first_due"], entry["moves"]) == (
        None,
        "2027-01-10",
        1,
    )
    assert _patch(client, launch, path, {"due": None}).json()["entries"] == []


def test_an_undone_move_is_not_counted(
    client: TestClient, launch: Any, seeded: Any
) -> None:
    """A slip of the mouse leaves no trace: the date and the count are back."""
    path = f"/timetable/{seeded.batch.key}"
    _patch(client, launch, path, {"due": "2027-01-10"})
    _patch(client, launch, path, {"due": "2027-01-20"})
    body = {"due": "2027-01-10", "undo": True}
    for _ in range(2):
        (entry,) = _patch(client, launch, path, body).json()["entries"]
        assert (entry["due"], entry["moves"]) == ("2027-01-10", 0)


def test_closed_items_are_listed(client: TestClient, store: Store, seeded: Any) -> None:
    """The page folds finished items itself, so the API sends them."""
    set_time_goal(store, seeded.subtask.id, date(2020, 1, 1))
    (entry,) = _get(client, "/timetable")["entries"]
    assert (entry["key"], entry["status"]) == (seeded.subtask.key, "missed")


@pytest.mark.parametrize(
    ("key", "body", "status"),
    [
        ("goal-1", {}, 422),
        ("goal-1", {"due": "tomorrow"}, 422),
        ("goal-1", {"due": 1798761600}, 422),
        ("goal-1", {"due": None, "start": "2027-01-01"}, 422),
        ("goal-1", {"due": "2027-01-01", "start": "2027-01-02"}, 422),
        ("goal-99", {"due": "2027-01-01"}, 404),
    ],
)
def test_bad_dates(  # pylint: disable=too-many-arguments
    client: TestClient,
    launch: Any,
    *,
    seeded: Any,
    key: str,
    body: dict[str, Any],
    status: int,
) -> None:
    """Refused, and nothing is stored."""
    del seeded
    assert _patch(client, launch, f"/timetable/{key}", body).status_code == status
    assert _get(client, "/timetable")["entries"] == []


def test_changes_carry_the_planning_mark(
    client: TestClient, launch: Any, lane: str
) -> None:
    """Lane and date writes move the mark and no event id."""
    marks = [_get(client, "/changes")]
    _patch(client, launch, f"/lanes/{lane}", {"seen": _seen(client), "queue": []})
    marks.append(_get(client, "/changes"))
    _patch(client, launch, "/timetable/goal-1", {"due": "2027-01-01"})
    marks.append(_get(client, "/changes"))
    assert len({mark["planning_mark"] for mark in marks}) == 3
    assert len({mark["latest_event_id"] for mark in marks}) == 1


def test_the_mark_changes_at_midnight(store: Store, project: Project) -> None:
    """Days left change with the day, so an open page must refresh."""
    with store.read() as conn:
        days = [
            planning_mark(conn, project.id, date(2027, 1, day)) for day in (1, 1, 2)
        ]
    assert days[0] == days[1] != days[2]
