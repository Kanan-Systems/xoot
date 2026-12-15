"""Raised when a board write is refused."""

from xoot.exceptions.rule_violation_error import RuleViolationError


class BoardError(RuleViolationError):
    """
    The seat, label, goal or message does not allow the write: no seat for
    the session, a label already seated, a goal that is not a goal, a
    message the seat cannot see. The message is fixed text plus labels,
    keys and message ids only, so it is safe to show.
    """
