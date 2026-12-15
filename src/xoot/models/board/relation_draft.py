"""A goal relation a seat asks for."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.board_fields import Reason
from xoot.models.board.relation_kind import RelationKind
from xoot.models.fields import Id


class RelationDraft(BaseModel):
    """How the seat's goal bears on another goal, and why."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    to_item_id: Id
    kind: RelationKind
    reason: Reason
