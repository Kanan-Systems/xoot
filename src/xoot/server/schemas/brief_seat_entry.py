"""A board seat as brief_get lists it."""

from pydantic import BaseModel, ConfigDict


class BriefSeatEntry(BaseModel):
    """
    One active seat of the project's board: its label, goal key, the client
    that joined (chat or code) and how many messages it has not read. A
    chat that finds its own label here with unread messages calls
    board_read.
    """

    model_config = ConfigDict(frozen=True)

    label: str
    goal: str
    client: str
    unread: int
