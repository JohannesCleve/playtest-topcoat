-- What the game's maker decided about each note. Every note starts open, and
-- the database refuses any status but these four.
ALTER TABLE notes ADD COLUMN status TEXT NOT NULL DEFAULT 'open'
    CHECK (status IN ('open', 'planned', 'fixed', 'wont_fix'));
