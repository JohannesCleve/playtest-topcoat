-- The notes that players leave on the boards.
CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    board INTEGER NOT NULL REFERENCES boards (number),
    body TEXT NOT NULL
);
