//! The notes that players leave on the boards.

use sqlx::{FromRow, SqlitePool};

/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;

/// The most stars a note can give its board.
pub const MAX_STARS: i64 = 5;

/// One note on a board.
#[derive(FromRow)]
pub struct Note {
    pub id: i64,
    pub body: String,
    pub stars: Option<i64>,
    pub me_too: i64,
}

/// Checks a note as a player sent it, and returns the text to keep.
pub fn check(body: &str, stars: i64) -> Result<&str, &'static str> {
    let body = body.trim();
    if body.is_empty() {
        return Err("a note needs some text");
    }
    if body.len() > MAX_LEN {
        return Err("a note can be 500 bytes long at most");
    }
    if !(1..=MAX_STARS).contains(&stars) {
        return Err("a note needs from 1 to 5 stars");
    }
    Ok(body)
}

/// The notes on a board, the newest first.
pub async fn on_board(db: &SqlitePool, board: i64) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY id DESC")
        .bind(board)
        .fetch_all(db)
        .await
}

/// Keeps a note on a board, with its stars.
pub async fn add(db: &SqlitePool, board: i64, body: &str, stars: i64) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body, stars) VALUES (?, ?, ?)")
        .bind(board)
        .bind(body)
        .bind(stars)
        .execute(db)
        .await?;
    Ok(())
}

/// Counts one more player who agrees with a note, and returns how many agree
/// now, or nothing if there's no such note.
pub async fn agree(db: &SqlitePool, id: i64) -> sqlx::Result<Option<i64>> {
    sqlx::query_scalar("UPDATE notes SET me_too = me_too + 1 WHERE id = ? RETURNING me_too")
        .bind(id)
        .fetch_optional(db)
        .await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checks_a_note() {
        assert_eq!(check("  Too hard!  ", 2), Ok("Too hard!"));
        assert!(check("   ", 2).is_err());
        assert!(check(&"a".repeat(MAX_LEN), 2).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1), 2).is_err());
        assert!(check("Fun", 1).is_ok());
        assert!(check("Fun", MAX_STARS).is_ok());
        assert!(check("Fun", 0).is_err());
        assert!(check("Fun", MAX_STARS + 1).is_err());
    }

    #[tokio::test]
    async fn lists_a_boards_notes_newest_first() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "First", 4).await.unwrap();
        add(&db, 1, "Elsewhere", 2).await.unwrap();
        add(&db, 3, "Second", 5).await.unwrap();
        let notes = on_board(&db, 3).await.unwrap();
        let bodies: Vec<&str> = notes.iter().map(|note| note.body.as_str()).collect();
        assert_eq!(bodies, ["Second", "First"]);
        assert_eq!(notes[0].stars, Some(5));
    }

    #[tokio::test]
    async fn keeps_notes_on_real_boards_only() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert!(add(&db, 9, "Lost", 3).await.is_err());
    }

    #[tokio::test]
    async fn counts_who_agrees() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        let id = on_board(&db, 3).await.unwrap()[0].id;
        assert_eq!(agree(&db, id).await.unwrap(), Some(1));
        assert_eq!(agree(&db, id).await.unwrap(), Some(2));
        assert_eq!(on_board(&db, 3).await.unwrap()[0].me_too, 2);
        assert_eq!(agree(&db, id + 1).await.unwrap(), None);
    }
}
