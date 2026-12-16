"""
The board's unread notice for chat clients, end to end through stdio.

Claude Desktop has no hooks, so each tool result a chat client gets names
the chat seats of the call's project that have unread messages, by label
and goal key only. Claude Code gets none (its hook covers it), and
brief_get lists every seat with its unread count.
"""

from typing import Any

import pytest
from mcp import ClientSession

P = {"project": "xo"}
CHAT = "claude-ai"
LANE1 = "4f6c2a1e-0b9d-4c7e-9a51-2d3e4f5a6b7c"
LANE2 = "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"
SECRET_TITLE = "rotate the staging key"


async def _seated_pair(client: ClientSession, harness: Any) -> None:
    """Two goals, a seat on each, and one message from lane1 to lane2."""
    for title in ("Infra", "Backend"):
        await harness.ok(client, "item_create", **P, kind="goal", title=title)
    await harness.ok(
        client, "board_join", **P, goal="goal-1", label="lane1", board_token=LANE1
    )
    await harness.ok(
        client, "board_join", **P, goal="goal-2", label="lane2", board_token=LANE2
    )
    await harness.ok(
        client, "board_post", **P, board_token=LANE1, to="lane2",
        title=SECRET_TITLE, body="details in the body",
    )  # fmt: skip


def _texts(result: Any) -> list[str]:
    return [block.text for block in result.content]


@pytest.mark.usefixtures("project")
def test_chat_result_names_the_seat_with_unread(harness: Any) -> None:
    """Any tool result of the project carries the notice, without titles."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await client.call_tool("item_get", {**P, "key": "goal-1"})

    result = harness.run(scenario, client_name=CHAT)
    assert not result.is_error
    texts = _texts(result)
    assert texts[-1] == (
        "xoot board: seat lane2 has 1 unread from lane1 (goal-1). If you hold "
        "seat lane2, call board_read with your board token; if you lost it, "
        "board_join again with label lane2."
    )
    assert all(SECRET_TITLE not in text for text in texts[1:])
    assert result.structured_content["item"]["key"] == "goal-1"


@pytest.mark.usefixtures("project")
def test_qualified_key_finds_the_project(harness: Any) -> None:
    """Without a project argument, a key's qualifier names the project."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await client.call_tool("item_get", {"key": "xoot:goal-2"})

    texts = _texts(harness.run(scenario, client_name=CHAT))
    assert texts[-1].startswith("xoot board: seat lane2 has 1 unread")


@pytest.mark.usefixtures("project")
def test_notice_goes_once_read(harness: Any) -> None:
    """board_read carries no notice; after it, the next result has none."""

    async def scenario(client: ClientSession) -> tuple[Any, Any, Any]:
        await _seated_pair(client, harness)
        listed = await client.call_tool("board_read", {**P, "board_token": LANE2})
        message = listed.structured_content["unread"][0]["id"]
        opened = await client.call_tool(
            "board_read", {**P, "board_token": LANE2, "message": message}
        )
        after = await client.call_tool("brief_get", P)
        return listed, opened, after

    listed, opened, after = harness.run(scenario, client_name=CHAT)
    assert all(not t.startswith("xoot board:") for t in _texts(listed))
    assert all(not t.startswith("xoot board:") for t in _texts(opened))
    assert all(not t.startswith("xoot board:") for t in _texts(after))


@pytest.mark.usefixtures("project")
def test_claude_code_gets_no_notice(harness: Any) -> None:
    """Claude Code's hook covers it; its results stay as they were."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await client.call_tool("item_get", {**P, "key": "goal-1"})

    texts = _texts(harness.run(scenario))
    assert all(not text.startswith("xoot board:") for text in texts)


@pytest.mark.usefixtures("project")
def test_code_seats_are_left_out(harness: Any) -> None:
    """Unread messages of a seat Claude Code joined never reach a chat."""

    async def code_side(client: ClientSession) -> None:
        await _seated_pair(client, harness)

    async def chat_side(client: ClientSession) -> Any:
        return await client.call_tool("item_get", {**P, "key": "goal-1"})

    harness.run(code_side)
    texts = _texts(harness.run(chat_side, client_name=CHAT))
    assert all(not text.startswith("xoot board:") for text in texts)


@pytest.mark.usefixtures("project")
def test_no_project_no_notice(harness: Any) -> None:
    """A call that names no project (projects_list) gets no notice."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await client.call_tool("projects_list", {})

    texts = _texts(harness.run(scenario, client_name=CHAT))
    assert all(not text.startswith("xoot board:") for text in texts)


@pytest.mark.usefixtures("project")
def test_error_result_gets_no_notice(harness: Any) -> None:
    """A failed call stays a plain error."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await client.call_tool("item_get", {**P, "key": "goal-9"})

    result = harness.run(scenario, client_name=CHAT)
    assert result.is_error
    assert len(result.content) == 1


@pytest.mark.usefixtures("project")
def test_brief_lists_seats_with_unread(harness: Any) -> None:
    """brief_get lists each active seat, its goal, client and unread count."""

    async def scenario(client: ClientSession) -> Any:
        await _seated_pair(client, harness)
        return await harness.ok(client, "brief_get", **P)

    brief = harness.run(scenario, client_name=CHAT)
    assert brief["board_seats"] == [
        {"label": "lane1", "goal": "goal-1", "client": "chat", "unread": 0},
        {"label": "lane2", "goal": "goal-2", "client": "chat", "unread": 1},
    ]
