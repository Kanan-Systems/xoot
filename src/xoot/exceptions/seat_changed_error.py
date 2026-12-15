"""Raised when a seat being freed has left or changed hands."""

from xoot.exceptions.board_error import BoardError


class SeatChangedError(BoardError):
    """
    The seat the caller saw has left, or another conversation took it over
    since: freeing it now would turn out the wrong conversation. The
    message names the seat's label only.
    """
