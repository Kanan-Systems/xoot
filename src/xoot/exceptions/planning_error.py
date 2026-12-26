"""Raised when a lane or time goal write is refused."""

from xoot.exceptions.rule_violation_error import RuleViolationError


class PlanningError(RuleViolationError):
    """
    The lane or time goal does not allow the write: a caller other than the
    user, an item another lane already has, a start after the due date. The
    message is fixed text plus labels, keys and dates only, so it is safe to
    show.
    """
