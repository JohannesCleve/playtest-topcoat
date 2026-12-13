mod app;
mod components;
mod db;
mod features;

#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    topcoat::start(app::router(db)).await.unwrap();
}
