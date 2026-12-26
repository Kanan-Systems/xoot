"""PATCH /api/v1/projects/{p}/timetable/{key}."""

from datetime import date
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Strict: a YYYY-MM-DD string only, never a number read as a timestamp.
Day = Annotated[date, Field(strict=True)]


class TimeGoalRequest(BaseModel):
    """
    The item's dates as they should be from now on: start null means no
    start date, due null takes the item off the timetable. undo says this
    takes back the last move, which is then not counted.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    due: Day | None
    start: Day | None = None
    undo: bool = False

    @model_validator(mode="after")
    def _no_start_alone(self) -> Self:
        """A start date needs a due date."""
        if self.due is None and self.start is not None:
            raise ValueError("a start date needs a due date")
        return self
