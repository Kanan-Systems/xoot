"""A lane as lanes_get, brief_get and `xoot lane list` show it."""

from pydantic import BaseModel, ConfigDict


class LaneStep(BaseModel):
    """One item of a lane's work: its key, title and state."""

    model_config = ConfigDict(frozen=True)

    key: str
    title: str
    state: str


class LaneEntry(BaseModel):
    """
    A lane. now is the item it works on, following the one after; both are
    worked out from the items' states at this moment, never stored. now is
    None once the queue holds no open work. queue is what the user queued,
    finished items included.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    enabled: bool
    now: LaneStep | None
    following: LaneStep | None
    queue: list[LaneStep]
    repos: str
    note: str
