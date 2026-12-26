"""One line of the timetable."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from xoot.models.item.item_kind import ItemKind
from xoot.models.planning.time_status import TimeStatus


class TimeEntry(BaseModel):
    """
    An item with a due date. days_left is negative once late and None once
    closed. first_due is the date first agreed and moves how often it changed
    since. progress is "2 of 5 done" over the direct children, None without
    any. later_than names an item above this one that is due earlier.
    """

    model_config = ConfigDict(frozen=True)

    due: date
    status: TimeStatus
    key: str
    kind: ItemKind
    title: str
    state: str
    start: date | None
    days_left: int | None
    first_due: date
    moves: int
    done_on: date | None
    progress: str | None
    later_than: str | None
