-- 0004: project delete.
--
-- Runs inside the migrator's BEGIN IMMEDIATE transaction, so it must not
-- issue BEGIN/COMMIT itself.
--
-- The event log and item aliases stay undeletable, except while their
-- project has a row in project_purge. Only `xoot project delete` inserts
-- that row, and it removes it again before its transaction commits. The
-- row references the project, so it can never outlive the project it
-- names: a commit that left one behind would fail its foreign-key check.
-- The trigger messages keep their 0002 text.

CREATE TABLE project_purge (
    project_id INTEGER NOT NULL PRIMARY KEY REFERENCES project (id)
) STRICT;

DROP TRIGGER event_no_delete;

CREATE TRIGGER event_no_delete BEFORE DELETE ON event
WHEN NOT EXISTS (
    SELECT 1 FROM project_purge WHERE project_id = OLD.project_id
)
BEGIN
    SELECT RAISE(ABORT, 'event is append-only');
END;

DROP TRIGGER item_alias_no_delete;

CREATE TRIGGER item_alias_no_delete BEFORE DELETE ON item_alias
WHEN NOT EXISTS (
    SELECT 1 FROM project_purge WHERE project_id = OLD.project_id
)
BEGIN
    SELECT RAISE(ABORT, 'item aliases are permanent');
END;
