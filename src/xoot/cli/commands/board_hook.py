"""
`xoot board hook`: the Claude Code hook for the shared board.

Claude Code runs it on SessionStart and UserPromptSubmit with the event as
JSON on stdin, and adds whatever it prints to the conversation's context.
It must never stand between the user and a prompt, so it differs from every
other command: it does not open the store (that would create or migrate the
database), it opens the file read-only only if it already exists at the
current schema version, and any failure prints nothing and exits 0.
"""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import TextIO

from xoot.cli import exit_codes
from xoot.services.board_notice import notice_lines
from xoot.store.migrator import SCHEMA_VERSION
from xoot.store.paths import db_path_from_arg
from xoot.store.permissions import check_private_files

# Set to "off" (e.g. in the env block of Claude Code's settings.json) to
# silence the hook without disabling the plugin's MCP server or skill.
OPT_OUT = "XOOT_BOARD_HOOK"
# A UserPromptSubmit payload carries the whole prompt, pastes included.
STDIN_MAX = 32 * 1024 * 1024
# A locked database costs the user this much wait at most, then no notice.
BUSY_TIMEOUT_S = 0.2


def run_hook(args: argparse.Namespace) -> int:
    """
    Print the board lines for the hook event on stdin.

    Args:
        - args (argparse.Namespace): --db.

    Returns:
        - code (int): always OK.
    """
    if os.environ.get(OPT_OUT, "").strip().lower() == "off":
        return exit_codes.OK
    try:
        lines = hook_lines(sys.stdin, db_path_from_arg(args.db))
    except Exception:  # pylint: disable=broad-exception-caught
        # Any failure, a newer xoot's schema or a bug here included, must
        # cost a notice, never the user's prompt.
        return exit_codes.OK
    for line in lines:
        print(line)
    return exit_codes.OK


def hook_lines(stream: TextIO, db_path: Path) -> list[str]:
    """
    Read a hook payload and build its lines from the database.

    Args:
        - stream (TextIO): the hook JSON.
        - db_path (Path): the database file.

    Returns:
        - lines (list[str]): what to print; empty when the payload is not a
          board event or the database is absent or at another version.

    Raises:
        - Exception: anything the payload, the file checks or SQLite raise;
          run_hook swallows it.
    """
    text = stream.read(STDIN_MAX + 1)
    if len(text) > STDIN_MAX:
        return []
    payload = json.loads(text)
    if not isinstance(payload, dict):
        return []
    event = payload.get("hook_event_name")
    session = payload.get("session_id")
    cwd = payload.get("cwd")
    if not (
        isinstance(event, str) and isinstance(session, str) and isinstance(cwd, str)
    ):
        return []
    if not db_path.is_file():
        return []
    check_private_files(db_path, must_exist=True)
    conn = _open_read_only(db_path)
    try:
        if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            return []
        conn.execute("BEGIN")
        return notice_lines(conn, event, session, cwd)
    finally:
        conn.close()


def _open_read_only(db_path: Path) -> sqlite3.Connection:
    # mode=rw, not ro: a read-only open of a WAL database fails when the
    # -shm file is missing. rw never creates the file, and query_only keeps
    # this connection from writing anything.
    conn = sqlite3.connect(
        f"{db_path.absolute().as_uri()}?mode=rw",
        uri=True,
        autocommit=True,
        timeout=BUSY_TIMEOUT_S,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn
