"""A stored time goal."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.fields import Id, Timestamp


class TimeGoal(BaseModel):
    """
    When an item should be done, and optionally when its work starts.
    first_due_on is the date first agreed; moves counts how often due_on
    changed since.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: Id
    project_id: Id
    start_on: date | None
    due_on: date
    first_due_on: date
    moves: int = Field(ge=0)
    updated_at: Timestamp
