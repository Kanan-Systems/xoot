"""
Creating, changing and removing lanes: the user's decision only.

Sessions read their assignment and never write it, so a conversation cannot
hand itself, or another lane, different work.
"""

import sqlite3
from collections import Counter
from datetime import UTC, datetime

from xoot.exceptions.lane_changed_error import LaneChangedError
from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.planning_error import PlanningError
from xoot.models.event.actor import Actor
from xoot.models.event.actor_kind import ActorKind
from xoot.models.fields import format_timestamp
from xoot.models.item.item import Item
from xoot.models.item.item_kind import ItemKind
from xoot.models.planning.lane import Lane
from xoot.models.planning.lane_change import LaneChange
from xoot.repositories.planning import lane_db
from xoot.services.id_checks import check_id
from xoot.services.lookups import require_item, require_project
from xoot.store.store import Store
from xoot.utils.keys import SEPARATOR


def set_lane(
    store: Store,
    project_id: int,
    change: LaneChange,
    actor: Actor,
    seen: str | None = None,
) -> Lane:
    """
    Create a lane, or change the one with this label.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - change (LaneChange): the label and the fields to set.
        - actor (Actor): who asks; must be the user.
        - seen (str | None): the stored updated_at the change is based on;
          the lane must exist and still have it. None changes it as it is.

    Returns:
        - lane (Lane): the stored lane.

    Raises:
        - PlanningError: the actor is not the user, an item is queued twice,
          or another lane already has it.
        - LaneChangedError: the lane changed since it was seen.
        - InvalidIdError: project_id is not an int id.
        - NotFoundError: the project or an item does not exist, or no lane
          has the label and seen was given.
        - CrossProjectError: an item is in another project.
    """
    check_id("project_id", project_id)
    _require_user(actor)
    now = datetime.now(UTC)
    with store.write() as conn:
        require_project(conn, project_id)
        stored = lane_db.by_label(conn, project_id, change.label)
        if seen is not None:
            _check_seen(stored, change.label, seen)
        lane = lane_db.put(
            conn,
            project_id=project_id,
            label=change.label,
            enabled=_pick(change.enabled, stored.enabled if stored else True),
            repos=_pick(change.repos, stored.repos if stored else ""),
            note=_pick(change.note, stored.note if stored else ""),
            now=now,
        )
        if change.queue is not None:
            items = [require_item(conn, i, project_id) for i in change.queue]
            _check_queue(conn, lane, items)
            lane_db.replace_queue(conn, lane, change.queue)
        return lane


def remove_lane(store: Store, project_id: int, label: str, actor: Actor) -> Lane:
    """
    Remove a lane and its queue; the queued items are untouched.

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - label (str): the lane's label.
        - actor (Actor): who asks; must be the user.

    Returns:
        - lane (Lane): the lane as it was.

    Raises:
        - PlanningError: the actor is not the user.
        - InvalidIdError: project_id is not an int id.
        - NotFoundError: no such lane.
    """
    check_id("project_id", project_id)
    _require_user(actor)
    with store.write() as conn:
        lane = lane_db.by_label(conn, project_id, label)
        if lane is None:
            raise NotFoundError("lane", label)
        lane_db.delete(conn, lane)
        return lane


def _pick[T](asked: T | None, stored: T) -> T:
    return stored if asked is None else asked


def _check_seen(stored: Lane | None, label: str, seen: str) -> None:
    if stored is None:
        raise NotFoundError("lane", label)
    if format_timestamp(stored.updated_at) != seen:
        raise LaneChangedError(
            f"{label} was changed since you loaded it; look at it again first"
        )


def _require_user(actor: Actor) -> None:
    if actor.kind is not ActorKind.USER:
        raise PlanningError(f"only the user may change a lane, not {actor.kind}")


def _check_queue(conn: sqlite3.Connection, lane: Lane, items: list[Item]) -> None:
    """
    Refuse a queue that would put two lanes on the same work.

    A goal in one queue and one of its batches in another is fine: the goal's
    lane leaves that batch out. A batch and something inside it is not.
    """
    for item_id, count in Counter(item.id for item in items).items():
        if count > 1:
            key = next(item.key for item in items if item.id == item_id)
            raise PlanningError(f"{key} is in the queue twice")
    for other in lane_db.of_project(conn, lane.project_id):
        if other.id == lane.id:
            continue
        for item_id in lane_db.queue(conn, other.id):
            theirs = require_item(conn, item_id)
            for item in items:
                if _overlap(item, theirs):
                    raise PlanningError(
                        f"{item.key} overlaps {theirs.key}, already in the queue "
                        f"of {other.label}"
                    )


def _overlap(one: Item, two: Item) -> bool:
    if one.id == two.id:
        return True
    outer, inner = sorted((one, two), key=lambda item: len(item.key))
    return outer.kind is ItemKind.BATCH and inner.key.startswith(outer.key + SEPARATOR)
