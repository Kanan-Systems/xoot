"""
The board tools end to end through stdio: two conversations seat
themselves on related goals, one leaves a message, the other sees its
title, opens it and answers; acknowledging, leaving and refusals.
"""

from typing import Any

import pytest
from mcp import ClientSession

P = {"project": "xo"}
API = "4f6c2a1e-0b9d-4c7e-9a51-2d3e4f5a6b7c"
UI = "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"


async def _two_goals(client: ClientSession, harness: Any) -> None:
    for title in ("API", "UI"):
        await harness.ok(client, "item_create", **P, kind="goal", title=title)


@pytest.mark.usefixtures("project")
def test_two_conversations_coordinate(harness: Any) -> None:
    """Join with a relation, post, list titles, open, reply, and see the reply."""

    async def scenario(client: ClientSession) -> dict[str, Any]:
        await _two_goals(client, harness)
        seen = {
            "api": await harness.ok(
                client, "board_join", **P, goal="goal-1", label="backend",
                board_token=API,
                relations=[{"goal": "goal-2", "kind": "shares_contract",
                            "reason": "the export JSON shape"}],
            ),
            "ui": await harness.ok(
                client, "board_join", **P, goal="goal-2", label="frontend",
                board_token=UI,
            ),
        }  # fmt: skip
        seen["post"] = await harness.ok(
            client, "board_post", **P, board_token=API, to="frontend",
            title="export rows gained a currency field", body="It is ISO 4217.",
        )  # fmt: skip
        seen["list"] = await harness.ok(client, "board_read", **P, board_token=UI)
        message = seen["list"]["unread"][0]["id"]
        seen["open"] = await harness.ok(
            client, "board_read", **P, board_token=UI, message=message
        )
        await harness.ok(
            client, "board_post", **P, board_token=UI, reply_to=message,
            title="thanks, rendering it", body="",
        )  # fmt: skip
        seen["back"] = await harness.ok(client, "board_read", **P, board_token=API)
        return seen

    seen = harness.run(scenario)
    assert seen["api"]["seat"]["label"] == "backend"
    assert seen["api"]["relations"] == [
        {
            "from_goal": "goal-1",
            "to_goal": "goal-2",
            "kind": "shares_contract",
            "reason": "the export JSON shape",
            "by": "backend",
        }
    ]
    assert [s["label"] for s in seen["ui"]["seats"]] == ["backend", "frontend"]
    assert [s["you"] for s in seen["ui"]["seats"]] == [False, True]
    assert seen["post"]["message"]["to"] == "frontend"
    listed = seen["list"]["unread"]
    assert [(m["sender"], m["title"], m["body"]) for m in listed] == [
        ("backend", "export rows gained a currency field", None)
    ]
    assert seen["open"]["message"]["body"] == "It is ISO 4217."
    assert seen["open"]["unread"] == []
    assert [(m["sender"], m["reply_to"]) for m in seen["back"]["unread"]] == [
        ("frontend", listed[0]["id"])
    ]


@pytest.mark.usefixtures("project")
def test_a_token_is_made_without_the_hook(harness: Any) -> None:
    """A chat client with no hook gets a token back and can use it."""

    async def scenario(client: ClientSession) -> tuple[Any, Any]:
        await _two_goals(client, harness)
        joined = await harness.ok(
            client, "board_join", **P, goal="goal-1", label="desktop"
        )
        again = await harness.ok(
            client, "board_read", **P, board_token=joined["board_token"]
        )
        return joined, again

    joined, again = harness.run(scenario, client_name="claude-ai")
    assert len(joined["board_token"]) >= 20
    assert joined["seat"]["client"] == "chat"
    assert again["seat"]["label"] == "desktop"


@pytest.mark.usefixtures("project")
def test_ack_and_leave(harness: Any) -> None:
    """Acknowledged messages leave the list; a left seat frees its label."""

    async def scenario(client: ClientSession) -> tuple[Any, Any, Any]:
        await _two_goals(client, harness)
        await harness.ok(
            client, "board_join", **P, goal="goal-1", label="backend", board_token=API
        )
        await harness.ok(
            client, "board_join", **P, goal="goal-2", label="frontend", board_token=UI
        )
        for title in ("one", "two"):
            await harness.ok(
                client, "board_post", **P, board_token=API, to="all", title=title,
                body="",
            )  # fmt: skip
        listed = await harness.ok(client, "board_read", **P, board_token=UI)
        ids = [m["id"] for m in listed["unread"]]
        acked = await harness.ok(client, "board_ack", **P, board_token=UI, messages=ids)
        left = await harness.ok(client, "board_leave", **P, board_token=API)
        return listed, acked, left

    listed, acked, left = harness.run(scenario)
    assert [m["to"] for m in listed["unread"]] == ["all", "all"]
    assert (acked["acknowledged"], acked["unread"]) == (2, [])
    assert left["left"] == "backend"
    assert [s["label"] for s in left["seats"]] == ["frontend"]
    assert left["seat"] is None


@pytest.mark.usefixtures("project")
def test_refusals_are_safe(harness: Any) -> None:
    """Board errors name labels, keys and ids only; never message text."""

    async def scenario(client: ClientSession) -> list[str]:
        await _two_goals(client, harness)
        await harness.ok(
            client, "board_join", **P, goal="goal-1", label="backend", board_token=API
        )
        return [
            await harness.error(
                client, "board_post", **P, board_token=API, to="nobody",
                title="secret plans", body="secret body",
            ),
            await harness.error(
                client, "board_post", **P, board_token=API, title="t", body="b"
            ),
            await harness.error(client, "board_read", **P, board_token=UI),
            await harness.error(
                client, "board_join", **P, goal="goal-1", label="all", board_token=UI
            ),
        ]  # fmt: skip

    errors = harness.run(scenario)
    assert "no seat is labelled nobody" in errors[0]
    assert all("secret" not in error for error in errors)
    assert "name a seat's label or all" in errors[1]
    assert "holds no seat" in errors[2]
    assert "reserved" in errors[3]
