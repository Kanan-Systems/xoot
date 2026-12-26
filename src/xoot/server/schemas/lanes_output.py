"""What lanes_get and `xoot lane list` return."""

from pydantic import BaseModel, ConfigDict

from xoot.server.schemas.lane_entry import LaneEntry


class LanesOutput(BaseModel):
    """The project's lanes by label."""

    model_config = ConfigDict(frozen=True)

    project: str
    lanes: list[LaneEntry]
