"""
A fingerprint of a project's lanes and time goals, for the dashboard's live
refresh: neither writes events. The day is part of it, because at midnight
days left and statuses change although no row does.
"""

import hashlib
import json
import sqlite3
from datetime import date

from xoot.repositories.planning import lane_db, time_goal_db

MARK_LENGTH = 16


def planning_mark(conn: sqlite3.Connection, project_id: int, today: date) -> str:
    """
    Fingerprint everything the Lanes and Timeline tabs store.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.
        - today (date): the user's calendar day.

    Returns:
        - mark (str): MARK_LENGTH hex digits; equal marks mean nothing to
          refresh.
    """
    state = {
        "today": today.isoformat(),
        "lanes": [
            [lane.model_dump(mode="json"), lane_db.queue(conn, lane.id)]
            for lane in lane_db.of_project(conn, project_id)
        ],
        "dates": [
            goal.model_dump(mode="json")
            for goal in time_goal_db.of_project(conn, project_id)
        ],
    }
    text = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:MARK_LENGTH]
