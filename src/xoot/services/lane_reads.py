"""
Working out what each lane is on.

Nothing here is stored. A lane's queue names items; the open work they lead
to is derived from the items' states on every read, so the moment a batch
completes, every reader sees the lane move on.
"""

import sqlite3

from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.planning.lane_position import LanePosition
from xoot.models.workflow.category import TERMINAL_CATEGORIES
from xoot.repositories.item import item_db
from xoot.repositories.planning import lane_db
from xoot.services.lookups import active_workflow, require_project
from xoot.utils.keys import SEPARATOR


def lane_positions(conn: sqlite3.Connection, project_id: int) -> list[LanePosition]:
    """
    Work out where every lane of a project stands.

    A queued item that is closed is passed over, except that a covered
    backlog item stands for the subtask that covers it. A queued goal stands
    for its open batches in order, without the ones another lane has queued
    (or has work queued in); a goal with no open batch left stands for
    itself.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.

    Returns:
        - positions (list[LanePosition]): the lanes by label.

    Raises:
        - NotFoundError: no such project.
    """
    lanes = lane_db.of_project(conn, project_id)
    if not lanes:
        return []
    book = _Items(conn, project_id)
    queues = {
        lane.id: [book.by_id[item_id] for item_id in lane_db.queue(conn, lane.id)]
        for lane in lanes
    }
    leads = {
        lane_id: [book.followed(item) for item in items]
        for lane_id, items in queues.items()
    }
    positions = []
    for lane in lanes:
        taken = [
            item.key
            for lane_id, items in leads.items()
            if lane_id != lane.id
            for item in items
            if item.kind is not ItemKind.GOAL
        ]
        steps = [step for item in leads[lane.id] for step in book.steps(item, taken)]
        positions.append(
            LanePosition(
                lane=lane,
                queue=tuple(queues[lane.id]),
                # Two entries can lead to one item: a batch, and its goal.
                steps=tuple({step.id: step for step in steps}.values()),
            )
        )
    return positions


def lane_for_seat(positions: list[LanePosition], label: str) -> LanePosition | None:
    """
    Find the lane a board seat belongs to.

    A lane's sessions seat under its label, or under the label, a dash and a
    role of their own: lane2 and lane2-build are both in lane2.

    Args:
        - positions (list[LanePosition]): the project's lanes.
        - label (str): the seat's label.

    Returns:
        - position (LanePosition | None): the lane with the longest matching
          label, or None.
    """
    matches = [
        position
        for position in positions
        if label == position.lane.label or label.startswith(f"{position.lane.label}-")
    ]
    return max(matches, key=lambda p: len(p.lane.label), default=None)


class _Items:
    """A project's items, with what is open and what each one leads to."""

    def __init__(self, conn: sqlite3.Connection, project_id: int) -> None:
        self.items = item_db.list_for_project(conn, project_id)
        self.by_id = {item.id: item for item in self.items}
        project = require_project(conn, project_id)
        self._definition = active_workflow(conn, project).definition

    def is_open(self, item: Item) -> bool:
        """Neither done nor dropped."""
        workflow = self._definition.for_kind(item.kind)
        return workflow.category_of(item.state) not in TERMINAL_CATEGORIES

    def followed(self, item: Item) -> Item:
        """The subtask covering a closed backlog item, else the item."""
        if item.covered_by_item_id is None or self.is_open(item):
            return item
        return self.by_id[item.covered_by_item_id]

    def steps(self, item: Item, taken: list[str]) -> list[Item]:
        """The open work a queued item stands for, in order."""
        if not self.is_open(item):
            return []
        if item.kind is not ItemKind.GOAL:
            return [item]
        batches = sorted(
            (
                child
                for child in self.items
                if child.parent_id == item.id
                and child.kind is ItemKind.BATCH
                and self.is_open(child)
            ),
            key=lambda child: child.number,
        )
        if not batches:
            return [item]
        return [
            batch
            for batch in batches
            if not any(f"{key}/".startswith(batch.key + SEPARATOR) for key in taken)
        ]
