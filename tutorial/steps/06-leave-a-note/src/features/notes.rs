//! The notes that players leave on the boards.

use sqlx::{FromRow, SqlitePool};

/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;

/// One note on a board.
#[derive(FromRow)]
pub struct Note {
    pub body: String,
}

/// Checks a note as a player sent it, and returns the text to keep.
pub fn check(body: &str) -> Result<&str, &'static str> {
    let body = body.trim();
    if body.is_empty() {
        return Err("a note needs some text");
    }
    if body.len() > MAX_LEN {
        return Err("a note can be 500 bytes long at most");
    }
    Ok(body)
}

/// The notes on a board, the newest first.
pub async fn on_board(db: &SqlitePool, board: i64) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT body FROM notes WHERE board = ? ORDER BY id DESC")
        .bind(board)
        .fetch_all(db)
        .await
}

/// Keeps a note on a board.
pub async fn add(db: &SqlitePool, board: i64, body: &str) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body) VALUES (?, ?)")
        .bind(board)
        .bind(body)
        .execute(db)
        .await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checks_a_note() {
        assert_eq!(check("  Too hard!  "), Ok("Too hard!"));
        assert!(check("   ").is_err());
        assert!(check(&"a".repeat(MAX_LEN)).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1)).is_err());
    }

    #[tokio::test]
    async fn lists_a_boards_notes_newest_first() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "First").await.unwrap();
        add(&db, 1, "Elsewhere").await.unwrap();
        add(&db, 3, "Second").await.unwrap();
        let notes = on_board(&db, 3).await.unwrap();
        let bodies: Vec<&str> = notes.iter().map(|note| note.body.as_str()).collect();
        assert_eq!(bodies, ["Second", "First"]);
    }

    #[tokio::test]
    async fn keeps_notes_on_real_boards_only() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert!(add(&db, 9, "Lost").await.is_err());
    }
}
