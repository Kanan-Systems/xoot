"""What brief_get returns."""

from pydantic import BaseModel, ConfigDict, Field

from xoot.models.item.backlog_level import BacklogLevel
from xoot.models.item.item_kind import ItemKind
from xoot.models.workflow.category import Category
from xoot.server.schemas.blocked_entry import BlockedEntry
from xoot.server.schemas.brief_seat_entry import BriefSeatEntry
from xoot.server.schemas.decision_summary import DecisionSummary
from xoot.server.schemas.goal_progress_entry import GoalProgressEntry
from xoot.server.schemas.item_summary import ItemSummary
from xoot.server.schemas.lane_entry import LaneEntry
from xoot.server.schemas.literals import ResolvedBy
from xoot.server.schemas.project_entry import ProjectEntry
from xoot.server.schemas.time_entry import TimeEntry
from xoot.server.schemas.workflow_entry import WorkflowEntry


class BriefOutput(BaseModel):
    """
    A project's current picture: open goals with batch progress, what is in
    flight, what open backlog blocks, open backlog per level, the latest
    decisions, and the active workflow per item kind, whose state names are
    the only ones item_update accepts. Lists are capped; the truncated flag
    says more goals are open than are listed. db_path is None where the
    path is not shown (the dashboard). board_seats lists the board's active
    seats with their unread counts, so a chat without the Claude Code hook
    sees waiting messages at the start. lanes says what each lane works on
    now, and timetable lists the open items with a due date, earliest first.
    """

    model_config = ConfigDict(frozen=True)

    header: str
    project: ProjectEntry
    resolved_by: ResolvedBy
    db_path: str | None
    counts: dict[Category, int]
    open_goals: list[GoalProgressEntry]
    open_goals_truncated: bool
    active: list[ItemSummary]
    awaiting_input: list[ItemSummary]
    blocked: list[BlockedEntry]
    backlog_counts: dict[BacklogLevel, int]
    recent_decisions: list[DecisionSummary]
    workflow: dict[ItemKind, WorkflowEntry]
    board_seats: list[BriefSeatEntry] = Field(default_factory=list)
    lanes: list[LaneEntry] = Field(default_factory=list)
    timetable: list[TimeEntry] = Field(default_factory=list)
