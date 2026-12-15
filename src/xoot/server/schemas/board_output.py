"""What every board tool returns."""

from pydantic import BaseModel, ConfigDict

from xoot.server.schemas.board_entries import MessageEntry, RelationEntry, SeatEntry


class BoardOutput(BaseModel):
    """
    The board as the calling seat sees it. board_token is what to pass to
    every later board call. unread lists titles, oldest first; open one with
    board_read and its id. took_over says the label was held by another
    conversation, now replaced; left names the label this one gave up.
    """

    model_config = ConfigDict(frozen=True)

    project: str
    board_token: str
    seat: SeatEntry | None
    seats: list[SeatEntry]
    relations: list[RelationEntry]
    unread: list[MessageEntry]
    unread_truncated: bool
    message: MessageEntry | None = None
    acknowledged: int | None = None
    took_over: bool = False
    left: str | None = None
