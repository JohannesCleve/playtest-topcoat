//! The notes that players leave on the boards.

use std::str::FromStr;

use sqlx::{AssertSqlSafe, FromRow, SqlitePool};

/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;

/// The most stars a note can give its board.
pub const MAX_STARS: i64 = 5;

/// The orders a board's notes can be listed in.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Order {
    /// The newest note first.
    Newest,
    /// The note that the most players agree with first.
    MostAgreed,
    /// The note with the fewest stars first, and the notes without stars last.
    FewestStars,
}

impl Order {
    /// The SQL that sorts the notes in this order.
    fn sql(self) -> &'static str {
        match self {
            Order::Newest => "id DESC",
            Order::MostAgreed => "me_too DESC, id DESC",
            Order::FewestStars => "stars IS NULL, stars, id DESC",
        }
    }
}

/// Reads an order from the name the page sends for it.
impl FromStr for Order {
    type Err = &'static str;

    fn from_str(name: &str) -> Result<Order, &'static str> {
        match name {
            "newest" => Ok(Order::Newest),
            "agreed" => Ok(Order::MostAgreed),
            "fewest" => Ok(Order::FewestStars),
            _ => Err("there's no such order"),
        }
    }
}

/// One note on a board.
#[derive(FromRow)]
pub struct Note {
    pub id: i64,
    pub board: i64,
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

/// The notes on a board that have `word` in them, in the given order. An empty
/// word finds every note.
pub async fn on_board(
    db: &SqlitePool,
    board: i64,
    order: Order,
    word: &str,
) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, board, body, stars, me_too FROM notes \
         WHERE board = ? AND lower(body) LIKE lower(?) ESCAPE '\\' \
         ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .bind(pattern(word))
        .fetch_all(db)
        .await
}

/// Every note on every board, the newest first.
pub async fn newest(db: &SqlitePool) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT id, board, body, stars, me_too FROM notes ORDER BY id DESC")
        .fetch_all(db)
        .await
}

/// The LIKE pattern that finds `word` anywhere in a note. A backslash before
/// `%` and `_` makes them stand for themselves, not for any text.
fn pattern(word: &str) -> String {
    let word = word
        .replace('\\', "\\\\")
        .replace('%', "\\%")
        .replace('_', "\\_");
    format!("%{word}%")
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
        let notes = on_board(&db, 3, Order::Newest, "").await.unwrap();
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
        let id = on_board(&db, 3, Order::Newest, "").await.unwrap()[0].id;
        assert_eq!(agree(&db, id).await.unwrap(), Some(1));
        assert_eq!(agree(&db, id).await.unwrap(), Some(2));
        let notes = on_board(&db, 3, Order::Newest, "").await.unwrap();
        assert_eq!(notes[0].me_too, 2);
        assert_eq!(agree(&db, id + 1).await.unwrap(), None);
    }

    #[tokio::test]
    async fn sorts_and_finds_notes() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        add(&db, 3, "Fun", 5).await.unwrap();
        add(&db, 3, "Hard, but 100% fair", 4).await.unwrap();
        let oldest = on_board(&db, 3, Order::Newest, "").await.unwrap()[2].id;
        agree(&db, oldest).await.unwrap();
        let newest = ["Hard, but 100% fair", "Fun", "Too hard"];
        assert_eq!(bodies(&db, Order::Newest, "").await, newest);
        let agreed = ["Too hard", "Hard, but 100% fair", "Fun"];
        assert_eq!(bodies(&db, Order::MostAgreed, "").await, agreed);
        let fewest = ["Too hard", "Hard, but 100% fair", "Fun"];
        assert_eq!(bodies(&db, Order::FewestStars, "").await, fewest);
        let hard = ["Hard, but 100% fair", "Too hard"];
        assert_eq!(bodies(&db, Order::Newest, "HARD").await, hard);
        let percent = ["Hard, but 100% fair"];
        assert_eq!(bodies(&db, Order::Newest, "%").await, percent);
        assert!(bodies(&db, Order::Newest, "_").await.is_empty());
    }

    /// The bodies of the notes that `on_board` finds on board 3.
    async fn bodies(db: &SqlitePool, order: Order, word: &str) -> Vec<String> {
        let notes = on_board(db, 3, order, word).await.unwrap();
        notes.into_iter().map(|note| note.body).collect()
    }

    #[test]
    fn reads_an_order_by_its_name() {
        assert_eq!("agreed".parse(), Ok(Order::MostAgreed));
        assert!("id; DROP TABLE notes".parse::<Order>().is_err());
    }
}
