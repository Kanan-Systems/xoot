"""A stored lane."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from xoot.models.board.board_fields import SeatLabel
from xoot.models.fields import Id, Timestamp, reject_nul

REPOS_MAX = 1000
NOTE_MAX = 2000

LaneRepos = Annotated[
    str, StringConstraints(max_length=REPOS_MAX), AfterValidator(reject_nul)
]
LaneNote = Annotated[
    str, StringConstraints(max_length=NOTE_MAX), AfterValidator(reject_nul)
]


class Lane(BaseModel):
    """
    One standing stream of work. label is also the board label its sessions
    seat under. enabled is the user's on/off switch. repos and note are free
    text for the sessions: where the lane works, and what always holds there.
    The queue is stored apart; the current item is never stored at all.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Id
    project_id: Id
    label: SeatLabel
    enabled: bool
    repos: LaneRepos
    note: LaneNote
    created_at: Timestamp
    updated_at: Timestamp
