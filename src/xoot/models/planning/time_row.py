"""One row of a project's timetable."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.item.item import Item
from xoot.models.planning.time_goal import TimeGoal
from xoot.models.planning.time_status import TimeStatus


class TimeRow(BaseModel):
    """
    An item with its time goal and how it stands today. done_on is the local
    date it was closed. children_done of children_total counts the batches of
    a goal or the subtasks of a batch, dropped ones left out. later_than is
    the key of an item above this one that is due earlier.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    item: Item
    goal: TimeGoal
    status: TimeStatus
    done_on: date | None
    children_done: int = Field(ge=0)
    children_total: int = Field(ge=0)
    later_than: str | None
