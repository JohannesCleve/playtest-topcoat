-- How many players agree with a note. Every note starts with none.
ALTER TABLE notes ADD COLUMN me_too BIGINT NOT NULL DEFAULT 0;
