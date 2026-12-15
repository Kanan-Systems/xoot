"""
Board tools: board_join, board_post, board_read, board_ack and board_leave.

Parallel conversations on one project (a backend and a frontend chat, say)
leave each other messages here instead of through the user. Nothing is
pushed: a conversation reads when it chooses, and in Claude Code a hook
tells it, in one line, when something is waiting.
"""

import secrets
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from pydantic import Field

from xoot.exceptions.board_error import BoardError
from xoot.models.board.board_fields import (
    MESSAGE_BODY_MAX,
    MESSAGE_TITLE_MAX,
    SeatLabel,
)
from xoot.models.board.message_request import MessageRequest
from xoot.models.board.relation_draft import RelationDraft
from xoot.models.board.seat_request import RELATIONS_MAX, SeatRequest
from xoot.models.fields import Id
from xoot.server.board_render import EVERY_SEAT, board_output
from xoot.server.clients import client_info, map_client
from xoot.server.db_call import run_db
from xoot.server.resolution import item_by_key, resolve_project
from xoot.server.roots import root_paths
from xoot.server.schemas.arguments import ItemKey, ProjectAlias
from xoot.server.schemas.board_output import BoardOutput
from xoot.server.schemas.relation_input import RelationInput
from xoot.server.tool_meta import RESOLUTION, WRITE, describe
from xoot.services import board_messages, board_seats
from xoot.store.store import Store

TokenArg = Annotated[
    str,
    Field(
        pattern=r"^[A-Za-z0-9_-]{8,128}$",
        description=(
            "Your board token: the one the xoot hook gave this conversation, "
            "or the one board_join returned."
        ),
    ),
]
LabelArg = Annotated[
    SeatLabel,
    Field(description="Your role on the board, e.g. backend or frontend."),
]


async def board_join(  # pylint: disable=too-many-arguments
    ctx: Context,
    *,
    goal: ItemKey,
    label: LabelArg,
    board_token: Annotated[
        str | None,
        Field(
            pattern=r"^[A-Za-z0-9_-]{8,128}$",
            description=(
                "The board token the xoot hook gave this conversation. Leave "
                "out in a client without the hook: one is made and returned; "
                "keep it for every later board call."
            ),
        ),
    ] = None,
    relations: Annotated[
        list[RelationInput] | None,
        Field(
            max_length=RELATIONS_MAX,
            description="How your goal bears on goals other seats work on.",
        ),
    ] = None,
    project: ProjectAlias = None,
) -> BoardOutput:
    """
    Take a seat on a goal under a label, recording goal relations.

    Args:
        - ctx (Context): the request context.
        - goal (str): the goal key this conversation works on.
        - label (str): the seat's label.
        - board_token (str | None): the token; made when None.
        - relations (list[RelationInput] | None): relations from the goal.
        - project (str | None): an alias; resolved from the key, roots or cwd.

    Returns:
        - output (BoardOutput): the board as the new seat sees it.
    """
    roots = await root_paths(ctx, project)
    client = map_client(client_info(ctx))
    token = board_token if board_token is not None else secrets.token_urlsafe(18)
    asked = relations or []
    keys = [goal, *(relation.goal for relation in asked)]

    def work(store: Store) -> BoardOutput:
        found, _ = resolve_project(store, project, roots, keys)
        with store.read() as conn:
            goal_id = item_by_key(conn, found, goal).id
            drafts = tuple(
                RelationDraft(
                    to_item_id=item_by_key(conn, found, r.goal).id,
                    kind=r.kind,
                    reason=r.reason,
                )
                for r in asked
            )
        request = SeatRequest(
            goal_id=goal_id,
            label=label,
            session=token,
            client=client,
            relations=drafts,
        )
        result = board_seats.join(store, found.id, request)
        with store.read() as conn:
            return board_output(
                conn,
                found,
                token,
                took_over=result.took_over,
                left=None if result.left is None else result.left.label,
            )

    return await run_db(ctx, work)


async def board_post(  # pylint: disable=too-many-arguments
    ctx: Context,
    *,
    board_token: TokenArg,
    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=MESSAGE_TITLE_MAX,
            description="One line the reader sees before deciding to open it.",
        ),
    ],
    body: Annotated[str, Field(max_length=MESSAGE_BODY_MAX)],
    to: Annotated[
        str | None,
        Field(
            max_length=32,
            description=(
                f"A seat's label, or {EVERY_SEAT} for every other seat. Leave out "
                "only with reply_to, to answer that message's sender."
            ),
        ),
    ] = None,
    reply_to: Annotated[Id | None, Field(description="The message answered.")] = None,
    project: ProjectAlias = None,
) -> BoardOutput:
    """
    Send a message from the caller's seat.

    Args:
        - ctx (Context): the request context.
        - board_token (str): the caller's board token.
        - title (str): the message's one-line summary.
        - body (str): the message.
        - to (str | None): a label, "all", or None with reply_to.
        - reply_to (int | None): the message answered.
        - project (str | None): an alias; resolved from roots or cwd.

    Returns:
        - output (BoardOutput): the board, with the sent message.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> BoardOutput:
        found, _ = resolve_project(store, project, roots)
        if to is None and reply_to is None:
            raise BoardError(f"name a seat's label or {EVERY_SEAT} in to")
        request = MessageRequest(
            to_label=None if to in (None, EVERY_SEAT) else to,
            reply_to_id=reply_to,
            title=title,
            body=body,
        )
        sent = board_messages.post(store, found.id, board_token, request)
        with store.read() as conn:
            return board_output(conn, found, board_token, message=sent)

    return await run_db(ctx, work)


async def board_read(
    ctx: Context,
    board_token: TokenArg,
    message: Annotated[
        Id | None,
        Field(description="A message id to open in full; it is marked read."),
    ] = None,
    project: ProjectAlias = None,
) -> BoardOutput:
    """
    Show the board: unread titles, or one message in full.

    Args:
        - ctx (Context): the request context.
        - board_token (str): the caller's board token.
        - message (int | None): a message to open.
        - project (str | None): an alias; resolved from roots or cwd.

    Returns:
        - output (BoardOutput): the board, and the opened message.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> BoardOutput:
        found, _ = resolve_project(store, project, roots)
        opened = None
        if message is None:
            with store.read() as conn:
                board_seats.require_seat(conn, found.id, board_token)
        else:
            opened = board_messages.open_message(store, found.id, board_token, message)
        with store.read() as conn:
            return board_output(conn, found, board_token, message=opened)

    return await run_db(ctx, work)


async def board_ack(
    ctx: Context,
    board_token: TokenArg,
    messages: Annotated[
        list[Id],
        Field(
            min_length=1,
            max_length=100,
            description="Message ids to mark read without opening them.",
        ),
    ],
    project: ProjectAlias = None,
) -> BoardOutput:
    """
    Mark messages read without opening them.

    Args:
        - ctx (Context): the request context.
        - board_token (str): the caller's board token.
        - messages (list[int]): the message ids.
        - project (str | None): an alias; resolved from roots or cwd.

    Returns:
        - output (BoardOutput): the board, with how many were marked.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> BoardOutput:
        found, _ = resolve_project(store, project, roots)
        count = board_messages.ack(store, found.id, board_token, messages)
        with store.read() as conn:
            return board_output(conn, found, board_token, acknowledged=count)

    return await run_db(ctx, work)


async def board_leave(
    ctx: Context, board_token: TokenArg, project: ProjectAlias = None
) -> BoardOutput:
    """
    Free the caller's seat and label.

    Args:
        - ctx (Context): the request context.
        - board_token (str): the caller's board token.
        - project (str | None): an alias; resolved from roots or cwd.

    Returns:
        - output (BoardOutput): the board without the seat.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> BoardOutput:
        found, _ = resolve_project(store, project, roots)
        left = board_seats.leave(store, found.id, board_token)
        with store.read() as conn:
            return board_output(conn, found, board_token, left=left.label)

    return await run_db(ctx, work)


def register(server: MCPServer) -> None:
    """
    Add the board tools to a server.

    Args:
        - server (MCPServer): the server.
    """
    server.add_tool(
        board_join,
        description=describe(
            "Take a seat on the shared board: this conversation works on goal "
            "under label (backend, frontend, ...). Say how the goal bears on "
            "goals other seats work on, and why, in relations. Joining again "
            "moves the seat; a label another conversation holds is taken "
            "over, with its unread messages. Returns the seats, relations and your "
            f"unread titles. {RESOLUTION}"
        ),
        annotations=WRITE,
    )
    server.add_tool(
        board_post,
        description=describe(
            "Leave a message for another seat (to its label) or every seat "
            f"({EVERY_SEAT}). Write only what the other side needs to act on: "
            "a contract change, a blocker, a question. Its title is what they "
            f"see first. {RESOLUTION}"
        ),
        annotations=WRITE,
    )
    server.add_tool(
        board_read,
        description=describe(
            "Your unread message titles, oldest first; pass message to open "
            "one in full, which marks it read. Call it when told you have "
            f"unread messages, not to poll. {RESOLUTION}"
        ),
        # Opening a message records that it was read.
        annotations=WRITE,
    )
    server.add_tool(
        board_ack,
        description=describe(
            "Mark messages read without opening them, when their titles are "
            f"enough. {RESOLUTION}"
        ),
        annotations=WRITE,
    )
    server.add_tool(
        board_leave,
        description=describe(
            "Leave the board when this conversation's work on the goal is done; "
            f"the label is freed and the messages are kept. {RESOLUTION}"
        ),
        annotations=WRITE,
    )
