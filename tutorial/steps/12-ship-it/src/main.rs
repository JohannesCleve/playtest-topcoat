mod app;
mod components;
mod db;
mod features;

use std::io;

use sqlx::PgPool;

use crate::features::maker;

#[tokio::main]
async fn main() {
    let url = dotenvy::var("DATABASE_URL")
        .expect("DATABASE_URL is set neither in the environment nor in .env");
    let db = db::connect(&url).await.unwrap();
    if std::env::args().nth(1).as_deref() == Some("set-password") {
        ask_for_password(&db).await;
    } else {
        topcoat::start(app::router(db)).await.unwrap();
    }
}

/// Asks for the maker's new password in the terminal, and keeps it.
async fn ask_for_password(db: &PgPool) {
    println!("The maker's new password, from 12 to 72 bytes:");
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let password = line.trim_end_matches(['\r', '\n']);
    match maker::check(password) {
        Ok(()) => {
            maker::set_password(db, password).await.unwrap();
            println!("Saved. Sign in at /sign-in.");
        }
        Err(problem) => eprintln!("Not saved: {problem}."),
    }
}
