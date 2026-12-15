"""
Freeing a seat from the dashboard, and the board mark its live refresh
polls: it moves on every board change, row rewrites included, and on
nothing else.
"""

from collections.abc import Callable

import pytest

from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.seat_changed_error import SeatChangedError
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.relation_kind import RelationKind
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.repositories.board import seat_db
from xoot.services.board_messages import ack, post
from xoot.services.board_overview import MARK_LENGTH, board_mark
from xoot.services.board_seats import HOLDER_LENGTH, free, holder_of, join, leave
from xoot.store.store import Store

API = "session-api-0001"
UI = "session-ui-00001"
NEW = "session-new-0001"


def mark(store: Store, project: Project) -> str:
    """The project's current board mark."""
    with store.read() as conn:
        return board_mark(conn, project.id)


def seat_on(
    store: Store,
    project: Project,
    goal: Item,
    label: str,
    session: str,
    **extra: object,
) -> int:
    """Join and return the seat id."""
    request = SeatRequest(
        goal_id=goal.id, label=label, session=session, client=Client.CODE, **extra
    )
    return join(store, project.id, request).seat.id


@pytest.fixture(name="goals")
def fixture_goals(
    project: Project, make_item: Callable[..., Item]
) -> tuple[Item, Item]:
    """Two goals to seat on and relate."""
    return make_item(project, ItemKind.GOAL), make_item(project, ItemKind.GOAL)


def test_holder_hides_the_session() -> None:
    """A fixed-length hex fingerprint, the same for the same session only."""
    holder = holder_of(API)
    assert len(holder) == HOLDER_LENGTH
    assert int(holder, 16) >= 0
    assert API not in holder
    assert holder == holder_of(API) != holder_of(UI)


def test_free_leaves_the_seat(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """The seat leaves as with board_leave, and its label is free again."""
    seat_id = seat_on(store, project, goals[0], "api", API)
    freed = free(store, project.id, seat_id, holder_of(API))
    assert freed.left_at is not None
    seat_on(store, project, goals[0], "api", NEW)
    with store.read() as conn:
        assert seat_db.by_label(conn, project.id, "api").session == NEW


def test_free_refuses_a_seat_taken_over_since(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """After a takeover the old holder no longer matches; nothing changes."""
    seat_id = seat_on(store, project, goals[0], "api", API)
    seen = holder_of(API)
    seat_on(store, project, goals[1], "api", NEW)
    with pytest.raises(SeatChangedError, match="held by another conversation"):
        free(store, project.id, seat_id, seen)
    with store.read() as conn:
        assert seat_db.get(conn, seat_id).left_at is None


def test_free_refuses_a_left_seat(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """Freeing twice is refused rather than silently repeated."""
    seat_id = seat_on(store, project, goals[0], "api", API)
    leave(store, project.id, API)
    with pytest.raises(SeatChangedError, match="already left"):
        free(store, project.id, seat_id, holder_of(API))


def test_free_refuses_another_projects_seat(
    store: Store,
    project: Project,
    other_project: Project,
    make_item: Callable[..., Item],
) -> None:
    """A seat id of another project is not found, not freed."""
    goal = make_item(other_project, ItemKind.GOAL)
    seat_id = seat_on(store, other_project, goal, "api", API)
    with pytest.raises(NotFoundError):
        free(store, project.id, seat_id, holder_of(API))
    with pytest.raises(NotFoundError):
        free(store, project.id, 9999, holder_of(API))


def test_mark_is_stable_without_changes(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """Same board, same mark; an empty board has one too."""
    empty = mark(store, project)
    assert len(empty) == MARK_LENGTH
    seat_on(store, project, goals[0], "api", API)
    assert mark(store, project) == mark(store, project) != empty


def test_mark_moves_on_every_board_change(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """Join, post, read, relate, re-relate, take over, leave: each moves it."""
    first, second = goals
    seen = [mark(store, project)]

    def moved() -> None:
        now = mark(store, project)
        assert now not in seen
        seen.append(now)

    seat_on(store, project, first, "api", API)
    moved()
    seat_on(store, project, second, "ui", UI)
    moved()
    sent = post(
        store, project.id, API, MessageRequest(to_label="ui", title="t", body="b")
    )
    moved()
    ack(store, project.id, UI, [sent.id])
    moved()
    relation = RelationDraft(
        to_item_id=second.id, kind=RelationKind.SHARES_CONTRACT, reason="api shape"
    )
    seat_on(store, project, first, "api", API, relations=(relation,))
    moved()
    reworded = relation.model_copy(update={"reason": "api shape v2"})
    seat_on(store, project, first, "api", API, relations=(reworded,))
    moved()
    seat_on(store, project, first, "api", NEW)
    moved()
    leave(store, project.id, UI)
    moved()


def test_mark_is_per_project(
    store: Store,
    project: Project,
    other_project: Project,
    make_item: Callable[..., Item],
) -> None:
    """Another project's board never moves this one's mark."""
    before = mark(store, project)
    seat_on(store, other_project, make_item(other_project, ItemKind.GOAL), "api", API)
    assert mark(store, project) == before
