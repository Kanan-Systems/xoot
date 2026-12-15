"""The seats, relations and messages board tools return, by key and label."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.relation_kind import RelationKind


class SeatEntry(BaseModel):
    """A seat: who (label) works on which goal, through which client."""

    model_config = ConfigDict(frozen=True)

    label: str
    goal: str
    goal_title: str
    client: str
    since: str
    you: bool


class RelationEntry(BaseModel):
    """How from_goal bears on to_goal, why, and the label that said so."""

    model_config = ConfigDict(frozen=True)

    from_goal: str
    to_goal: str
    kind: RelationKind
    reason: str
    by: str


class MessageEntry(BaseModel):
    """
    A message by id. to is a label or "all". body is only filled when the
    message is opened; lists carry titles.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    sender: str
    to: str
    reply_to: int | None
    title: str
    sent_at: str
    body: str | None = None
