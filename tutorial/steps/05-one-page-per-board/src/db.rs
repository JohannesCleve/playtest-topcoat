//! The site's database.

use sqlx::SqlitePool;
use topcoat::context::{Cx, context};

/// Opens the database at `url`, and brings its tables up to date.
pub async fn connect(url: &str) -> sqlx::Result<SqlitePool> {
    let db = SqlitePool::connect(url).await?;
    sqlx::migrate!().run(&db).await?;
    Ok(db)
}

/// The database, which the router shares with every request.
pub fn db(cx: &Cx) -> &SqlitePool {
    context(cx)
}
