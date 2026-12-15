"""
Seats on the shared board: joining, moving, taking a label over, switching
labels, leaving, and the goal relations a seat records.
"""

from collections.abc import Callable

import pytest

from xoot.exceptions.board_error import BoardError
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.relation_kind import RelationKind
from xoot.models.board.seat_request import SeatRequest
from xoot.models.event.client import Client
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.project.project import Project
from xoot.repositories.board import relation_db, seat_db
from xoot.services.board_seats import join, leave
from xoot.store.store import Store

BACKEND = "session-backend-1"
FRONTEND = "session-frontend-1"


@pytest.fixture(name="goals")
def fixture_goals(
    project: Project, make_item: Callable[..., Item]
) -> tuple[Item, Item]:
    """Two goals of the project: the API and the UI."""
    return (
        make_item(project, ItemKind.GOAL, title="API"),
        make_item(project, ItemKind.GOAL, title="UI"),
    )


def seat_on(
    goal: Item,
    label: str,
    session: str,
    relations: tuple[RelationDraft, ...] = (),
) -> SeatRequest:
    """A request to seat a session on a goal."""
    return SeatRequest(
        goal_id=goal.id,
        label=label,
        session=session,
        client=Client.CODE,
        relations=relations,
    )


def test_join_seats_a_session_on_a_goal(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """A new seat holds its goal, label and session, and is active."""
    result = join(store, project.id, seat_on(goals[0], "backend", BACKEND))
    assert (result.seat.goal_item_id, result.seat.label) == (goals[0].id, "backend")
    assert result.seat.left_at is None
    assert (result.took_over, result.left) == (False, None)
    with store.read() as conn:
        assert [s.id for s in seat_db.active(conn, project.id)] == [result.seat.id]


def test_joining_again_moves_the_same_seat(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """The same session and label on another goal keeps the seat's id."""
    first = join(store, project.id, seat_on(goals[0], "backend", BACKEND)).seat
    moved = join(store, project.id, seat_on(goals[1], "backend", BACKEND)).seat
    assert moved.id == first.id
    assert moved.goal_item_id == goals[1].id


def test_a_new_session_takes_a_seated_label_over(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """The label is a role: a new conversation replaces the old one in it."""
    first = join(store, project.id, seat_on(goals[0], "backend", BACKEND)).seat
    result = join(store, project.id, seat_on(goals[0], "backend", "session-backend-2"))
    assert result.took_over is True
    assert result.seat.id == first.id
    assert result.seat.session == "session-backend-2"
    with store.read() as conn:
        assert seat_db.by_session(conn, project.id, BACKEND) is None


def test_switching_labels_leaves_the_old_seat(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """A session holds one seat: taking a held label frees its own."""
    mine = join(store, project.id, seat_on(goals[0], "backend", BACKEND)).seat
    held = join(store, project.id, seat_on(goals[1], "frontend", FRONTEND)).seat
    result = join(store, project.id, seat_on(goals[1], "frontend", BACKEND))
    assert result.seat.id == held.id
    assert result.left is not None and result.left.id == mine.id
    with store.read() as conn:
        assert [s.label for s in seat_db.active(conn, project.id)] == ["frontend"]


def test_renaming_keeps_the_seat(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """A free label just renames the session's seat."""
    first = join(store, project.id, seat_on(goals[0], "backend", BACKEND)).seat
    renamed = join(store, project.id, seat_on(goals[0], "api", BACKEND)).seat
    assert (renamed.id, renamed.label) == (first.id, "api")


def test_leave_frees_the_label(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """A left seat keeps its row; its label can be seated again, as a new seat."""
    first = join(store, project.id, seat_on(goals[0], "backend", BACKEND)).seat
    left = leave(store, project.id, BACKEND)
    assert left.left_at is not None
    again = join(store, project.id, seat_on(goals[0], "backend", FRONTEND)).seat
    assert again.id != first.id
    with pytest.raises(BoardError, match="holds no seat"):
        leave(store, project.id, BACKEND)


def test_all_is_reserved(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """No seat may be called all: that addresses every seat."""
    with pytest.raises(BoardError, match="reserved"):
        join(store, project.id, seat_on(goals[0], "all", BACKEND))


def test_a_seat_sits_on_a_goal_only(
    store: Store,
    project: Project,
    goals: tuple[Item, Item],
    make_item: Callable[..., Item],
) -> None:
    """A batch is not a goal; nothing is written."""
    batch = make_item(project, ItemKind.BATCH, parent_id=goals[0].id)
    with pytest.raises(BoardError, match="is not a goal"):
        join(store, project.id, seat_on(batch, "backend", BACKEND))
    with store.read() as conn:
        assert not seat_db.active(conn, project.id)


def test_relations_are_recorded_and_replaced(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """The same pair and kind again replaces the reason; another kind adds a row."""
    api, ui = goals
    depends = RelationDraft(
        to_item_id=ui.id, kind=RelationKind.SHARES_CONTRACT, reason="the JSON shape"
    )
    join(store, project.id, seat_on(api, "backend", BACKEND, (depends,)))
    newer = depends.model_copy(update={"reason": "the JSON shape, v2"})
    blocks = RelationDraft(
        to_item_id=ui.id, kind=RelationKind.BLOCKS, reason="ships first"
    )
    result = join(store, project.id, seat_on(api, "backend", BACKEND, (newer, blocks)))
    assert len(result.relations) == 2
    with store.read() as conn:
        stored = relation_db.of_project(conn, project.id)
    assert [(r.kind, r.reason) for r in stored] == [
        (RelationKind.SHARES_CONTRACT, "the JSON shape, v2"),
        (RelationKind.BLOCKS, "ships first"),
    ]
    assert {(r.from_item_id, r.to_item_id) for r in stored} == {(api.id, ui.id)}


def test_a_goal_cannot_relate_to_itself(
    store: Store, project: Project, goals: tuple[Item, Item]
) -> None:
    """A self-relation is refused and the seat is not taken either."""
    selfish = RelationDraft(
        to_item_id=goals[0].id, kind=RelationKind.RELATED, reason="same"
    )
    with pytest.raises(BoardError, match="itself"):
        join(store, project.id, seat_on(goals[0], "backend", BACKEND, (selfish,)))
    with store.read() as conn:
        assert not seat_db.active(conn, project.id)


def test_seats_are_per_project(
    store: Store,
    project: Project,
    other_project: Project,
    goals: tuple[Item, Item],
    make_item: Callable[..., Item],
) -> None:
    """One label and session can be seated in two projects at once."""
    elsewhere = make_item(other_project, ItemKind.GOAL)
    join(store, project.id, seat_on(goals[0], "backend", BACKEND))
    join(store, other_project.id, seat_on(elsewhere, "backend", BACKEND))
    with store.read() as conn:
        assert len(seat_db.active(conn, project.id)) == 1
        assert len(seat_db.active(conn, other_project.id)) == 1
