"""What GET /api/v1/projects/{prefix}/changes returns."""

from pydantic import BaseModel, ConfigDict


class ChangesView(BaseModel):
    """
    The project's newest event id, and board_mark for the board, which
    writes no events; the dashboard polls both for changes.
    """

    model_config = ConfigDict(frozen=True)

    latest_event_id: int
    board_mark: str
