"""
Planning tools: lanes_get, timetable_get and time_goal_set.

There is no tool that changes a lane: what a lane works on is the user's
decision, made from the CLI, so no conversation can reassign itself.
"""

from datetime import date
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from pydantic import Field

from xoot.server.db_call import run_db
from xoot.server.planning_render import lanes_output, timetable_output
from xoot.server.resolution import item_by_key, resolve_project
from xoot.server.roots import root_paths
from xoot.server.schemas.arguments import ItemKey, ProjectAlias
from xoot.server.schemas.lanes_output import LanesOutput
from xoot.server.schemas.timetable_output import TimetableOutput
from xoot.server.tool_meta import READ, RESOLUTION, WRITE, describe
from xoot.services.timetable_service import clear_time_goal, set_time_goal
from xoot.store.store import Store


async def lanes_get(ctx: Context, project: ProjectAlias = None) -> LanesOutput:
    """
    Say what each lane of a project works on now.

    Args:
        - ctx (Context): the request context.
        - project (str | None): an alias or prefix; resolved from roots or
          cwd if None.

    Returns:
        - output (LanesOutput): the lanes.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> LanesOutput:
        found, _ = resolve_project(store, project, roots)
        with store.read() as conn:
            return lanes_output(conn, found)

    return await run_db(ctx, work)


async def timetable_get(
    ctx: Context,
    project: ProjectAlias = None,
    include_done: Annotated[
        bool, Field(description="Also show done and dropped items.")
    ] = False,
) -> TimetableOutput:
    """
    List a project's items with a due date.

    Args:
        - ctx (Context): the request context.
        - project (str | None): an alias or prefix; resolved from roots or
          cwd if None.
        - include_done (bool): include done and dropped items.

    Returns:
        - output (TimetableOutput): the timetable as of today.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> TimetableOutput:
        found, _ = resolve_project(store, project, roots)
        with store.read() as conn:
            return timetable_output(conn, found, include_done)

    return await run_db(ctx, work)


async def time_goal_set(
    ctx: Context,
    key: ItemKey,
    due: Annotated[
        date | None,
        Field(description="Due date, YYYY-MM-DD; null takes the item off."),
    ],
    start: Annotated[
        date | None,
        Field(description="Start date, YYYY-MM-DD; omit to keep the stored one."),
    ] = None,
    project: ProjectAlias = None,
) -> TimetableOutput:
    """
    Set, move or clear an item's due date.

    Args:
        - ctx (Context): the request context.
        - key (str): the item key.
        - due (date | None): the due date; None clears the time goal.
        - start (date | None): the start date; None keeps the stored one.
        - project (str | None): an alias; resolved from the key, roots or cwd.

    Returns:
        - output (TimetableOutput): the timetable after the change.
    """
    roots = await root_paths(ctx, project)

    def work(store: Store) -> TimetableOutput:
        found, _ = resolve_project(store, project, roots, [key])
        with store.read() as conn:
            item_id = item_by_key(conn, found, key).id
        if due is None:
            clear_time_goal(store, item_id)
        else:
            set_time_goal(store, item_id, due, start)
        with store.read() as conn:
            return timetable_output(conn, found)

    return await run_db(ctx, work)


def register(server: MCPServer) -> None:
    """
    Add the planning tools to a server.

    Args:
        - server (MCPServer): the server.
    """
    server.add_tool(
        lanes_get,
        description=describe(
            "What each lane (a standing stream of work) is on now, what "
            "follows, its queue, repos and the user's standing note. Worked "
            "out from item states at this moment, so it beats any handoff, "
            "file or memory that says otherwise. Only the user changes a "
            f"lane, with `xoot lane set`. {RESOLUTION}"
        ),
        annotations=READ,
    )
    server.add_tool(
        timetable_get,
        description=describe(
            "Items with a due date, earliest first: status (late, due_soon, "
            "on_track, planned; met or missed once done), days left, progress "
            f"and how often the date moved. {RESOLUTION}"
        ),
        annotations=READ,
    )
    server.add_tool(
        time_goal_set,
        description=describe(
            "Set, move or clear (due: null) the due date of a goal, batch, "
            "subtask or backlog item. Only with a date the user gave or "
            "agreed to; every move is counted. Returns the timetable. "
            f"{RESOLUTION}"
        ),
        annotations=WRITE,
    )
