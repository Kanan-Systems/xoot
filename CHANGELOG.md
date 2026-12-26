# Changelog

All notable changes to xoot. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Every release adds its entry here.

## [1.5.0] - 2026-12-26

### Added

- Dashboard **Lanes** tab: every lane side by side with what it is on now,
  what comes next, progress, open backlog and its conversations' unread
  messages. Reorder a queue, add or take off items, and pause or resume a
  lane. A change is refused when the lane changed since the page loaded.
- Dashboard **Timeline** tab: goals and their batches on one calendar, by
  weeks, months or quarters, with today and delays. Drag a line to change its
  dates, click a day to set one, and undo the last change. An item's drawer
  sets, changes and removes its dates too.
- **Goals** menu on the Tree and Timeline tabs: tick one goal or several to
  see only those. It replaces the single-goal selector; an old `?goal=` tree
  link still works.
- Open pages refresh when a lane or a date changes elsewhere, and at
  midnight.

No database migration.

## [1.4.0] - 2026-12-26

### Added

- Lanes: standing streams of work with an ordered queue of items. What a
  lane is on now is worked out from the items' states on every read and
  never stored, so a lane cannot point at a batch that has closed; a
  covered backlog item leads to its subtask, and a goal stands for its open
  batches minus those another lane has queued. Two lanes cannot queue the
  same work. `xoot lane list`, `set` and `remove`; the MCP tool `lanes_get`
  only reads, so no conversation can reassign itself.
- Timetable: an optional due date (and start date) on any goal, batch,
  subtask or backlog item, with a status (`late`, `due_soon`, `on_track`,
  `planned`, then `met` or `missed`), days left and progress. The first
  date is kept and every move is counted. `xoot due`, `xoot timetable`, and
  the MCP tools `timetable_get` and `time_goal_set`.
- `brief_get` and `xoot brief` show both. The dashboard does not yet.
- The board hook tells a conversation seated under a lane's label (`lane2`,
  or `lane2-build`) what the lane is on, with every prompt, and at session
  start counts the due dates that are late or within 3 days. Keys, labels
  and counts only.

### Changed

- Schema version 6: three new tables, no existing row changed. The database
  is first copied to `xoot.db.pre-v6`. Going back to 1.3.0 means restoring
  that copy.

## [1.3.0] - 2026-12-16

### Added

- Board notice for chat clients (Claude Desktop), which have no hooks:
  each tool result a chat client gets ends with one text line per chat
  seat of the call's project that has unread messages, naming the seat by
  label with its unread counts by sender label and goal key. Never titles
  or bodies. The project comes from the `project` argument or a `prefix:`
  key; `board_read`, `board_ack` and failed calls get no line, and seats
  joined from Claude Code are left out (their hook covers them). A notice
  that cannot be built never fails the call.
- `brief_get` gains `board_seats`: every active seat with its label, goal
  key, client and unread count. The dashboard's brief leaves it out (the
  Board tab shows seats).
- README: a Roll back section naming the last stable release (1.2.0, tag
  `v1.2.0`, schema 5), and an "In Claude Desktop" part in the board
  section. `docs/clients.md` and the `xoot-workflow` skill describe the
  chat notice.

### Changed

- No schema change: 1.3.0 runs on the schema 5 database of 1.2.0, so going
  back to 1.2.0 needs no restore.

## [1.2.0] - 2026-12-16

### Added

- Shared board: MCP tools `board_join`, `board_post`, `board_read`,
  `board_ack` and `board_leave`. Parallel conversations on one project
  take a seat on their goal under a label (`backend`, `frontend`), record
  how their goals relate and why, and leave each other messages, read only
  when needed.
- `xoot board redact MESSAGE_ID FIELD` overwrites a board message's title
  or body with `[redacted]` and purges the old text from the database
  files, like `xoot redact`. User only, after confirmation.
- Claude Code board hook: the plugin's `hooks/hooks.json` runs the new
  `xoot board hook` on SessionStart and UserPromptSubmit. It gives each
  conversation in a project its board token and, when its seat has unread
  messages, one line counting them by sender label and goal key, never
  titles or bodies. It never creates, migrates or writes the database and
  never blocks a prompt; `XOOT_BOARD_HOOK=off` silences it.
- Dashboard **Board** tab: seats with their goals and unread counts, goal
  relations and their reasons, and message threads with who has and has
  not read each message. Viewing marks nothing read. **Free seat** releases
  a seat a closed conversation left behind, and is refused (409) if the seat
  changed hands since the page loaded. API: `GET .../board` and
  `POST .../board/seats/{id}/free`; `/changes` gains `board_mark`, so the
  tab refreshes live although board writes record no events.

### Changed

- Schema version 5 (migration `0005_board.sql`): tables `board_seat`,
  `goal_relation`, `board_message` and `board_read`. The upgrade copies the
  database to `xoot.db.pre-v5` first. `xoot project delete` removes a
  project's board too, and its confirmation and result count the board's
  seats and messages.

## [1.1.1] - 2026-12-15

### Added

- Dashboard, Tree tab: every goal and batch with backlog on it gets the same
  "▸ N backlog" button as the project node, so backlog folds at every
  level. Each group starts folded past five open items, and each choice is
  remembered per project. Choices stored by 1.1.0 for the project backlog
  still apply.

## [1.1.0] - 2026-12-14

### Added

- `xoot project delete PROJECT`: deletes a project with its items,
  decisions, history, aliases and paths, in one transaction. You confirm by
  typing the key prefix (or pass `--yes`). The database is first copied to
  `<db>.pre-delete-<prefix>` (mode 0600) unless `--no-backup`. CLI only:
  there is no MCP tool and no dashboard action for it.
- Dashboard, Tree tab: the project node folds the project-level backlog
  into one "▸ N backlog" button. Past five open items it starts folded; the
  choice is remembered per project.
- Dashboard, Backlog tab: **Collapse all** and **Expand all**; a project
  backlog of more than five items starts folded.
- README: Claude Desktop set up directly on Linux (no WSL).

### Changed

- Schema version 4 (migration `0004_project_delete.sql`): the event log and
  item aliases accept deletes only while their project is being deleted.
  The upgrade copies the database to `xoot.db.pre-v4` first; a server still
  running 1.0 refuses the migrated database until it is restarted.
- `install.sh`: when the `xoot@xoot` plugin is already installed, it offers
  to refresh it (`claude plugin marketplace update`, `claude plugin
  update`) and enables it if it was disabled, instead of skipping it.
- Project reads moved from `services/project_service.py` to
  `services/project_reads.py`, bringing the former under 300 lines.

## [1.0.0] - 2026-10-01

The first public release.

### Added

- `xoot backlog`: the open backlog from the terminal, grouped like the MCP
  `backlog_list`, with `--at KEY`, `--all` for closed items too, and `--json`.
- `xoot project rename --project P`, as an alternative to the positional
  project.
- After `xoot redact <prefix> name`, a warning lists the aliases that still
  spell the old or new name, with the command to remove each one. Aliases
  are never removed automatically.
- Third-party notices (`THIRD_PARTY_NOTICES.md`) shipped inside the package,
  generated offline from the lockfiles by `scripts/gen_notices.py`.
- This changelog, and a test that keeps the version in step across
  `pyproject.toml`, the plugin manifest, this file and the README.

### Changed

- `xoot-mcp` refuses an unsafe database path at startup, with the same
  message as the dashboard, instead of failing on each tool call.
- A project rename refused in the dashboard names the field (`name` or
  `alias`) instead of `*`.
- Dashboard: when a move's plan changes before you confirm it, the second
  prompt says what changed, by title. The drawer history drops
  `version: 1 -> 2` lines and names a move's target when it is known.
- Documentation: supported platforms (Linux and WSL tested, macOS untested)
  and what the installer's hash pins do and do not enforce.

### Removed

- Unused code: `utils.keys.qualify()` and the dashboard's `lib/plan.ts`.

## [0.4.1] - 2026-10-01

### Fixed

- Dashboard: a collapsed goal or batch accepts a drop again; nodes hidden
  under a collapsed parent, or folded away as done, are still not targets.
- A server left running across an upgrade now refuses the newer database
  (`database schema version N is newer than supported M`). The supported
  version is a constant in the code, not the migration files on disk.
- Stored data that cannot be read (for example an event from a newer
  client) is reported as `StoredDataError`, naming the table, row, field
  and value and suggesting a restart, instead of "invalid arguments".

### Added

- Dashboard URLs accept a project alias as well as the key prefix.
- README: how to find and stop servers left running after an upgrade.

## [0.4.0] - 2026-10-01

### Added

- Dashboard writes: create, edit, move, capture, cover, push and decide
  from the browser, with the same two-phase confirmation as the tools.
- Moving a batch or subtask by dragging it onto a new parent in the tree.
- A drop lands on the node under the pointer, or else the one the dragged
  node covers most.

### Changed

- The dashboard refreshes live and groups the backlog and decisions.

## [0.3.1] - 2026-09-30

### Added

- Collapsing goals and batches in the tree, remembered per project.
- `xoot project rename`.

### Changed

- Tree and backlog keep the natural order of the keys.

## [0.3.0] - 2026-09-29

### Changed

- A goal-centric model replaces sessions: goals hold batches, batches hold
  subtasks, and backlog and decisions sit on any of them. Work is no longer
  tied to one conversation.
- The dashboard shows the goal tree, the backlog and the decisions.

### Removed

- Databases from xoot 0.2 or earlier are refused and cannot be upgraded.

## [0.2.0] - 2026-09-29

### Added

- A read-only dashboard (`xoot dashboard`): the item tree, backlog and
  decisions, with live refresh, a legend and help per tab.

## [0.1.0] - 2026-09-28

### Added

- The `xoot-mcp` stdio server with keyed tools and two-phase confirm
  tokens for larger changes.
- The `xoot` CLI: projects, aliases and paths, workflows as TOML, database
  stats and vacuum, and redaction.
- Paste mode for Claude in the browser (`xoot paste brief`,
  `xoot paste apply`), with a warning on likely code-page damage.
- `install.sh` and the Claude Code plugin.
- A local SQLite store with private file permissions and secure delete.

[1.2.0]: https://github.com/Kanan-Systems/xoot/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/Kanan-Systems/xoot/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/Kanan-Systems/xoot/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Kanan-Systems/xoot/compare/v0.4.0...v1.0.0
[0.4.1]: https://github.com/Kanan-Systems/xoot/compare/v0.4.0...135331c
[0.4.0]: https://github.com/Kanan-Systems/xoot/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/Kanan-Systems/xoot/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Kanan-Systems/xoot/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Kanan-Systems/xoot/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Kanan-Systems/xoot/releases/tag/v0.1.0
