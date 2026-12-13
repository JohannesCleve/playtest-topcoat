//! The boards of Plus Out that players leave notes on.

use sqlx::{FromRow, SqlitePool};

/// One board of the game.
#[derive(FromRow)]
pub struct Board {
    /// The board's number in the game.
    pub number: i64,
    /// The name of the game's tier that holds the board.
    pub tier: String,
}

/// Every board, in the game's order.
pub async fn all(db: &SqlitePool) -> sqlx::Result<Vec<Board>> {
    sqlx::query_as("SELECT number, tier FROM boards ORDER BY number")
        .fetch_all(db)
        .await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn lists_the_boards_in_order() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let boards = all(&db).await.unwrap();
        let numbers: Vec<i64> = boards.iter().map(|board| board.number).collect();
        assert_eq!(numbers, [1, 2, 3, 4, 5]);
    }
}
