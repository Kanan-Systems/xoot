# Handover: xoot shared board (1.2.0), end of 2026-12-15

This file is a working note for the next Claude session, not project
documentation. It is untracked; do not commit it. The source of truth for
the plan is xoot itself: project `kanan` (named "xoot"), goal-5. Read
`brief_get` and goal-5 with its decisions first.

## What we are building

Rene often runs two Claude Code conversations on one project at once (a
backend and a frontend, say). Today he copies messages between them by
hand. The shared board lets them coordinate on their own:

- Each conversation takes a **seat** on the goal it works on, under a
  **label** (`backend`, `frontend`). A label is a role: a new conversation
  joining under a seated label takes it over, with its unread messages.
- Seats record **goal relations**: how one goal bears on another
  (`depends_on`, `blocks`, `shares_contract`, `related`) and why.
- Conversations leave short **messages** for one label or for `all`.
  There is no continuous chat, to save tokens: the other side gets a
  one-line "N unread from X" notice from a Claude Code hook, and opens a
  message only if it needs to.

Design decisions in xoot: goal-5/decision-1 (Rene's requirements) and
goal-5/decision-2 (identity, schema, tools, hook).

## Where we stand

| Step | xoot | State |
|---|---|---|
| 1. Storage and MCP tools | goal-5/batch-1 | Done, committed as `a95c366` on `feat/1.2.0-board`, **not pushed** |
| 2. Hooks (board token + unread notice) | goal-5/batch-2 | Not started; plan in goal-5/batch-2/subtask-1 |
| 3. Dashboard Board tab | goal-5/batch-3 | Not started |
| 4. Release 1.2.0 | goal-5/batch-4 | Not started |

Open backlog on batch-1, which keeps it from completing:
- goal-5/batch-1/backlog-1: board messages cannot be redacted (the docs
  warn not to put secrets in them).
- goal-5/batch-1/backlog-2: the `xoot project delete` confirmation does
  not count board rows (the delete itself removes them).

Installed xoot is **1.1.1** (released and tagged). The board is not
installed anywhere yet, so live sessions have no `board_*` tools.

### What step 1 contains

- Migration `src/xoot/store/migrations/0005_board.sql`, schema version 5:
  `board_seat`, `goal_relation`, `board_message`, `board_read`. No event
  rows: the board is coordination, not history.
  `services/project_delete.py` deletes these tables too.
- Services: `services/board_seats.py` (join, leave; label takeover;
  "all" is reserved) and `services/board_messages.py` (post, open_message,
  ack, `unread_summary` for the hook).
- Repositories: `repositories/board/seat_db.py`, `message_db.py`,
  `relation_db.py`. The visibility rule lives in `message_db._VISIBLE`: a
  seat sees messages addressed to it, plus messages to `all` sent after it
  was seated, never its own.
- MCP tools in `server/tools/board_tools.py`: `board_join`, `board_post`,
  `board_read`, `board_ack`, `board_leave`. Output is built in
  `server/board_render.py`.
- **Naming:** the tool argument is `board_token`, not `session`.
  `tests/server/test_tools_list.py::test_no_tool_takes_a_session` keeps
  "session" out of every tool on purpose, because an earlier design removed
  sessions. Inside the database the column is `session` and holds the
  Claude Code session id (or a generated token for clients without hooks).
- Tests: `tests/services/test_board_seats.py`,
  `tests/services/test_board_messages.py`,
  `tests/server/test_board_tools.py`, plus board entries in
  `test_id_checks.py` and `test_project_delete.py`. The 0004 migration test
  is now pinned at schema 4, like the 0003 one.
- Docs updated: README (concept bullet, migration note), docs/concepts.md
  ("Shared board"), docs/workflow.md, the xoot-workflow skill, and
  CHANGELOG (Unreleased).

## Next step: hooks (goal-5/batch-2)

The full plan is in the body of goal-5/batch-2/subtask-1. In short:

1. Add a CLI entry point, e.g. `xoot board hook`. It reads the hook JSON on
   stdin (`session_id`, `cwd`, `hook_event_name`).
2. **SessionStart:** if `cwd` resolves to an xoot project, print one line
   giving Claude its board token (the session id) and telling it to pass
   it as `board_token`. Otherwise print nothing.
3. **UserPromptSubmit:** if this session's seat has unread messages, print
   one line such as `xoot board: 2 unread from backend (goal-7)`. Labels
   and goal keys only, never titles or bodies.
4. Ship `plugin/hooks/hooks.json` at the plugin root and document how to
   opt out.
5. Never break a prompt: on any error, print nothing and exit 0. Keep it
   fast: one SQLite read, no MCP round trip.
6. Check first: whether `session_id` survives `/compact`. The docs only
   imply it does.

## Ground rules (from CLAUDE.md and Rene)

- Never `git add`, `commit`, `push` or `tag`. Rene commits; suggest a
  message ending with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- The gate is `env/bin/pre-commit run --all-files`, run as the last action
  before the completion report (5 sections). Dev env:
  `UV_PROJECT_ENVIRONMENT=env uv sync --locked`. After a version bump, run
  `uv sync` again, or the version tests fail on stale metadata.
- The security-review skill is mandatory at the end of every build.
- No emojis. Comments say why, not what.
- Rene creates GitHub releases himself; earlier ones used the CHANGELOG
  section as notes (`gh release create vX --notes-file ...`). The repo has
  no release workflow.
- The real database is `~/.local/share/xoot/xoot.db`. Check migrations on a
  private copy in the scratchpad, never on the real file.
- When a dashboard change ships, rebuild the bundle
  (`cd dashboard && npm run build`) so `src/xoot/dashboard/static` is
  updated.

## Housekeeping done this session

- Projects expertia and yuna were deleted; only kanan (named "xoot") and
  luum remain.
- Claude Desktop config `~/.config/Claude/claude_desktop_config.json` has
  the xoot MCP entry. Desktop must be fully quit (it hides in the tray)
  before that file is edited.
- Releases 1.1.0 and 1.1.1 are tagged. GitHub Release pages were created
  with `gh release create` by Rene (or still need to be; check
  `gh release list`).
