"""
Lanes: the current item follows the items' states, two lanes never share
work, and only the user changes one.
"""

from collections.abc import Callable

import pytest

from xoot.exceptions.cross_project_error import CrossProjectError
from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.planning_error import PlanningError
from xoot.models.event.actor import Actor
from xoot.models.event.write_context import WriteContext
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.item.item_update import ItemUpdate
from xoot.models.planning.lane import Lane
from xoot.models.planning.lane_change import LaneChange
from xoot.models.project.project import Project
from xoot.services.backlog_service import cover
from xoot.services.item_service import get_item, update_item
from xoot.services.lane_reads import lane_for_seat, lane_positions
from xoot.services.lane_service import remove_lane, set_lane
from xoot.store.store import Store

type Queue = Callable[..., Lane]
type Steps = Callable[[str], list[str]]
type Finish = Callable[[Item], None]


@pytest.fixture(name="queue")
def fixture_queue(store: Store, project: Project, user: Actor) -> Queue:
    """Factory: set a lane's queue as the user."""

    def run(label: str, *items: Item) -> Lane:
        change = LaneChange(label=label, queue=tuple(item.id for item in items))
        return set_lane(store, project.id, change, user)

    return run


@pytest.fixture(name="steps")
def fixture_steps(store: Store, project: Project) -> Steps:
    """Factory: the keys a lane works through from here on."""

    def run(label: str) -> list[str]:
        with store.read() as conn:
            positions = lane_positions(conn, project.id)
        found = next(p for p in positions if p.lane.label == label)
        return [item.key for item in found.steps]

    return run


@pytest.fixture(name="finish")
def fixture_finish(store: Store, ctx: WriteContext) -> Finish:
    """Factory: set an item done at its current version."""

    def run(item: Item) -> None:
        version = get_item(store, item.id).version
        update_item(store, item.id, version, ItemUpdate(state="done"), ctx)

    return run


@pytest.fixture(name="work")
def fixture_work(project: Project, make_item: Callable[..., Item]) -> list[Item]:
    """goal-1 with three batches, each with one subtask: [goal, b1, t1, ...]."""
    goal = make_item(project, ItemKind.GOAL, title="goal")
    items = [goal]
    for name in ("one", "two", "three"):
        batch = make_item(project, ItemKind.BATCH, title=name, parent_id=goal.id)
        items += [
            batch,
            make_item(project, ItemKind.SUBTASK, title=name, parent_id=batch.id),
        ]
    return items


def test_a_closed_batch_is_never_current(
    queue: Queue, steps: Steps, finish: Finish, work: list[Item]
) -> None:
    """Completing batch-1 moves the lane on with no write to the lane."""
    queue("lane1", work[1], work[3])
    assert steps("lane1") == ["goal-1/batch-1", "goal-1/batch-2"]
    finish(work[2])
    assert steps("lane1") == ["goal-1/batch-2"]
    finish(work[4])
    assert not steps("lane1")


def test_a_reopened_batch_is_current_again(  # pylint: disable=too-many-arguments
    store: Store,
    ctx: WriteContext,
    *,
    queue: Queue,
    steps: Steps,
    finish: Finish,
    work: list[Item],
) -> None:
    """The lane follows the states both ways."""
    queue("lane1", work[1], work[3])
    finish(work[2])
    task = get_item(store, work[2].id)
    update_item(store, task.id, task.version, ItemUpdate(state="open"), ctx)
    assert steps("lane1") == ["goal-1/batch-1", "goal-1/batch-2"]


def test_a_goal_leaves_out_what_another_lane_has(
    queue: Queue, steps: Steps, work: list[Item]
) -> None:
    """A batch, or a subtask inside one, in lane2's queue is not lane1's."""
    queue("lane1", work[0])
    assert steps("lane1") == [f"goal-1/batch-{n}" for n in (1, 2, 3)]
    queue("lane2", work[1], work[4])
    assert steps("lane1") == ["goal-1/batch-3"]


def test_a_goal_without_open_batches_stands_for_itself(
    project: Project, make_item: Callable[..., Item], queue: Queue, steps: Steps
) -> None:
    """A goal not planned yet is the work: planning it."""
    queue("lane1", make_item(project, ItemKind.GOAL, title="new"))
    assert steps("lane1") == ["goal-1"]


def test_a_batch_beside_its_goal_is_listed_once(
    queue: Queue, steps: Steps, work: list[Item]
) -> None:
    """Queueing batch-2 then the goal means: that batch first."""
    queue("lane1", work[3], work[0])
    assert steps("lane1") == [f"goal-1/batch-{n}" for n in (2, 1, 3)]


def test_covered_backlog_leads_to_its_subtask(  # pylint: disable=too-many-arguments
    store: Store,
    ctx: WriteContext,
    capture_on: Callable[..., Item],
    *,
    queue: Queue,
    steps: Steps,
    work: list[Item],
) -> None:
    """Covering closes the item but not the work."""
    found = capture_on(work[1])
    queue("lane1", found)
    assert steps("lane1") == ["goal-1/batch-1/backlog-1"]
    cover(store, found.id, None, ctx)
    assert steps("lane1") == ["goal-1/batch-1/subtask-2"]


def test_two_lanes_cannot_queue_the_same_work(
    queue: Queue, steps: Steps, work: list[Item]
) -> None:
    """The same item, or a batch and its inside, is refused and rolled back."""
    queue("lane1", work[1])
    queue("lane2", work[4])
    for items in ((work[1],), (work[2],)):
        with pytest.raises(PlanningError, match="already in the queue of lane1"):
            queue("lane2", *items)
    with pytest.raises(PlanningError, match="already in the queue of lane2"):
        queue("lane3", work[3])
    with pytest.raises(PlanningError, match="goal-1 is in the queue twice"):
        queue("lane2", work[0], work[0])
    assert steps("lane2") == ["goal-1/batch-2/subtask-1"]


def test_unset_fields_keep_their_value(
    store: Store, project: Project, user: Actor, queue: Queue, work: list[Item]
) -> None:
    """Changing one field leaves the others and the queue alone."""
    queue("lane1", work[1])
    set_lane(store, project.id, LaneChange(label="lane1", note="no prod"), user)
    lane = set_lane(store, project.id, LaneChange(label="lane1", enabled=False), user)
    assert (lane.note, lane.repos, lane.enabled) == ("no prod", "", False)
    with store.read() as conn:
        assert [i.id for i in lane_positions(conn, project.id)[0].queue] == [work[1].id]


def test_claude_may_not_change_a_lane(
    store: Store, project: Project, claude: Actor, queue: Queue, row_counts: Callable
) -> None:
    """A conversation cannot reassign or remove a lane."""
    queue("lane1")
    before = row_counts()
    with pytest.raises(PlanningError, match="only the user"):
        set_lane(store, project.id, LaneChange(label="lane2"), claude)
    with pytest.raises(PlanningError, match="only the user"):
        remove_lane(store, project.id, "lane1", claude)
    assert row_counts() == before


def test_items_of_another_project_are_refused(
    other_project: Project, make_item: Callable[..., Item], queue: Queue
) -> None:
    """A queue holds the project's own items only."""
    with pytest.raises(CrossProjectError):
        queue("lane1", make_item(other_project, ItemKind.GOAL, title="theirs"))


def test_remove_keeps_the_items(
    store: Store, project: Project, user: Actor, queue: Queue, work: list[Item]
) -> None:
    """The lane goes with its queue; removing it again finds nothing."""
    queue("lane1", work[1])
    remove_lane(store, project.id, "lane1", user)
    assert get_item(store, work[1].id).state == "open"
    with pytest.raises(NotFoundError):
        remove_lane(store, project.id, "lane1", user)


def test_seat_labels_find_their_lane(
    store: Store, project: Project, queue: Queue
) -> None:
    """The label itself or label-role, never a mere prefix; longest wins."""
    for label in ("lane1", "api", "api-v2"):
        queue(label)
    with store.read() as conn:
        positions = lane_positions(conn, project.id)
    found = {
        seat: None if lane is None else lane.lane.label
        for seat in ("lane1", "lane1-build", "lane10", "api-v2-build", "api-build")
        for lane in [lane_for_seat(positions, seat)]
    }
    assert found == {
        "lane1": "lane1",
        "lane1-build": "lane1",
        "lane10": None,
        "api-v2-build": "api-v2",
        "api-build": "api",
    }
