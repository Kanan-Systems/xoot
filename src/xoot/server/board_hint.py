"""
Adding the board's unread notice to tool results for chat clients.

Claude Desktop has no hooks, so a chat would only learn of a message by
calling board_read. Each tool result a chat client gets therefore carries,
as one extra text block, the unread counts of the chat seats of the call's
project. Only labels and goal keys appear, as in the Claude Code hook.
"""

import sqlite3
from pathlib import Path
from typing import Any

import anyio.to_thread
from mcp.server.mcpserver import Context
from mcp.types import CallToolResult, TextContent

from xoot.exceptions.xoot_error import XootError
from xoot.models.event.client import Client
from xoot.server.clients import client_info, map_client
from xoot.services.board_notice import chat_seat_lines
from xoot.services.project_resolver import by_named_or_qualified
from xoot.services.project_scope import key_qualifier
from xoot.store.store import Store

# These change or show read state themselves; a notice there would be stale
# or repeat what the result already says.
SILENT_TOOLS = frozenset({"board_read", "board_ack"})


def is_chat(ctx: Context[Any, Any] | None) -> bool:
    """
    Whether the call comes from a chat client rather than Claude Code.

    Args:
        - ctx (Context | None): the request context.

    Returns:
        - chat (bool): True for a chat client; False without a session.
    """
    if ctx is None:
        return False
    try:
        info = client_info(ctx)
    except ValueError:
        # A context built outside a request has no session to ask.
        return False
    return map_client(info) is Client.CHAT


async def with_board_notice(
    db_path: Path, name: str, arguments: dict[str, Any], result: CallToolResult
) -> CallToolResult:
    """
    Append the unread notice of the call's project to a chat tool result.

    Never fails the call: a notice that cannot be built is left out.

    Args:
        - db_path (Path): the server's database file.
        - name (str): the tool name.
        - arguments (dict[str, Any]): the call's raw arguments.
        - result (CallToolResult): what the tool returned.

    Returns:
        - result (CallToolResult): the same result, with one more text block
          when a chat seat has unread messages.
    """
    if name in SILENT_TOOLS or result.is_error:
        return result
    lines = await anyio.to_thread.run_sync(_notice_lines, db_path, arguments)
    if not lines:
        return result
    notice = TextContent(type="text", text="\n".join(lines))
    return result.model_copy(update={"content": [*result.content, notice]})


def _notice_lines(db_path: Path, arguments: dict[str, Any]) -> list[str]:
    alias = arguments.get("project")
    keys = [value for value in arguments.values() if isinstance(value, str)]
    try:
        qualifier = key_qualifier(keys)
        store = Store.open(db_path)
        try:
            with store.read() as conn:
                found = by_named_or_qualified(
                    conn, alias if isinstance(alias, str) else None, qualifier
                )
                if found is None:
                    return []
                return chat_seat_lines(conn, found[0].id)
        finally:
            store.close()
    except (XootError, sqlite3.Error):
        return []
