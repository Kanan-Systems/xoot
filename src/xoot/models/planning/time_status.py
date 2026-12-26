"""How an item stands against its time goal."""

from enum import StrEnum


class TimeStatus(StrEnum):
    """
    Open items are late, due_soon, planned (the start date is ahead) or
    on_track; done items met or missed their date; dropped ones are dropped.
    """

    LATE = "late"
    DUE_SOON = "due_soon"
    ON_TRACK = "on_track"
    PLANNED = "planned"
    MET = "met"
    MISSED = "missed"
    DROPPED = "dropped"
