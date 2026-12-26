"""The hook's lane and timetable lines."""

from collections.abc import Callable
from datetime import date, timedelta

from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.actor import Actor
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.planning.lane_change import LaneChange
from xoot.models.project.project import Project
from xoot.services.board_notice import (
    SESSION_START,
    USER_PROMPT_SUBMIT,
    notice_lines,
)
from xoot.services.board_seats import join
from xoot.services.lane_service import set_lane
from xoot.services.timetable_service import set_time_goal
from xoot.store.store import Store

SESSION = "session-lane-0001"
SECRET = "planning-secret-51c0"


def _lines(store: Store, event: str) -> list[str]:
    with store.read() as conn:
        found = notice_lines(conn, event, SESSION, "/work/xoot")
    return [line for line in found if "board token" not in line]


def test_a_lane_seat_hears_its_assignment_on_every_prompt(
    store: Store, project: Project, make_item: Callable[..., Item], user: Actor
) -> None:
    """Now and next, then paused, then used up; keys only, never text."""
    first = make_item(project, ItemKind.GOAL, title=SECRET)
    second = make_item(project, ItemKind.GOAL, title=SECRET)
    request = SeatRequest(
        goal_id=first.id, label="lane2-build", session=SESSION, client=Client.CODE
    )
    join(store, project.id, request)
    assert not _lines(store, USER_PROMPT_SUBMIT)

    def change(**fields: object) -> list[str]:
        asked = LaneChange.model_validate({"label": "lane2", **fields})
        set_lane(store, project.id, asked, user)
        return _lines(store, USER_PROMPT_SUBMIT)

    assert change(queue=(first.id, second.id), note=SECRET, repos=SECRET) == [
        "xoot lane: lane2 is on goal-1, then goal-2."
    ]
    assert _lines(store, SESSION_START) == _lines(store, USER_PROMPT_SUBMIT)
    assert change(enabled=False) == [
        "xoot lane: lane2 is paused by the user; start nothing new."
    ]
    assert change(enabled=True, queue=()) == [
        "xoot lane: lane2 has no open work left in its queue; ask the user "
        "what comes next."
    ]


def test_due_dates_are_counted_at_the_start_only(
    store: Store, project: Project, make_item: Callable[..., Item]
) -> None:
    """Late and due soon are named; a far date alone says nothing."""
    today = date.today()
    far = make_item(project, ItemKind.GOAL, title=SECRET)
    set_time_goal(store, far.id, today + timedelta(days=30))
    assert not _lines(store, SESSION_START)
    for offset in (-2, 0, 2):
        item = make_item(project, ItemKind.GOAL, title=SECRET)
        set_time_goal(store, item.id, today + timedelta(days=offset))
    assert _lines(store, SESSION_START) == [
        "xoot timetable: 1 late, 2 due soon. Call timetable_get to list them."
    ]
    assert not _lines(store, USER_PROMPT_SUBMIT)
