"""PATCH /api/v1/projects/{p}/lanes/{label}."""

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from xoot.dashboard.requests.fields import RecordKey
from xoot.models.fields import reject_explicit_none
from xoot.models.planning.lane_change import QUEUE_MAX

CHANGES = ("enabled", "queue")


class LaneUpdateRequest(BaseModel):
    """
    Pause or resume a lane, or replace its queue (the item keys, in order).
    seen is the lane's updated_at as the page showed it: a lane changed
    since is refused.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    seen: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    enabled: bool | None = None
    queue: Annotated[tuple[RecordKey, ...], Field(max_length=QUEUE_MAX)] | None = None

    @model_validator(mode="after")
    def _some_change(self) -> Self:
        """Require at least one change and refuse explicit nulls."""
        reject_explicit_none(self, CHANGES)
        if not self.model_fields_set & set(CHANGES):
            raise ValueError("send enabled or queue")
        return self
