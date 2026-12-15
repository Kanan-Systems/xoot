"""A stored board message."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_fields import MessageBody, MessageTitle
from xoot.models.fields import Id, Timestamp


class BoardMessage(BaseModel):
    """
    A message from one seat to another, or to every other seat when
    to_seat_id is None. reply_to_id names the message it answers.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Id
    project_id: Id
    from_seat_id: Id
    to_seat_id: Id | None
    reply_to_id: Id | None
    title: MessageTitle
    body: MessageBody
    created_at: Timestamp
