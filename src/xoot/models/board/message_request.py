"""A message a seat asks to post."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_fields import MessageBody, MessageTitle, SeatLabel
from xoot.models.fields import Id


class MessageRequest(BaseModel):
    """
    to_label names the seat it is for; None sends it to every other seat,
    unless reply_to_id is set, which answers that message's sender.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    to_label: SeatLabel | None = None
    reply_to_id: Id | None = None
    title: MessageTitle
    body: MessageBody
