//! The site's database.

use sqlx::PgPool;
use topcoat::context::{Cx, context};

/// Opens the database at `url`, and brings its tables up to date.
pub async fn connect(url: &str) -> sqlx::Result<PgPool> {
    let db = PgPool::connect(url).await?;
    sqlx::migrate!().run(&db).await?;
    Ok(db)
}

/// The database, which the router shares with every request.
pub fn db(cx: &Cx) -> &PgPool {
    context(cx)
}
