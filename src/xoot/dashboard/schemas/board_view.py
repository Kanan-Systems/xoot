"""What GET /api/v1/projects/{prefix}/board returns."""

from pydantic import BaseModel, ConfigDict

from xoot.models.board.relation_kind import RelationKind
from xoot.server.schemas.board_entries import MessageEntry


class BoardSeatView(BaseModel):
    """
    A seat as the dashboard shows it. holder fingerprints the session that
    holds it (never the session itself); freeing the seat sends it back.
    unread is what the seat has not read yet, 0 once it has left.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    label: str
    goal: str
    goal_title: str
    client: str
    joined_at: str
    left_at: str | None
    holder: str
    unread: int


class BoardRelationView(BaseModel):
    """How from_goal bears on to_goal, why, and the label that said so."""

    model_config = ConfigDict(frozen=True)

    from_goal: str
    from_title: str
    to_goal: str
    to_title: str
    kind: RelationKind
    reason: str
    by: str
    created_at: str


class BoardReadView(BaseModel):
    """One seat that has read a message, by label, and when."""

    model_config = ConfigDict(frozen=True)

    label: str
    read_at: str


class BoardMessageView(MessageEntry):
    """
    A message as the board tools list it, with its body always filled and
    its read state. unread_by lists the active seats it is for that have
    not read it.
    """

    model_config = ConfigDict(frozen=True)

    body: str
    read_by: list[BoardReadView]
    unread_by: list[str]


class BoardView(BaseModel):
    """
    The project's board: every seat (left ones too), the goal relations and
    the newest messages, newest first. older counts the messages not shown.
    """

    model_config = ConfigDict(frozen=True)

    project: str
    seats: list[BoardSeatView]
    relations: list[BoardRelationView]
    messages: list[BoardMessageView]
    older: int
