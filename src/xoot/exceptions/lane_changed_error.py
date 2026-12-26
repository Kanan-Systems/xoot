"""Raised when a lane being changed is not the one the caller saw."""

from xoot.exceptions.planning_error import PlanningError


class LaneChangedError(PlanningError):
    """
    The lane was changed since the caller read it: replacing its queue now
    would undo that change unseen. The message names the lane's label only.
    """
