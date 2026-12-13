//! The game's maker: the password they sign in with, and their sessions.

use std::time::{SystemTime, UNIX_EPOCH};

use sqlx::SqlitePool;
use topcoat::session::{Session, TokenHash};

/// The shortest password the site takes, in bytes.
pub const MIN_LEN: usize = 12;

/// The longest password the site takes, in bytes. bcrypt reads no further.
pub const MAX_LEN: usize = 72;

/// Checks the length of a new password.
pub fn check(password: &str) -> Result<(), &'static str> {
    if password.len() < MIN_LEN {
        Err("a password needs at least 12 bytes")
    } else if password.len() > MAX_LEN {
        Err("bcrypt only reads the first 72 bytes of a password")
    } else {
        Ok(())
    }
}

/// Keeps a new password for the maker, as a bcrypt hash, in place of the old one.
pub async fn set_password(db: &SqlitePool, password: &str) -> sqlx::Result<()> {
    let hash = bcrypt::hash(password, bcrypt::DEFAULT_COST).expect("no randomness for the salt");
    sqlx::query(
        "INSERT INTO maker (id, password_hash) VALUES (1, ?) \
         ON CONFLICT (id) DO UPDATE SET password_hash = excluded.password_hash",
    )
    .bind(hash)
    .execute(db)
    .await?;
    Ok(())
}

/// Whether `password` is the maker's. Until a password is set, none is.
pub async fn is_password(db: &SqlitePool, password: &str) -> sqlx::Result<bool> {
    let hash: Option<String> = sqlx::query_scalar("SELECT password_hash FROM maker")
        .fetch_optional(db)
        .await?;
    Ok(hash.is_some_and(|hash| bcrypt::verify(password, &hash).unwrap_or(false)))
}

/// Keeps a session that the maker has just started.
pub async fn keep_session(db: &SqlitePool, session: &Session) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO sessions (token_hash, expires_at) VALUES (?, ?)")
        .bind(&session.token_hash[..])
        .bind(seconds(session.expires_at))
        .execute(db)
        .await?;
    Ok(())
}

/// Whether a session is one of the maker's, and hasn't ended yet.
pub async fn has_session(db: &SqlitePool, hash: &TokenHash) -> sqlx::Result<bool> {
    let found: Option<i64> =
        sqlx::query_scalar("SELECT 1 FROM sessions WHERE token_hash = ? AND expires_at > ?")
            .bind(&hash[..])
            .bind(seconds(SystemTime::now()))
            .fetch_optional(db)
            .await?;
    Ok(found.is_some())
}

/// Ends a session, so that its token signs nobody in any more.
pub async fn end_session(db: &SqlitePool, hash: &TokenHash) -> sqlx::Result<()> {
    sqlx::query("DELETE FROM sessions WHERE token_hash = ?")
        .bind(&hash[..])
        .execute(db)
        .await?;
    Ok(())
}

/// A time as whole seconds since 1970, the way the database keeps it.
fn seconds(time: SystemTime) -> i64 {
    let since = time.duration_since(UNIX_EPOCH).unwrap_or_default();
    since.as_secs().try_into().unwrap_or(i64::MAX)
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::*;

    #[test]
    fn checks_a_password() {
        assert!(check("too short").is_err());
        assert!(check("twelve bytes").is_ok());
        assert!(check(&"a".repeat(MAX_LEN)).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1)).is_err());
    }

    #[tokio::test]
    async fn knows_the_password() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert!(!is_password(&db, "board three rocks").await.unwrap());
        set_password(&db, "board three rocks").await.unwrap();
        assert!(is_password(&db, "board three rocks").await.unwrap());
        assert!(!is_password(&db, "board three rock").await.unwrap());
        set_password(&db, "a brand new password").await.unwrap();
        assert!(!is_password(&db, "board three rocks").await.unwrap());
    }

    #[tokio::test]
    async fn keeps_and_ends_sessions() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let hour = Duration::from_secs(60 * 60);
        let open = Session {
            token_hash: TokenHash::new([1; 32]),
            expires_at: SystemTime::now() + hour,
        };
        let ended = Session {
            token_hash: TokenHash::new([2; 32]),
            expires_at: SystemTime::now() - hour,
        };
        keep_session(&db, &open).await.unwrap();
        keep_session(&db, &ended).await.unwrap();
        assert!(has_session(&db, &open.token_hash).await.unwrap());
        assert!(!has_session(&db, &ended.token_hash).await.unwrap());
        assert!(!has_session(&db, &TokenHash::new([3; 32])).await.unwrap());
        end_session(&db, &open.token_hash).await.unwrap();
        assert!(!has_session(&db, &open.token_hash).await.unwrap());
    }
}
