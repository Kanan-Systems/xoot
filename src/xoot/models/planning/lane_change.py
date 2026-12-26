"""Input for creating or changing a lane."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.board.board_fields import SeatLabel
from xoot.models.fields import Id
from xoot.models.planning.lane import LaneNote, LaneRepos

QUEUE_MAX = 50


class LaneChange(BaseModel):
    """
    The lane's label and what to set on it; None keeps the stored value (or
    the default, on a new lane: enabled, no text, an empty queue). queue
    replaces the whole queue, in order.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    label: SeatLabel
    enabled: bool | None = None
    repos: LaneRepos | None = None
    note: LaneNote | None = None
    queue: Annotated[tuple[Id, ...], Field(max_length=QUEUE_MAX)] | None = None
