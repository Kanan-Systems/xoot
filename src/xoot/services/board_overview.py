"""
A fingerprint of a project's board, for the dashboard's live refresh.

The dashboard polls the newest event id, but the board writes no events,
and two of its changes rewrite a row in place: a label takeover moves a
seat to a new session and goal, and relating the same goals again replaces
the reason. So the mark hashes the seat and relation rows themselves (a
board has few of each) and adds the message and read totals, which only
grow.
"""

import hashlib
import json
import sqlite3

from xoot.repositories.board import message_db, relation_db, seat_db

MARK_LENGTH = 16


def board_mark(conn: sqlite3.Connection, project_id: int) -> str:
    """
    Fingerprint everything the dashboard's Board tab shows.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project_id (int): the project.

    Returns:
        - mark (str): MARK_LENGTH hex digits; equal marks mean an unchanged
          board.
    """
    seats = [
        seat.model_dump(mode="json", exclude={"project_id"})
        for seat in seat_db.of_project(conn, project_id)
    ]
    relations = [
        relation.model_dump(mode="json", exclude={"project_id"})
        for relation in relation_db.of_project(conn, project_id)
    ]
    state = {
        "seats": seats,
        "relations": relations,
        "messages": message_db.totals(conn, project_id),
    }
    text = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:MARK_LENGTH]
