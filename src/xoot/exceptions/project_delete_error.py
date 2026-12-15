"""Raised when a project delete is refused."""

from xoot.exceptions.rule_violation_error import RuleViolationError


class ProjectDeleteError(RuleViolationError):
    """
    The delete is not allowed: the actor is not the user. Nothing was
    written.
    """
