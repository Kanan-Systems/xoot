"""POST /api/v1/projects/{p}/board/seats/{seat_id}/free."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from xoot.services.board_seats import HOLDER_LENGTH


class SeatFreeRequest(BaseModel):
    """
    The holder fingerprint the Board tab showed for the seat: the seat is
    freed only if the same conversation still holds it.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    holder: Annotated[
        str,
        StringConstraints(
            min_length=HOLDER_LENGTH,
            max_length=HOLDER_LENGTH,
            pattern=r"^[0-9a-f]+$",
        ),
    ]
