"""A goal relation as board_join takes it."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.board.board_fields import REASON_MAX
from xoot.models.board.relation_kind import RelationKind
from xoot.utils.keys import KEY_MAX


class RelationInput(BaseModel):
    """How the seat's goal bears on another goal, read from the seat's goal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal: Annotated[str, Field(max_length=KEY_MAX, description="The other goal's key.")]
    kind: Annotated[
        RelationKind,
        Field(
            description=(
                "depends_on, blocks, shares_contract (an API, schema or file "
                "format both sides use) or related."
            )
        ),
    ]
    reason: Annotated[
        str,
        Field(min_length=1, max_length=REASON_MAX, description="Why, in a sentence."),
    ]
