-- The notes that players leave on the boards. The database numbers them.
CREATE TABLE notes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    board BIGINT NOT NULL REFERENCES boards (number),
    body TEXT NOT NULL
);
