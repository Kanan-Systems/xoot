"""lanes_get, timetable_get and time_goal_set over stdio."""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from mcp import ClientSession

from xoot.models.event.actor import Actor
from xoot.models.item.item import Item
from xoot.models.planning.lane_change import LaneChange
from xoot.models.project.project import Project
from xoot.services.lane_service import set_lane
from xoot.store.store import Store

P = {"project": "xo"}
BATCH = "goal-1/batch-1"


def test_planning_tools(
    harness: Any,
    store: Store,
    project: Project,
    work_tree: tuple[Item, ...],
    user: Actor,
) -> None:
    """A lane is read, a date set, moved, listed in the brief and cleared."""
    set_lane(
        store, project.id, LaneChange(label="lane1", queue=(work_tree[0].id,)), user
    )
    today = date.today()
    soon, later = (str(today + timedelta(days=n)) for n in (2, 9))

    async def scenario(client: ClientSession) -> dict[str, Any]:
        ok: Callable = harness.ok
        seen = {"lanes": await ok(client, "lanes_get", **P)}
        seen["set"] = await ok(client, "time_goal_set", **P, key=BATCH, due=soon)
        seen["moved"] = await ok(client, "time_goal_set", **P, key=BATCH, due=later)
        seen["brief"] = await ok(client, "brief_get", **P)
        seen["refused"] = await harness.error(
            client, "time_goal_set", **P, key=BATCH, due=soon, start=later
        )
        seen["bad"] = await harness.error(
            client, "time_goal_set", **P, key=BATCH, due="secret-text"
        )
        await ok(client, "time_goal_set", **P, key=BATCH, due=None)
        seen["cleared"] = await ok(client, "timetable_get", **P)
        return seen

    seen = harness.run(scenario)
    assert seen["lanes"]["lanes"][0]["now"]["key"] == BATCH
    assert seen["set"]["entries"][0]["status"] == "due_soon"
    entry = seen["moved"]["entries"][0]
    assert (entry["moves"], entry["first_due"], entry["days_left"]) == (1, soon, 9)
    assert seen["brief"]["timetable"] == seen["moved"]["entries"]
    assert seen["brief"]["lanes"] == seen["lanes"]["lanes"]
    assert "PlanningError: goal-1/batch-1 would start on" in seen["refused"]
    assert "due" in seen["bad"] and "secret-text" not in seen["bad"]
    assert not seen["cleared"]["entries"]
