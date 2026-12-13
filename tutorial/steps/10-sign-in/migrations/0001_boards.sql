-- The boards that players leave notes on, numbered as in the game.
CREATE TABLE boards (
    number INTEGER PRIMARY KEY,
    tier TEXT NOT NULL
);

-- The game's first five boards, all in its first tier.
INSERT INTO boards (number, tier)
VALUES (1, 'TIDE'), (2, 'TIDE'), (3, 'TIDE'), (4, 'TIDE'), (5, 'TIDE');
