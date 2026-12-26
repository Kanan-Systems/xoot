# xoot

Keep goals, batches and subtasks straight across Claude conversations.

The name comes from Mayan, where *xoot* can mean "split".

[![License](https://img.shields.io/github/license/Kanan-Systems/xoot)](LICENSE)
[![backend-gates](https://github.com/Kanan-Systems/xoot/actions/workflows/backend-gates.yml/badge.svg)](https://github.com/Kanan-Systems/xoot/actions/workflows/backend-gates.yml)

xoot is a local tracker that Claude reads and writes through MCP. Work
belongs to goals, not to conversations, so any number of chats and Claude
Code agents can work on the same goal. Work starts from a brief.
Side work is captured as backlog the moment it shows up, and decisions are
recorded with their rationale. Conversations working on the same project
at the same time, a backend and a frontend say, coordinate on a shared
board instead of through you. Lanes say what each stream of work is on now,
and a timetable tracks due dates. You can see and edit the work itself in a
local dashboard.

![The Tree tab: goals, batches and subtasks, with backlog beside the work it sits on](docs/screenshots/tree.png)

Status: 1.5.0. Changes per release:
[CHANGELOG.md](CHANGELOG.md).
Last stable release: 1.3.0 (tag `v1.3.0`, database schema 5). To go
back to it, see [Roll back](#roll-back).

## How the pieces fit

```mermaid
flowchart LR
    code["Claude Code<br/>(plugin: skill + hook)"] -- "MCP over stdio" --> mcp["xoot-mcp"]
    code -- "hook: board notice" --> hook["xoot board hook"]
    desktop["Claude Desktop<br/>(through wsl.exe)"] -- "MCP over stdio" --> mcp
    web["Claude in a browser"] -. "copy and paste" .-> cli["xoot CLI<br/>(incl. xoot paste)"]
    browser["Your browser"] -- "HTTP on 127.0.0.1" --> dash["xoot dashboard"]
    mcp --> db[("xoot.db<br/>SQLite")]
    cli --> db
    dash --> db
    hook -. "read only" .-> db
```

All state is one SQLite file, `xoot.db`. Each Claude client starts the MCP
server, `xoot-mcp`, and talks to it over stdio. The Claude Code plugin adds
the `xoot-workflow` skill on top, and a hook that runs `xoot board hook` to
tell each conversation about unread [board](#parallel-conversations-the-shared-board)
messages. The `xoot` CLI registers projects, shows
the tracker, carries changes for chats without MCP (`xoot paste`) and
serves the dashboard. Everything runs on your machine: xoot makes no
outbound network requests, and the dashboard listens on 127.0.0.1 only.

## Requirements

- Linux and Windows with WSL are supported and tested. macOS is untested.
- [uv](https://docs.astral.sh/uv/), and Python 3.12. `install.sh` uses the
  version in `.python-version` (3.12); CI also tests 3.13. No Node: the
  dashboard ships prebuilt.
- WSL only: Claude Desktop reaches the server through `wsl.exe`, and
  `xoot dashboard --open` uses `wslview` (Ubuntu package `wslu`).

## Install

From a clone, check out the latest release tag and run the installer:

```sh
git clone https://github.com/Kanan-Systems/xoot.git
cd xoot
git fetch --tags && git checkout "$(git describe --tags --abbrev=0)"
./install.sh --dry-run     # prints every action, runs none
./install.sh               # --yes installs the Claude Code plugin without asking
xoot --version
```

`install.sh` runs `uv tool install --reinstall` with the Python from
`.python-version` and the versions pinned in `uv.lock`, checks `xoot
--version`, offers the Claude Code plugin (when `xoot@xoot` is already
installed it offers to refresh it instead, and enables it if it was
disabled; skipped if xoot is registered another way) and on WSL prints the
Claude Desktop entry. It never
uses sudo, downloads nothing itself and edits no rc or Windows files. Keep
the checkout in place: the plugin marketplace and the uv install point at
it; after moving it, run `install.sh` again. `xoot` and `xoot-mcp` land in
`uv tool dir --bin`; if that is not on your PATH, the installer prints
`warning: <dir> is not on PATH`, and you add it yourself. uv may also
suggest `uv tool update-shell`: that command edits your shell rc files to
add the directory.

Manual alternative, run from the checkout:

```sh
pins=$(mktemp)
uv export --quiet --frozen --no-dev --no-emit-project --format requirements-txt -o "$pins"
uv tool install --reinstall --python "$(cat .python-version)" --constraints "$pins" .; rm -f "$pins"
```

The exported file carries the sha256 hashes from `uv.lock`, but `uv tool
install` (tested with uv 0.9.8) does not check them: it pins versions only.
A constraints file with a changed hash still installs, and uv 0.9.8 has no
`uv tool install` option that enforces them. The versions are pinned; the
downloads are only as trustworthy as the index (PyPI over HTTPS).

## Quick start

A project is one tracked body of work, registered with one or more
directories (`xoot project add-path` adds more), so it is not tied to one
repository. Register it once, from its directory:

```sh
cd ~/code/csvtool
xoot init --prefix csv --name "CSV tool" --alias csv-tool
```

The prefix qualifies the project's keys and never changes: 2-32 lowercase
letters or digits, starting with a letter, no dashes (aliases may have
dashes). Inside a registered directory the CLI and Claude Code resolve the
project; anywhere else, pass the prefix or an alias.

## Using xoot with Claude

Use Claude Code or Claude Desktop when they can reach xoot: the tracker is
read and written live. Use paste mode for Claude in a browser, where there
is no connection and you carry each change across by hand.

### Claude Code

Register xoot once, at user scope, in **one** of these two ways. Registering
it both ways serves every tool twice.

1. **The plugin** (what `install.sh` offers) gives you the MCP server, the
   `xoot-workflow` skill and the shared board's hook:

   ```sh
   claude plugin marketplace add --scope user /path/to/xoot
   claude plugin install --scope user xoot@xoot
   ```

   The plugin starts `xoot-mcp` and `xoot` by name, so `uv tool dir --bin`
   must be on the PATH Claude Code starts with. Its hook tells each
   conversation its board token and, when it has any, how many board
   messages wait unread (see [Clients](docs/clients.md#the-board-hook)).
2. **`claude mcp add`** gives you the server alone, without the skill:

   ```sh
   claude mcp add xoot --scope user -- "$(uv tool dir --bin)/xoot-mcp"
   ```

3. Start Claude Code inside a registered project directory. The project
   resolves from there, so calls need no `project` argument.
4. To check that it works, ask Claude to call `projects_list`. It returns
   your projects and the database file the server uses.

### Claude Desktop

On Linux, Desktop starts `xoot-mcp` directly. Its config file is
`~/.config/Claude/claude_desktop_config.json`; quit Desktop before editing
it, because a running Desktop rewrites the file. Add the `xoot` entry
inside `"mcpServers"` (create that object if the file has none), with the
absolute path `command -v xoot-mcp` prints, then start Desktop again:

```json
{
  "mcpServers": {
    "xoot": {
      "command": "/home/you/.local/bin/xoot-mcp",
      "args": []
    }
  }
}
```

Keep every other key the file already holds. As on Windows, pass the
project (prefix or alias) in every Desktop chat.

On Windows the server runs inside WSL, and Desktop starts it through
`wsl.exe`.

1. Install xoot inside WSL with `./install.sh`. On WSL it prints the
   `xoot` entry, inside `"mcpServers"`, with your distro name and the
   absolute `xoot-mcp` path.
2. In Claude Desktop, open **Settings > Developer > Edit Config**. If the
   file is empty or holds `{}`, use this complete config, with the distro
   and path `install.sh` printed:

   ```json
   {
     "mcpServers": {
       "xoot": {
         "command": "wsl.exe",
         "args": ["-d", "Ubuntu-24.04", "/home/you/.local/bin/xoot-mcp"]
       }
     }
   }
   ```

   If it already has an `mcpServers` object, add only the `"xoot": {...}`
   entry inside it, with a comma after the entry before it. Do not add a
   second `mcpServers` key.

3. Fully quit Desktop after every config change: end it in Task Manager,
   because closing the window leaves it running. Then start it again.
4. In every Desktop chat, have Claude pass the project (prefix or alias).
   The server's working directory is `/mnt/c/WINDOWS/System32`, which is
   no project's directory.

Two server processes per Desktop launch, on the same database, are normal
([Clients](docs/clients.md) has the measured details).

### Claude in the browser (paste mode)

claude.ai in a browser has no connection to xoot. Paste mode carries each
change across by copy and paste:

1. `xoot paste brief --project csv` prints a brief (at most 16 KiB: the
   workflow, items in flight with versions, recent decisions, the reply
   protocol). Paste it into the chat.
2. Claude answers with at most one fenced `xoot` block. Copy the reply with
   the copy button under the whole message; a code block's own button drops
   the fence lines.
3. `xoot paste apply reply.md` (or `-` for stdin) prints the plan to
   stderr, asks y/N on the terminal (`--yes` without one) and applies the
   whole block in one transaction, or nothing.
4. Paste the `xoot-receipt` block it prints back into the chat, so the next
   block uses current versions.

A block looks like this. `ref` names a record created in the block, and
later ops refer to it as `"$ref"`:

````text
```xoot
{"xoot": 2, "project": "csv", "ops": [
  {"op": "item_create", "ref": "g", "kind": "goal", "title": "CSV export"},
  {"op": "item_create", "ref": "b", "kind": "batch", "title": "Writer", "parent": "$g"},
  {"op": "item_create", "ref": "t", "kind": "subtask", "title": "Quote cells", "parent": "$b"},
  {"op": "item_update", "key": "$t", "changes": {"state": "active"}},
  {"op": "capture", "found_on": "$t", "title": "Handle BOM", "body": "Excel adds one"}
]}
```
````

Limits: 1-100 ops per block, at most 256 KiB per reply. Ops: `item_create`,
`item_update`, `capture`, `backlog_cover`, `backlog_push`,
`decision_record`, `decision_update`. Writes are recorded as `claude`,
client `paste`. On WSL, this alias applies the reply on the Windows
clipboard:

```sh
alias xpaste='powershell.exe -NoProfile -Command "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw" | xoot paste apply -'
```

A legacy code page can silently turn "—" into "-" or accents into "?"; the
plan flags it as POSSIBLE ENCODING DAMAGE, so read the titles before y.

## Parallel conversations: the shared board

When two or more conversations, in Claude Code or in Claude Desktop, work
on one project at the same time, they coordinate on the board instead of through you copying messages
between them. Each conversation takes a **seat** on the goal it works on,
under a **label** such as `backend` or `frontend`. It records how its goal
relates to the others and why, and leaves the others short **messages**.
Nothing is pushed into a conversation: in Claude Code, before each prompt
you send, the plugin's hook adds one line such as `xoot board: 2 unread
from backend (goal-7)`; in Claude Desktop, the same kind of line comes
with each xoot tool result (see [In Claude Desktop](#in-claude-desktop)).
Claude opens a message only if it needs it.

### Before you start

- xoot 1.2.0 or later, with the Claude Code **plugin** installed (the hook
  comes with it; see [Claude Code](#claude-code)), and `xoot` on the PATH
  Claude Code starts with.
- The goals exist in xoot, e.g. goal-7 for the backend and goal-8 for the
  frontend. Plan them first, in a chat or in one of the conversations.
- Each conversation is started inside a registered project directory. That
  is what makes the hook give it its board token at start.
- For Claude Desktop chats: xoot 1.3.0 or later, and xoot in Desktop's
  config (see [Claude Desktop](#claude-desktop)). Desktop and Claude Code
  share one board per project, since both use the same database.

### Start each conversation

Tell each conversation its role, its goal, and when to write to the other.
For example, in the backend conversation:

> You're the **backend** conversation for xoot goal-7. Read the brief and
> goal-7. Take a board seat as `backend` on goal-7, and record that goal-7
> `shares_contract` with goal-8 because the frontend consumes the /items
> API. Post to `frontend` only when the API contract changes or you're
> blocked on them.

And in the frontend conversation:

> You're the **frontend** conversation for goal-8. Read the brief and
> goal-8. Take a board seat as `frontend` on goal-8. Check the board for how
> goal-8 relates to other goals, and message `backend` if you need an API
> change.

`board_join` answers with every seat, its goal and the recorded relations,
so the second conversation sees the first one's seat and why the goals are
coupled.

**Labels** are roles, not names: lowercase, starting with a letter, then
letters, digits or dashes, 2-32 characters (`backend`, `api-v2`, `docs`).
`all` is reserved for messages to every seat. A label is held by one
conversation at a time; a new conversation that joins under a seated label
takes it over, unread messages included, so a fresh conversation can pick
up a role from a closed one. A conversation holds one seat; joining again
moves it. There is no limit on seats, and several may sit on one goal.

**Relations** say how one goal bears on another: `depends_on`, `blocks`,
`shares_contract` or `related`, always with a reason.

### While they work

- Each prompt you send tells a conversation, in one line, whether it has
  unread messages and from whom. It then lists their titles
  (`board_read`), opens the ones it needs, and marks the rest read
  (`board_ack`).
- A conversation is not woken by a message: it sees the notice with the
  next prompt you send it. The board saves you the copying, not the
  prompting.
- Ask for a message when it matters ("tell frontend the field was
  renamed"), or trust the `xoot-workflow` skill, which has Claude post only
  what the other side must act on: a changed contract, a blocker, a
  question.
- Keep secrets out of messages. If one slips in, `xoot board redact
  MESSAGE_ID body` overwrites it (the id is the `#N` the Board tab shows).

### Handing a seat to a new conversation

When a conversation grows too long and you continue in a new one with a
handover, the new one takes over the role and its seat. Add one line to
the handover:

> Take over the board seat `backend` on goal-7, then read your unread
> board messages.

The new conversation gets its own board token from the hook and joins
under the same label; joining under a seated label takes that seat over.
It keeps the seat's unread messages, its history and the relations
recorded under it, and the other conversations keep writing to `backend`
without noticing the switch. Nothing needs freeing first. The old
conversation no longer holds the seat; do not keep using it for the role,
since joining again would take the seat back.

`/compact` needs none of this: the conversation keeps its session, and so
its seat. `/branch` and `--fork-session` start a new session, which joins
the same way.

### In Claude Desktop

Desktop has no hooks and runs one xoot server for all its chats, so xoot
cannot tell which chat is calling. Instead, every xoot tool result a chat
gets ends with one line per **chat seat** of that project that has unread
messages, for example:

> xoot board: seat lane2 has 1 unread from lane1 (goal-3). If you hold
> seat lane2, call board_read with your board token; if you lost it,
> board_join again with label lane2.

The chat holding `lane2` recognizes its label and reads; the others ignore
the line. Only labels and goal keys appear, never titles or bodies, and
`brief_get` lists every seat with its unread count. Claude Code seats are
left out of these lines, since their hook already tells them.

- **The token.** `board_join` without a token makes one and returns it; the
  chat keeps it in its context. A chat that has lost it joins again under
  the same label: that takes the seat over, unread messages included.
- **The project.** The line comes only when the call names its project
  (the `project` argument or a `prefix:` key), which chats do anyway.
- **Project instructions.** Put the seat in the Desktop project's
  instructions, for example: "At the start, read the brief and take the
  board seat `lane2` on goal-6 of project luum. Post to `lane1` only when
  the contract changes or you are blocked."

### When a conversation is done

Ask it to leave its seat (`board_leave`). If the conversation is already
closed, free its seat from the dashboard's **Board** tab. Messages and
relations stay on the board either way.

### What the board costs

The token line at session start, then one line per prompt only while
something is unread (a seat in a [lane](#lanes-who-works-on-what-now) also
gets one short line per prompt naming its current item); message bodies only when Claude opens them. The hook
reads the database once (about 0.3 s) and never writes to it. To turn the
hook off and keep the plugin's server and skill, set `XOOT_BOARD_HOOK=off`
in the `env` block of Claude Code's `settings.json` (see
[Clients](docs/clients.md#the-board-hook)).

### Which setup to use

The board is built for separate **Claude Code conversations on your
machine**, each with its own context, compacting on its own and lasting as
long as its work does. It fits best when the streams run in parallel for a
while and share a contract: an API and its client, a schema and its
consumers.

- One conversation, or work that is not parallel, gains nothing from it.
- Claude Desktop chats are seats like any other; they learn of unread
  messages from the line on each xoot tool result instead of a hook.
- Everything in xoot is local: the database is on your machine and the MCP
  server is a local process. Claude sessions that run in the cloud cannot
  reach it, so the board does not connect them. Tools that coordinate
  cloud-run threads through their own coordinator already relay between
  them; use one or the other for a given piece of work.

More: [Concepts](docs/concepts.md#shared-board) and
[Workflow](docs/workflow.md#two-coding-conversations-side-by-side).

### Several projects at once

One database holds every project, and each project has its own items,
decisions and board. Starting a second project leaves the first one's
goals, seats and unread messages as they are.

Say `shop` is tracked already, with conversations seated as `backend` and
`frontend`, and you start `notes`:

1. Register the new project from its first directory, then add the others:
   ```sh
   cd ~/code/notes-api
   xoot init --prefix notes --name "Notes" --alias notes
   xoot project add-path ~/code/notes-web --project notes
   ```
2. Plan its goals in a conversation started in one of those directories.
3. Start each of its conversations inside a `notes` directory and seat it
   on a `notes` goal. Reusing the labels `backend` and `frontend` is fine:
   a label is unique within its project, so `notes` seats never take over
   `shop` seats.

How a conversation knows its project:

- **Claude Code**: by the directory it was started in. The longest
  registered path containing it wins, so a directory registered to `notes`
  inside a folder registered to another project belongs to `notes`. The
  hook reports only that project's board, whatever `--add-dir` adds.
- **Every client**: a `project` argument or a `prefix:` key on a call
  overrides the directory, which is how a conversation reads another
  project. Pass it whenever the directory alone is ambiguous.

A board does not cross projects: a `notes` seat cannot post to a `shop`
seat. Work one project needs from another goes in as a backlog item on the
other project (or through you).

Directories shared by several projects, such as common infrastructure,
belong to one registered project of their own. Give them a conversation
seated there, so the product projects do not both edit them.

## Lanes: who works on what now

A lane is a standing stream of work, such as `backend`, with a **queue** of
items you give it. The lane is on the first item of its queue that is still
open. xoot works that out from the items' states each time it is asked and
stores it nowhere, so when a batch closes, the lane has already moved on:
there is no file or note to update.

```text
$ xoot lane set lane1 --queue goal-7/batch-3 goal-8 --repos web
$ xoot lane set lane2 --queue goal-9/batch-6 --note "No prod work."
$ xoot lane list
lane1 (on)
  now:   goal-7/batch-3  Deploy
  then:  goal-8/batch-1  Sign-in
  queue: goal-7/batch-3, goal-8
  repos: web
...
```

- A **goal** in a queue stands for its open batches, in order, without the
  ones another lane has queued. A covered **backlog** item stands for the
  subtask that covers it.
- Two lanes cannot queue the same item, or a batch and something inside it.
- `set` changes only the options you give; `--queue` replaces the whole
  queue. `--off` pauses a lane, `--on` resumes it.
- **Only you change a lane**, with this command or in the dashboard's
  [Lanes tab](#dashboard). Conversations read it
  (`lanes_get`, `brief_get`) and cannot reassign themselves.
- Give a lane the label its conversations use on the
  [board](#parallel-conversations-the-shared-board). A seat labelled `lane2`,
  or `lane2-build`, then hears with every prompt what the lane is on:
  `xoot lane: lane2 is on goal-9/batch-6.`

## Timetable: due dates

Any goal, batch, subtask or backlog item can have a due date, and a start
date if you want one:

```text
$ xoot due goal-9 2027-02-26
$ xoot due goal-9/batch-1 2027-01-22 --start 2027-01-04
$ xoot timetable
today: 2026-12-26
due         status    when      key             progress     title
2027-01-22  planned   27d left  goal-9/batch-1  1 of 5 done  Prod infrastructure  [starts 2027-01-04]
2027-02-26  on_track  62d left  goal-9          0 of 6 done  Prod launch
```

- Open items are `late`, `due_soon` (3 days or less), `planned` (the start
  is ahead) or `on_track`. Closed ones, shown with `--all`, `met` or
  `missed` their date.
- Moving a date keeps the first one and counts the moves, so a plan that
  slips shows it. An item due after the goal or batch it sits in is marked.
- `xoot due KEY --clear` takes an item off.
- In a chat, ask Claude to set the dates you agree on (`time_goal_set`) or
  to show what is due (`timetable_get`). A new Claude Code conversation is
  told when something is late or due soon.

Dates are calendar days in your own time zone. The dashboard's
[Timeline tab](#dashboard) draws them and edits them.

## Using xoot from the terminal

> **The CLI cannot create items or change their state or parent.** Do that
> from a chat (MCP), the dashboard, or paste mode.

The everyday commands, with output from a demo project:

```text
$ xoot brief --project csv     # excerpt
Open goals
  key     state  batches      backlog  title
  goal-1  open   0 of 1 done  1        CSV export

$ xoot tree --project csv --all
goal-1                        goal     open (open)      CSV export
  goal-1/batch-1              batch    open (open)      Writer
    goal-1/batch-1/subtask-1  subtask  active (active)  Quote cells
    goal-1/batch-1/backlog-1  backlog  open (open)      Handle BOM
```

```text
$ xoot backlog --project csv          # read-only; --all adds closed, --at KEY narrows
on goal-1 (goal backlog)
  goal-1/backlog-1  open (open)  Document the format  (found on goal-1)
on goal-1/batch-1 (batch backlog)
  goal-1/batch-1/backlog-1  open (open)  Handle BOM  (found on goal-1/batch-1/subtask-1)
```

```sh
xoot project list                                     # every project and the database in use
xoot project rename --project csv --name "CSV toolkit" --yes   # never the prefix
xoot project delete csv                               # type the prefix to confirm; backs up first
xoot workflow export --project csv -o workflow.toml   # the state names, as TOML
xoot redact goal-1/batch-1/backlog-1 body --project csv   # clears a field and its history
xoot db stats                                         # schema version, sizes, row counts
```

`--db PATH` and `--json` go before the command or after the action: `xoot
--json project list` and `xoot project list --json` work, `xoot project
--json list` is a usage error (exit 2). Commands that remove or rewrite data
ask y/N, and need `--yes` without a terminal; answering anything but y
exits 1. Exit codes: 0 ok, 1 refused, 2 usage, 3 database (or dashboard
port) unavailable. Full reference: [docs/cli.md](docs/cli.md).

Aliases are kept when a project's name changes or is redacted; remove one
that spells the old name with `xoot project remove-alias ALIAS --project
PREFIX`. After `xoot redact <prefix> name`, a warning lists those aliases
with the command for each; none is removed for you.

## Dashboard

```sh
xoot dashboard [--port N] [--open]
```

It serves a web view and editor on 127.0.0.1 (port 7373 unless `--port`
says otherwise), in the foreground until Ctrl+C, and prints one URL:

```text
http://xoot.localhost:7373/?token=<per-launch token>
```

Open it in a browser on the same machine. The token is new at every launch
and is swapped for a cookie on first use; `--open` opens the browser with a
one-time code instead of the token. `xoot dashboard` honours `--db`.

**Tree.** Goals, batches and subtasks with their backlog. Done and dropped
work stays hidden until "Show done and dropped"; focus on a goal or batch,
collapse branches, add a **New goal**. The project node, and every goal and
batch with backlog on it, folds that backlog into one "▸ N backlog" button;
past five open items a group starts folded, and your choices are remembered
per project. Clicking an item opens its drawer:
edit title, state and body, add the child kind, capture backlog, move a
batch or subtask ("Move to…"), record a decision. To drag, double-click a
batch or subtask to arm it, then drop it on its new parent.

![An item's drawer in edit mode](docs/screenshots/drawer.png)

**Lanes.** Every lane side by side: what it is on now, what comes next, its
progress and open backlog, and which of its conversations have unread
messages. Reorder the queue with the arrows, add any open item, take one
off, or pause the lane. Creating or removing a lane, and its repos and note,
stay in the terminal (`xoot lane set`).

**Timeline.** Goals and their batches on one calendar, by weeks, months or
quarters. A line runs from an item's start to its due date, the diamond;
dashes up to today show a delay. Drag a line to move both dates or an end to
change one, and click a day to give an item without a date one. **Undo**
takes the last change back. Point at a line for its status, progress and the
date first agreed; click it to open the item, where dates are typed or
removed.

**Goals menu.** On the Tree and Timeline tabs, tick the goals to see; project
backlog is hidden while any is ticked. The choice is kept per project in your
browser.

**Backlog.** Open backlog grouped goal > batch, then the project backlog,
filterable by goal and batch. **Collapse all** and **Expand all** fold every
group at once; a project backlog of more than five items starts folded. **Cover** turns an item into a subtask in a
batch you choose; **Push up** moves it one level up.

![The Backlog tab: open backlog grouped by goal and batch](docs/screenshots/backlog.png)

**Decisions.** Decisions grouped goal > batch > subtask, filterable by goal,
level and status. You can record a decision, optionally superseding an
older one, and edit its title, body and status.

![The Decisions tab: decisions grouped by the goal, batch and subtask they were made on](docs/screenshots/decisions.png)

**Board.** The shared board: which conversation holds a seat on which
goal, with its unread count; how the goals relate and why; and the
messages as threads, with who has read each one. Looking marks nothing
read. **Free seat** releases a seat a closed conversation left behind; it
is refused if another conversation took the seat over since the page
loaded.

A move, a push and a drop of an item with children show what will happen
in plain words and apply only once confirmed. An edit to a record someone
changed meanwhile is refused with what changed; nothing is merged. The
views refresh every two seconds; the project can be renamed (or given an
alias) next to the project switcher.

![A move confirmation in plain words](docs/screenshots/move-confirm.png)

Security in short: only `xoot.localhost`, `localhost` and `127.0.0.1` on
the served port are answered, every API request needs the per-launch
cookie, and writes also need the dashboard's own Origin. See
[SECURITY.md](SECURITY.md#dashboard).

## Concepts

- A project holds **goals**, goals hold **batches**, batches hold
  **subtasks**. **Backlog** is work found along the way, on a batch, a goal
  or the project.
- Keys are nested paths (`goal-1/batch-2/subtask-3`, `goal-1/backlog-5`);
  a moved item's old key keeps resolving.
- Batches and goals complete on their own once every child is done or
  dropped and no open backlog sits on them, and reopen on new open work.
- Open backlog blocks completion until it is **covered** (becomes a
  subtask), **resolved** (set done) or **pushed up** (batch to goal to
  project).
- **Decisions** (locked, deferred, superseded) belong to the goal, batch or
  subtask they were made on.
- The **shared board** lets parallel conversations on one project (backend
  and frontend, say) take a seat on their goal, record how their goals
  relate and why, and leave each other messages they read when told.

- A **lane** is a stream of work with a queue of items; a **time goal** is
  an item's due date. Neither changes an item.

Details: [Concepts](docs/concepts.md) and [Workflow](docs/workflow.md).

## Manual steps checklist

What you still do by hand:

- [ ] Install uv; clone xoot, check out the latest tag, run `./install.sh`.
- [ ] Put `uv tool dir --bin` on your PATH if the installer warns.
- [ ] Run `xoot init --prefix <prefix>` once per project directory.
- [ ] Claude Desktop: add the `xoot` entry (printed by the installer on
      WSL; see [Claude Desktop](#claude-desktop) on Linux), then fully quit
      and restart it.
- [ ] `XDG_DATA_HOME` set: add `"--db", "<path>/xoot/xoot.db"` to Desktop's
      `args`, and start Claude Code from a shell where it is set
      ([Clients](docs/clients.md#environment)).
- [ ] WSL with `xoot dashboard --open`: install `wslu` (for `wslview`), or
      open the printed URL yourself.
- [ ] After every upgrade, restart Claude Code and fully restart Desktop.
- [ ] Shared board: start each parallel conversation inside the project
      directory and give it its role, goal and label
      ([how](#start-each-conversation)); free the seats of conversations
      you closed without leaving.

## Upgrade, uninstall, data and backups

**Upgrade:** check out the new tag, run `./install.sh` again, then restart
the clients (a running server keeps the code it started with).

A server started before the install keeps running the old code against the
newly migrated database, and its tool calls fail (see
[Troubleshooting](#troubleshooting)). After every upgrade, make sure none is
left:

1. Quit Claude Desktop completely: end it in Task Manager, because closing
   the window leaves it, and the servers it started inside WSL, running.
   Exit every Claude Code session as well.
2. List the servers still running, then compare each one's start time
   with the install time (the time `install.sh` wrote the `xoot-mcp`
   entry point). A server that started before the install is stale:

   ```sh
   pgrep -af xoot-mcp
   ps -o pid,lstart,args -p <pid>
   stat -c '%y' "$(command -v xoot-mcp)"
   ```

3. Stop them all with `pkill -f xoot-mcp`. It also stops the server of
   any Claude Code session that is still open; restart that session
   afterwards.
4. Start the clients again. `pgrep -af xoot-mcp` now lists only servers
   started after the install, and `xoot-mcp --version` prints the version
   they run.

**Migration:** 1.4.0 migrates the database to schema version 6 (lanes and
due dates) and first copies it to `xoot.db.pre-v6`. A server still running
1.3 then refuses the database: stop it as above.

1.2.0 migrates the database to schema version 5 (the
shared board's tables) and first copies it to `xoot.db.pre-v5`. A server
still running 1.1 then refuses the database: stop it as above. The board's
hook ships in the plugin, so answer yes when `install.sh` offers to refresh
the installed plugin (or run `claude plugin marketplace update xoot` and
`claude plugin update --scope user xoot@xoot`), then restart Claude Code. A
conversation started in a project directory then opens with a `xoot
board:` line.

1.1.0 migrated the database to schema version 4 (it lets
`xoot project delete` remove a project's history) and first copied it to
`xoot.db.pre-v4`. A server still running 1.0 then refused the database
with `database schema version 4 is newer than supported 3`: stop it as
above.

0.4.0 migrated an existing database to schema version 3 and
first copied it to `xoot.db.pre-v3` beside it (mode 0600; only the newest
such copy is kept). There is no downgrade without that copy: an older xoot
refuses the migrated file with `database schema version 3 is newer than
supported 2`. Databases from xoot 0.2 or earlier are refused and cannot be
upgraded; move the file aside and run `xoot init` again.

**Data:** `$XDG_DATA_HOME/xoot/xoot.db` (default
`~/.local/share/xoot/xoot.db`); `--db PATH` on `xoot` and `xoot-mcp` picks
another file. A new directory gets mode 0700 and a new database 0600. On
every open, a data directory, database, WAL or SHM file that is a symlink,
has another owner or any group/other bit set is refused, never chmod-ed, so
a `--db` inside a shared directory such as `/tmp` fails.

**Backup** through SQLite's backup API, consistent while clients run (needs
`python3` on PATH):

```sh
(umask 077; python3 -c 'import sqlite3, sys; s = sqlite3.connect(sys.argv[1]); d = sqlite3.connect(sys.argv[2]); s.backup(d); d.close(); s.close()' ~/.local/share/xoot/xoot.db ~/xoot-backup.db)
```

To restore, stop every client and the dashboard, remove any `xoot.db-wal`
and `xoot.db-shm`, and copy the backup over `xoot.db` (mode 0600).

**Uninstall:**

```sh
# Claude Code, installed as the plugin:
claude plugin uninstall xoot@xoot
claude plugin marketplace remove xoot
# Claude Code, registered with claude mcp add instead:
claude mcp remove xoot
# Then the tool itself:
uv tool uninstall xoot
```

Also remove `xoot` from Claude Desktop's config. The database is kept:
delete `$XDG_DATA_HOME/xoot/` (default `~/.local/share/xoot/`) or your
`--db` file yourself.

### Roll back

The last stable release is **1.3.0** (tag `v1.3.0`, database schema 5).
To return to it from a later release:

1. Stop every client and the dashboard as in the upgrade steps above.
2. If the later release migrated the database past schema 5, restore the
   copy it made first (`xoot.db.pre-v6` for schema 6) over `xoot.db`, or a
   backup taken before the upgrade. A release that kept schema 5 needs no
   restore.
3. `git checkout v1.3.0`, then run `./install.sh` again and let it refresh
   the plugin, so the board hook matches the server.
4. Start the clients again and check `xoot-mcp --version` prints 1.3.0.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `error: UnsafePathError: refusing to open <path>: it grants group or other permissions (mode 0750)` (exit 3) | The data directory or database is readable by others (or is a symlink, or has another owner) | `chmod 700` the directory and `chmod 600` the database |
| `error: port 7373 is in use; pass --port to choose another` (exit 3) | Another dashboard or program holds the port | `xoot dashboard --port <N>` |
| `warning: could not open a browser; open the URL above` | Under WSL `--open` runs `wslview`, which is missing or failed | Install `wslu`, or open the printed URL |
| xoot tools missing in Claude Code with the plugin | `xoot-mcp` is not on the PATH Claude Code started with | Add `uv tool dir --bin` to PATH and restart Claude Code |
| No `xoot board:` line in a Claude Code conversation | The hook prints only inside a registered project, with the plugin installed and `xoot` on the PATH Claude Code starts with, and stays silent until a server has migrated the database to the current version; `XOOT_BOARD_HOOK=off` silences it | Start Claude Code in a project directory; check `command -v xoot`; restart Claude Code after an upgrade |
| Claude and the CLI show different projects | `XDG_DATA_HOME` reached one and not the other, so they use different files | Compare `projects_list` with `xoot project list` (both name the database); pass `--db` (see [Clients](docs/clients.md#environment)) |
| A client behaves like the old version after an upgrade | The running server still has the old code loaded | Restart Claude Code; fully quit and restart Desktop |
| xoot tools fail with an error mentioning an enum / stored data after an upgrade (`ValidationError: invalid arguments: * (enum)` from 0.4.0 and older; `StoredDataError: stored data could not be read: ...` or `database schema version N is newer than supported M` from 0.4.1) | A server started before the install still runs the old code and cannot read what the new version wrote | Stop the stale servers as in [Upgrade](#upgrade-uninstall-data-and-backups): quit Desktop completely, `pgrep -af xoot-mcp`, `pkill -f xoot-mcp`, then restart the clients |
| Desktop tool calls fail with `project not resolved; pass project=<alias or prefix>, one of: ...` | Desktop's working directory is no project's directory | Pass the project; `projects_list` shows the choices |
| `this database was created by xoot 0.2 or earlier; ...` | A 0.2 database | Move the file aside, then run `xoot init` again |
| A dragged node in the dashboard tree snaps back where it should move | The drop found no target in this browser | Run `localStorage.setItem('xoot:debug', 'drag')` in the browser console and drop again: each drop logs the node, pointer, viewport, candidates and decision to the console, and nothing leaves the page |

## Credits

The dashboard's tree is drawn with [React Flow](https://reactflow.dev)
(xyflow). These are the direct runtime dependencies, with the licenses
recorded in the installed package metadata and in `package-lock.json`:

| Python | License | JavaScript (dashboard) | License |
|---|---|---|---|
| anyio | MIT | @dagrejs/dagre | MIT |
| mcp | MIT | @tanstack/react-query (TanStack Query) | MIT |
| pydantic | MIT | @xyflow/react (React Flow) | MIT |
| starlette | BSD-3-Clause | react | MIT |
| uvicorn | BSD-3-Clause | react-dom | MIT |
| | | react-router-dom (React Router) | MIT |

Every package xoot ships or runs, transitive ones included, is listed with
its version, license, copyright line and full license text in
[THIRD_PARTY_NOTICES.md](src/xoot/THIRD_PARTY_NOTICES.md), which also ships
inside the installed package. It is generated from `uv.lock`,
`dashboard/package-lock.json` and the installed license files by
`scripts/gen_notices.py`.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
