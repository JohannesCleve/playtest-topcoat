-- The game's maker's password, as a bcrypt hash. The site has one maker, so
-- the table holds one row at most.
CREATE TABLE maker (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);

-- The maker's sessions: the hash of each session's token, and when the
-- session ends, in seconds since 1970.
CREATE TABLE sessions (
    token_hash BLOB PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
