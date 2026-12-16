"""
The lines that tell a conversation it has unread board messages: the
Claude Code hook's, and the ones chat clients get with each tool result.

Only seat labels and goal keys ever appear: both are slugs xoot validated,
so another conversation's message titles and bodies cannot reach this
context unless Claude chooses to open them with board_read.
"""

import posixpath
import re
import sqlite3

from xoot.models.board.board_seat import BoardSeat
from xoot.models.event.client import Client
from xoot.repositories.board import seat_db
from xoot.repositories.item import item_db
from xoot.services.board_messages import unread_summary
from xoot.services.project_resolver import ancestors, by_paths

SESSION_START = "SessionStart"
USER_PROMPT_SUBMIT = "UserPromptSubmit"
# A board has a few seats; the cap only bounds what one result can carry.
CHAT_SEATS_MAX = 10

# The board tools' board_token pattern: an id outside it could not be used,
# and echoing it unchecked would let odd input into the context.
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


def notice_lines(
    conn: sqlite3.Connection, event: str, session: str, cwd: str
) -> list[str]:
    """
    Build the context lines for one hook event.

    SessionStart gives the board token when cwd lies in a registered project
    (it fires again after /compact and on resume, so the token survives
    compaction), plus the unread line if the session already holds a seat.
    UserPromptSubmit gives only the unread line.

    Args:
        - conn (sqlite3.Connection): a connection inside a read transaction.
        - event (str): the hook_event_name.
        - session (str): the Claude Code session id.
        - cwd (str): the conversation's working directory.

    Returns:
        - lines (list[str]): what to print; empty for anything else.
    """
    if event not in (SESSION_START, USER_PROMPT_SUBMIT):
        return []
    if _TOKEN.fullmatch(session) is None or not posixpath.isabs(cwd):
        return []
    project = by_paths(conn, ancestors(posixpath.normpath(cwd)))
    if project is None:
        return []
    lines = []
    if event == SESSION_START:
        lines.append(
            f"xoot board: your board token is {session}. Pass it as board_token "
            "to the board_* tools (board_join takes a seat on a goal)."
        )
    seat = seat_db.by_session(conn, project.id, session)
    if seat is not None:
        unread = unread_line(conn, seat)
        if unread is not None:
            lines.append(unread)
    return lines


def unread_line(conn: sqlite3.Connection, seat: BoardSeat) -> str | None:
    """
    Summarize a seat's unread messages by sender in one line.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - seat (BoardSeat): the reader.

    Returns:
        - line (str | None): "xoot board: 2 unread from backend (goal-7).
          ..." for one sender, "xoot board: 3 unread: 2 from backend
          (goal-7), 1 from frontend (goal-8). ..." for several, or None when
          nothing is unread.
    """
    summary = _unread_summary_text(conn, seat)
    if summary is None:
        return None
    return f"xoot board: {summary}. Call board_read to list them."


def chat_seat_lines(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """
    Summarize the unread messages of every chat seat of a project.

    Claude Desktop runs one server for all its chats and has no hooks, so
    the server cannot tell which chat is calling. Each chat seat is named
    by its label instead, and the chat holding that label recognizes it.
    Code seats are left out: their hook already tells them.

    Args:
        - conn (sqlite3.Connection): a connection inside a read transaction.
        - project_id (int): the call's project.

    Returns:
        - lines (list[str]): one line per chat seat with unread messages,
          at most CHAT_SEATS_MAX; empty when none has any.
    """
    lines = []
    for seat in seat_db.active(conn, project_id):
        if seat.client is not Client.CHAT:
            continue
        summary = _unread_summary_text(conn, seat)
        if summary is None:
            continue
        lines.append(
            f"xoot board: seat {seat.label} has {summary}. If you hold seat "
            f"{seat.label}, call board_read with your board token; if you "
            f"lost it, board_join again with label {seat.label}."
        )
        if len(lines) == CHAT_SEATS_MAX:
            break
    return lines


def _unread_summary_text(conn: sqlite3.Connection, seat: BoardSeat) -> str | None:
    counts = unread_summary(conn, seat)
    if not counts:
        return None
    parts = []
    for sender, count in counts:
        goal = item_db.get(conn, sender.goal_item_id)
        key = "?" if goal is None else goal.key
        parts.append((count, f"from {sender.label} ({key})"))
    if len(parts) == 1:
        count, source = parts[0]
        summary = f"{count} unread {source}"
    else:
        each = ", ".join(f"{count} {source}" for count, source in parts)
        summary = f"{sum(count for count, _ in parts)} unread: {each}"
    return summary
