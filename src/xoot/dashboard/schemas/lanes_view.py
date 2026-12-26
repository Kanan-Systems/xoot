"""What GET /api/v1/projects/{prefix}/lanes returns."""

from pydantic import BaseModel, ConfigDict

from xoot.server.schemas.item_summary import ItemSummary


class LaneSeatView(BaseModel):
    """An active board seat of the lane, by label, and its unread count."""

    model_config = ConfigDict(frozen=True)

    label: str
    unread: int


class LaneView(BaseModel):
    """
    A lane as the dashboard shows it. steps is the open work ahead, the
    current item first, worked out from the items' states at this moment;
    none means the queue is used up. queue is what the user queued, closed
    items included. progress ("2 of 5 done") and open_backlog are about the
    current item. updated_at is sent back with a change.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    enabled: bool
    repos: str
    note: str
    updated_at: str
    steps: list[ItemSummary]
    queue: list[ItemSummary]
    progress: str | None
    open_backlog: int
    seats: list[LaneSeatView]


class LanesView(BaseModel):
    """The project's lanes by label."""

    model_config = ConfigDict(frozen=True)

    project: str
    lanes: list[LaneView]
