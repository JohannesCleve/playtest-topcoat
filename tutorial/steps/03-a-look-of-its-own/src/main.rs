mod app;
mod components;
mod features;

#[tokio::main]
async fn main() {
    topcoat::start(app::router()).await.unwrap();
}
