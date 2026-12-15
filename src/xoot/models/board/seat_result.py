"""What taking a seat did."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.goal_relation import GoalRelation


class SeatResult(BaseModel):
    """
    The seat now held. took_over is True when the label was held by another
    session, which this one replaced: the label is a role, so its unread
    messages pass to the new conversation. left is the session's earlier
    seat under another label, freed by the switch.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    seat: BoardSeat
    took_over: bool
    left: BoardSeat | None
    relations: tuple[GoalRelation, ...]
