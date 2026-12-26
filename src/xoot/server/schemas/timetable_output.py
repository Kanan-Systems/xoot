"""What timetable_get, time_goal_set and `xoot timetable` return."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from xoot.server.schemas.time_entry import TimeEntry


class TimetableOutput(BaseModel):
    """
    The project's items with a due date, earliest first, as of today (the
    user's calendar day).
    """

    model_config = ConfigDict(frozen=True)

    project: str
    today: date
    entries: list[TimeEntry]
