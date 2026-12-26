-- 0006: lanes and time goals.
--
-- Runs inside the migrator's BEGIN IMMEDIATE transaction, so it must not
-- issue BEGIN/COMMIT itself.
--
-- A lane is a standing stream of work ("backend") with an ordered queue of
-- items the user gave it. What the lane works on now is never stored: it is
-- the first queue entry still open, worked out on every read, so it cannot
-- point at finished work. An item sits in one lane's queue at most.
--
-- A time goal is the date an item should be done by. first_due_on and moves
-- keep how far the plan slipped after it was first set.
--
-- Both are planning, not history: they write no event rows, and a project
-- delete removes them with everything else.

CREATE TABLE lane (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES project (id),
    -- Same shape as a board label: the lane's sessions seat under it.
    label TEXT NOT NULL CHECK (
        length(label) BETWEEN 2 AND 32
        AND label GLOB '[a-z]*'
        AND label NOT GLOB '*[^a-z0-9-]*'
    ),
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    repos TEXT NOT NULL CHECK (length(repos) <= 1000),
    note TEXT NOT NULL CHECK (length(note) <= 2000),
    created_at TEXT NOT NULL CHECK (
        created_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    updated_at TEXT NOT NULL CHECK (
        updated_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    UNIQUE (project_id, label),
    UNIQUE (project_id, id)
) STRICT;

CREATE TABLE lane_queue (
    project_id INTEGER NOT NULL REFERENCES project (id),
    lane_id INTEGER NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 1),
    item_id INTEGER NOT NULL,
    PRIMARY KEY (lane_id, position),
    UNIQUE (project_id, item_id),
    FOREIGN KEY (project_id, lane_id) REFERENCES lane (project_id, id),
    FOREIGN KEY (project_id, item_id) REFERENCES item (project_id, id)
) STRICT;

CREATE TABLE time_goal (
    item_id INTEGER NOT NULL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES project (id),
    start_on TEXT CHECK (
        start_on IS NULL
        OR start_on GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'
    ),
    due_on TEXT NOT NULL CHECK (
        due_on GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'
    ),
    first_due_on TEXT NOT NULL CHECK (
        first_due_on GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'
    ),
    moves INTEGER NOT NULL CHECK (moves >= 0),
    updated_at TEXT NOT NULL CHECK (
        updated_at GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-6][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    ),
    CHECK (start_on IS NULL OR start_on <= due_on),
    FOREIGN KEY (project_id, item_id) REFERENCES item (project_id, id)
) STRICT;

CREATE INDEX time_goal_due ON time_goal (project_id, due_on);
