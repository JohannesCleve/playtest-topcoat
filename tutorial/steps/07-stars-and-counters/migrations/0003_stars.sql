-- How much a player enjoyed the board, from 1 to 5 stars. Notes from before
-- the stars have none.
ALTER TABLE notes ADD COLUMN stars INTEGER;
