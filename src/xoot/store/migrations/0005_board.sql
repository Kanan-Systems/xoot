-- 0005: the shared board.
--
-- Runs inside the migrator's BEGIN IMMEDIATE transaction, so it must not
-- issue BEGIN/COMMIT itself.
--
-- Conversations working on one project in parallel (a backend and a
-- frontend chat, say) coordinate here instead of through the user. A seat
-- is one conversation on one goal, named by a short label and found again
-- by its session (Claude Code's session id, or a token xoot hands out).
-- Messages go from seat to seat, or to every other seat; board_read records
-- who has read what, so a reader is only ever told about the unread.
--
-- The board is coordination, not history: it writes no event rows, and a
-- project delete removes it with everything else.

CREATE TABLE board_seat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES project (id),
    goal_item_id INTEGER NOT NULL,
    -- Same shape as a project alias: lowercase, starts with a letter.
    label TEXT NOT NULL CHECK (
        length(label) BETWEEN 2 AND 32
        AND label GLOB '[a-z]*'
        AND label NOT GLOB '*[^a-z0-9-]*'
    ),
    session TEXT NOT NULL CHECK (
        length(session) BETWEEN 8 AND 128
        AND session NOT GLOB '*[^A-Za-z0-9_-]*'
    ),
    client TEXT NOT NULL CHECK (client IN ('chat', 'code')),
    created_at TEXT NOT NULL CHECK (
        created_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    left_at TEXT CHECK (
        left_at IS NULL
        OR left_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id, goal_item_id) REFERENCES item (project_id, id)
) STRICT;

-- While seated, a label names one conversation and a session holds one seat.
CREATE UNIQUE INDEX board_seat_label ON board_seat (project_id, label)
WHERE left_at IS NULL;
CREATE UNIQUE INDEX board_seat_session ON board_seat (project_id, session)
WHERE left_at IS NULL;

-- How one goal bears on another, and why; what lets a conversation see
-- that the other's work touches its own.
CREATE TABLE goal_relation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES project (id),
    from_item_id INTEGER NOT NULL,
    to_item_id INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (
        kind IN ('depends_on', 'blocks', 'shares_contract', 'related')
    ),
    reason TEXT NOT NULL CHECK (length(reason) BETWEEN 1 AND 2000),
    seat_id INTEGER NOT NULL,
    created_at TEXT NOT NULL CHECK (
        created_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    CHECK (from_item_id <> to_item_id),
    UNIQUE (project_id, from_item_id, to_item_id, kind),
    FOREIGN KEY (project_id, from_item_id) REFERENCES item (project_id, id),
    FOREIGN KEY (project_id, to_item_id) REFERENCES item (project_id, id),
    FOREIGN KEY (project_id, seat_id) REFERENCES board_seat (project_id, id)
) STRICT;

CREATE TABLE board_message (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES project (id),
    from_seat_id INTEGER NOT NULL,
    -- NULL: every other seat of the project.
    to_seat_id INTEGER,
    reply_to_id INTEGER,
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
    body TEXT NOT NULL CHECK (length(body) <= 8192),
    created_at TEXT NOT NULL CHECK (
        created_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    CHECK (to_seat_id IS NULL OR to_seat_id <> from_seat_id),
    CHECK (reply_to_id IS NULL OR reply_to_id < id),
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id, from_seat_id) REFERENCES board_seat (project_id, id),
    FOREIGN KEY (project_id, to_seat_id) REFERENCES board_seat (project_id, id),
    FOREIGN KEY (project_id, reply_to_id) REFERENCES board_message (project_id, id)
) STRICT;

CREATE INDEX board_message_to ON board_message (project_id, to_seat_id);

CREATE TABLE board_read (
    project_id INTEGER NOT NULL REFERENCES project (id),
    message_id INTEGER NOT NULL,
    seat_id INTEGER NOT NULL,
    read_at TEXT NOT NULL CHECK (
        read_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    PRIMARY KEY (message_id, seat_id),
    FOREIGN KEY (project_id, message_id) REFERENCES board_message (project_id, id),
    FOREIGN KEY (project_id, seat_id) REFERENCES board_seat (project_id, id)
) STRICT;
