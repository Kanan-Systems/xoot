"""A stored board seat."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_fields import SeatLabel, Session
from xoot.models.event.client import Client
from xoot.models.fields import Id, Timestamp


class BoardSeat(BaseModel):
    """
    One conversation on one goal. left_at is set when it leaves; a left
    seat keeps its messages and reads, and frees its label and session.
    client is the MCP client that joined: chat or code.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Id
    project_id: Id
    goal_item_id: Id
    label: SeatLabel
    session: Session
    client: Client
    created_at: Timestamp
    left_at: Timestamp | None
