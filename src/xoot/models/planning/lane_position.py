"""Where a lane stands: its queue and what that makes current."""

from pydantic import BaseModel, ConfigDict

from xoot.models.item.item import Item
from xoot.models.planning.lane import Lane


class LanePosition(BaseModel):
    """
    A lane, its queued items in order, and the open work they lead to:
    steps[0] is what the lane works on now, steps[1] what comes next. No
    steps means the queue is used up (or was never filled).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    lane: Lane
    queue: tuple[Item, ...]
    steps: tuple[Item, ...]
