"""A request to take a seat on the board."""

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.board.board_fields import SeatLabel, Session
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.event.client import Client
from xoot.models.fields import Id

RELATIONS_MAX = 20


class SeatRequest(BaseModel):
    """
    Seat a session on a goal under a label, saying how that goal relates to
    others. client is chat or code, from the MCP client that asked.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal_id: Id
    label: SeatLabel
    session: Session
    client: Client
    relations: tuple[RelationDraft, ...] = Field(default=(), max_length=RELATIONS_MAX)
