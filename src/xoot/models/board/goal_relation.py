"""A stored goal relation."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_fields import Reason
from xoot.models.board.relation_kind import RelationKind
from xoot.models.fields import Id, Timestamp


class GoalRelation(BaseModel):
    """
    How the from goal bears on the to goal, why, and which seat said so.
    One row per pair and kind: saying it again replaces the reason.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Id
    project_id: Id
    from_item_id: Id
    to_item_id: Id
    kind: RelationKind
    reason: Reason
    seat_id: Id
    created_at: Timestamp
