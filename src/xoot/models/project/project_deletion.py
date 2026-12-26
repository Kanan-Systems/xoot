"""What deleting a project removes, and what a delete returns."""

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.fields import Slug


class ProjectRowCounts(BaseModel):
    """The rows a project holds, per table, counted in one snapshot."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: int = Field(ge=0)
    decisions: int = Field(ge=0)
    events: int = Field(ge=0)
    item_aliases: int = Field(ge=0)
    aliases: int = Field(ge=0)
    paths: int = Field(ge=0)
    workflows: int = Field(ge=0)
    confirm_tokens: int = Field(ge=0)
    board_seats: int = Field(ge=0)
    board_messages: int = Field(ge=0)
    board_reads: int = Field(ge=0)
    goal_relations: int = Field(ge=0)
    lanes: int = Field(ge=0)
    lane_queue: int = Field(ge=0)
    time_goals: int = Field(ge=0)


class ProjectDeletion(BaseModel):
    """
    The deleted project's prefix, the rows removed with it, the backup file
    (None when the user skipped it) and whether the WAL checkpoint completed.

    purged is False when another connection kept the checkpoint from
    truncating the WAL: the delete is committed, but older copies of the
    rows may remain in the WAL file until a later checkpoint.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    key_prefix: Slug
    removed: ProjectRowCounts
    backup: str | None
    purged: bool
