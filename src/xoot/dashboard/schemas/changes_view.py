"""What GET /api/v1/projects/{prefix}/changes returns."""

from pydantic import BaseModel, ConfigDict


class ChangesView(BaseModel):
    """
    The project's newest event id, plus marks for what writes no events:
    board_mark for the board, planning_mark for lanes and due dates. The
    dashboard polls them for changes.
    """

    model_config = ConfigDict(frozen=True)

    latest_event_id: int
    board_mark: str
    planning_mark: str
