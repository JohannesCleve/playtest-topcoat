"""Replays tutorial chapter 4 from the end of chapter 3, in the chapter's order.

The work folder starts as a copy of steps/03-a-look-of-its-own. Every snippet
the chapter shows is applied here as an edit, every command the chapter runs is
run here, and its output is saved to OUT/NN-name.txt, with the work folder's
path written as /path/to/playtest. After each stage the formatters check the
files, because every snippet the chapter shows must be formatted as the tools
would.

Cargo works offline, with sqlx and SQLite from Cargo's cache. The CLI is
installed into OUT/cli from the build that replay_01.py keeps in
target/tutorial-replay/cli, and the site's build is kept in
target/tutorial-replay/site, as in chapter 1. The dev server takes port 3000,
so nothing else may use that port while the replay runs. `sqlite3`, which
macOS ships, lists the database's tables.

With --write-step, the reader's finished project is copied to
steps/04-a-database, without its database file. Without it, the reader's files
must equal that folder's.

Usage: python3 -I replay_04.py REPO OUT [--write-step]
"""
import atexit
import os
import pathlib
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
WRITE_STEP = "--write-step" in sys.argv
WORK = OUT / "playtest"
START = REPO / "tutorial/steps/03-a-look-of-its-own"
STEP = REPO / "tutorial/steps/04-a-database"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
BOARDS, FEATURES_FILE = WORK / "src/app/boards.rs", WORK / "src/features.rs"
FEATURE_FILE, MIGRATION_FILE = WORK / "src/features/boards.rs", WORK / "migrations/0001_boards.sql"
ENV = dict(os.environ, CARGO_NET_OFFLINE="true", PATH=f"{OUT / 'cli/bin'}:{os.environ['PATH']}")
ENV.pop("PORT", None)
READY = "ready on http://127.0.0.1:3000"
FAILED = "waiting for changes"
UP_TO_DATE = "no changes; application up to date"
runs = 0


def clean(text):
    """The text without colours, spinners and carriage returns."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\x00", "")
    lines = [line.split("\r")[-1] for line in text.split("\n")]
    return "\n".join(line.rstrip() for line in lines)


def save(name, text):
    global runs
    runs += 1
    text = clean(text).replace(str(WORK), "/path/to/playtest").replace(str(OUT), "/path/to")
    (OUT / f"{runs:02d}-{name}.txt").write_text(text)
    return text


def edit(path, anchor, new, before=False):
    text = path.read_text()
    assert text.count(anchor) == 1, f"anchor not unique in {path.name}: {anchor!r}"
    path.write_text(text.replace(anchor, new + anchor if before else anchor + new))


def replace(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, f"not unique in {path.name}: {old!r}"
    path.write_text(text.replace(old, new))


def run(name, *command, cwd=WORK, env=ENV):
    start = time.monotonic()
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, env=env)
    save(name, done.stdout + done.stderr + f"\n[replay: exit {done.returncode}, {time.monotonic() - start:.1f} s]\n")
    return done.returncode


def passes(name, *command):
    """Runs a command that the chapter says ends well, without a warning."""
    assert run(name, *command) == 0, f"{name} failed"
    assert "warning" not in (OUT / f"{runs:02d}-{name}.txt").read_text(), f"{name} warned"


def formatted(stage):
    """Checks that the files are as cargo fmt and topcoat fmt would leave them."""
    for command in (["cargo", "fmt", "--check"], ["topcoat", "fmt", "--check"]):
        done = subprocess.run(command, cwd=WORK, capture_output=True, text=True, env=ENV)
        assert done.returncode == 0, f"{' '.join(command)} after {stage}:\n{done.stdout}{done.stderr}"


def snapshot(stage, *names):
    """Keeps files as they are now, for the chapter to show a part of them."""
    for name in names:
        (OUT / "snapshots" / stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(WORK / name, OUT / "snapshots" / stage / name)


def fetch(path):
    """The status and the text of a page. A font file comes back as text too, mangled."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:3000{path}", timeout=5) as response:
            return response.status, response.read().decode(errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace")


def head(path):
    """The tags in a page's <head>, one to a line, as the chapter shows them."""
    html = fetch(path)[1]
    inside = html[html.index("<head>") + len("<head>"):html.index("</head>")]
    return "\n".join(re.findall(r"<[^/][^>]*>(?:[^<]*</[a-z]+>)?", inside)) + "\n"


def free(port):
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


class Dev:
    """`topcoat dev`, running in the background, with its output in a file."""

    def __init__(self, port=3000):
        assert free(port), f"port {port} is taken, so the dev server would pick another"
        self.log = OUT / f"dev-{port}.log"
        self.seen = 0
        self.started = time.monotonic()
        self.process = subprocess.Popen(["topcoat", "dev"], cwd=WORK, env=ENV, stdout=self.log.open("w"),
                                        stderr=subprocess.STDOUT, start_new_session=True)
        atexit.register(self.stop)  # so a failed replay leaves port 3000 free

    def until(self, name, text, seconds=900):
        """Waits until the dev server prints `text`, then saves what it printed since the last save."""
        end = time.monotonic() + seconds
        while text not in clean(self.log.read_text())[self.seen:]:
            assert self.process.poll() is None, f"the dev server stopped, see {self.log}"
            assert time.monotonic() < end, f"no {text!r} from the dev server, see {self.log}"
            time.sleep(0.2)
        time.sleep(1)  # let it finish the line and anything that follows at once
        output = clean(self.log.read_text())
        took = time.monotonic() - self.started
        saved = save(name, output[self.seen:] + f"\n[replay: {took:.1f} s since the dev server started]\n")
        self.seen = len(output)
        return saved

    def stop(self):
        if self.process.poll() is not None:
            return
        os.killpg(self.process.pid, signal.SIGINT)
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()


def shoot(name, path, wait, height):
    """Takes a picture of a page, and saves the page's title and text."""
    command = ["node", SHOT, f"http://127.0.0.1:3000{path}", OUT / f"{name}.png", "--height", str(height),
               "--wait", wait]
    done = subprocess.run(command, capture_output=True, text=True, env=ENV, timeout=120)
    assert done.returncode == 0, done.stderr
    save(name, done.stdout)
    return done.stdout




def cargo_test(name):
    """Runs the tests, and returns what they printed and whether they passed."""
    code = run(name, "cargo", "test")
    return code, (OUT / f"{runs:02d}-{name}.txt").read_text()


# Add sqlx.
SQLX = ('sqlx = { version = "0.9.1", default-features = false, features = ["macros", "migrate", "runtime-tokio",'
        ' "sqlite"] }\n')

# A table for the boards.
MIGRATION = """-- The boards that players leave notes on, numbered as in the game.
CREATE TABLE boards (
    number INTEGER PRIMARY KEY,
    tier TEXT NOT NULL
);

-- The game's first five boards, all in its first tier.
INSERT INTO boards (number, tier)
VALUES (1, 'TIDE'), (2, 'TIDE'), (3, 'TIDE'), (4, 'TIDE'), (5, 'TIDE');
"""
IGNORE = "/playtest.db*\n"

# Open the database.
DB = """//! The site's database.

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
"""
MAIN_OLD = """mod app;
mod components;
mod features;

#[tokio::main]
async fn main() {
    topcoat::start(app::router()).await.unwrap();
}
"""
MAIN_NEW = """mod app;
mod components;
mod db;
mod features;

#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    topcoat::start(app::router(db)).await.unwrap();
}
"""
USE_TOPCOAT = "use topcoat::{\n"
USE_SQLX = "use sqlx::SqlitePool;\n"
ROUTER_OLD = """/// Builds the application's router.
pub fn router() -> Router {
"""
ROUTER_NEW = """/// Builds the application's router, which shares the database with every request.
pub fn router(db: SqlitePool) -> Router {
"""
MODULE_ROUTER = "    module_router!()\n"
WITH_DB = "        .with(db)\n"
ROUTER = """/// Builds the application's router, which shares the database with every request.
pub fn router(db: SqlitePool) -> Router {
    // The pages and layouts of this module and its submodules, with paths derived
    // from the module tree.
    module_router!()
        .with(db)
        .font(FREDOKA)
        .assets(AssetBundle::load().unwrap())
        .build()
}
"""

# Read the boards.
FEATURE = """//! The boards of Plus Out that players leave notes on.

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
"""
FEATURES_MOD = "\npub mod boards;\n"
PAGE = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

use crate::{
    components::card::{card, card_description, card_header, card_title},
    db::db,
    features::boards,
};

#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let boards = boards::all(db(cx)).await?;
    Ok(view! {
        <h1>"Boards"</h1>
        <ul class="grid gap-4 sm:grid-cols-3">
            for board in &boards {
                <li>
                    card(
                        card_header(
                            card_title(
                                "Board "
                                (board.number)
                            )
                            card_description((&board.tier))
                        )
                    )
                </li>
            }
        </ul>
    })
}
"""
QUERY = '"SELECT number, tier FROM boards ORDER BY number"'
NOT_FOUND_DOC_OLD = """/// The page for an address the site doesn't have. Any other error goes on to
/// the router.
"""
NOT_FOUND_DOC = """/// The page for an address the site doesn't have. Any other error is printed
/// in the terminal, then goes on to the router.
"""
PASS_ON_OLD = """    if error.downcast_ref::<NotFoundError>().is_none() {
        return Err(error);
"""
PASS_ON = """    if error.downcast_ref::<NotFoundError>().is_none() {
        eprintln!("  {} failed: {error}", request::uri(cx));
        return Err(error);
"""
ROUTER_USE_OLD = "        not_found, page,\n"
ROUTER_USE = "        not_found, page, request,\n"
PAGE_NOT_FOUND = """/// The page for an address the site doesn't have. Any other error is printed
/// in the terminal, then goes on to the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<NotFoundError>().is_none() {
        eprintln!("  {} failed: {error}", request::uri(cx));
        return Err(error);
    }
"""
QUERY_TYPO = '"SELECT number, teir FROM boards ORDER BY number"'

# Test it.
TESTS = """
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
"""
ORDER = "ORDER BY number\""
ORDER_BACKWARDS = "ORDER BY number DESC\""

# Make it yours.
COUNT = """
/// How many boards there are.
pub async fn count(db: &SqlitePool) -> sqlx::Result<i64> {
    sqlx::query_scalar("SELECT COUNT(*) FROM boards")
        .fetch_one(db)
        .await
}
"""
ALL_END = """        .fetch_all(db)
        .await
}
"""
COUNT_TEST = """
    #[tokio::test]
    async fn counts_the_boards() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert_eq!(count(&db).await.unwrap(), 5);
    }
"""
TEST_END = """        assert_eq!(numbers, [1, 2, 3, 4, 5]);
    }
"""
COUNT_PAGE_OLD = """    let boards = boards::all(db(cx)).await?;
    Ok(view! {
        <h1>"Boards"</h1>
"""
COUNT_PAGE = """    let boards = boards::all(db(cx)).await?;
    let count = boards::count(db(cx)).await?;
    Ok(view! {
        <h1>"Boards"</h1>
        <p class="text-muted-foreground">
            (count)
            " boards to play"
        </p>
"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 3 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits.
# The copy gets new timestamps. The build folder is shared with earlier runs
# from other folders, and with the old timestamps Cargo would keep a binary
# that looks for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 3")
dev = Dev()
dev.until("dev-start", READY)

# Add sqlx.
edit(CARGO, "[dependencies]\n", SQLX)
assert "build failed" not in dev.until("dev-sqlx", READY)

# A table for the boards, then the code that opens it. The migration comes
# first, because migrate!() reads the folder when db.rs compiles.
(WORK / "migrations").mkdir()
MIGRATION_FILE.write_text(MIGRATION)
(WORK / "src/db.rs").write_text(DB)
replace(APP, ROUTER_OLD, ROUTER_NEW)
edit(APP, MODULE_ROUTER, WITH_DB)
edit(APP, USE_TOPCOAT, USE_SQLX, before=True)
replace(MAIN, MAIN_OLD, MAIN_NEW)
formatted("the database")
assert ROUTER in APP.read_text()
assert "build failed" not in dev.until("dev-database", READY)
dev.until("dev-database-file", UP_TO_DATE, seconds=60)
assert (WORK / "playtest.db").exists(), "the chapter says the site makes playtest.db"
tables = subprocess.run(["sqlite3", WORK / "playtest.db", ".tables"], capture_output=True, text=True)
save("tables", tables.stdout)
assert "boards" in tables.stdout and "_sqlx_migrations" in tables.stdout

# Keep the database out of Git, and out of the dev server's sight. The dev
# server reads .gitignore when it starts, so it starts again.
edit(WORK / ".gitignore", "/target\n", IGNORE)
dev.stop()
dev = Dev()
dev.until("dev-restart", READY)

# Read the boards.
(WORK / "src/features").mkdir()
FEATURE_FILE.write_text(FEATURE)
FEATURES_FILE.write_text(FEATURES_FILE.read_text() + FEATURES_MOD)
BOARDS.write_text(PAGE)
formatted("the boards page")
assert "build failed" not in dev.until("dev-boards", READY)
html = fetch("/boards")[1]
assert html.count(">TIDE</p>") == 5, "the chapter says each card shows its tier"
shoot("04-boards", "/boards", "TIDE", 420)

# Break it on purpose: a column the table doesn't have.
replace(FEATURE_FILE, QUERY, QUERY_TYPO)
dev.until("dev-typo", READY)
status, html = fetch("/boards")
save("typo-page", f"status {status}\n{html}")
assert status == 500
time.sleep(1)
log = clean(dev.log.read_text())
assert "teir" not in log[dev.seen:], "the chapter says the terminal shows nothing"

# Print the error in the terminal, and load the page again.
replace(APP, NOT_FOUND_DOC_OLD, NOT_FOUND_DOC)
replace(APP, PASS_ON_OLD, PASS_ON)
replace(APP, ROUTER_USE_OLD, ROUTER_USE)
formatted("printing the error")
assert PAGE_NOT_FOUND in APP.read_text()
dev.until("dev-print", READY)
assert fetch("/boards")[0] == 500
dev.until("dev-typo-log", "no such column")
replace(FEATURE_FILE, QUERY_TYPO, QUERY)
dev.until("dev-typo-back", READY)
assert fetch("/boards")[0] == 200

# Test it, then break the test on purpose.
# Each test runs after the dev server's build, as the reader's would, so that
# the two don't wait on each other.
FEATURE_FILE.write_text(FEATURE_FILE.read_text() + TESTS)
formatted("the test")
dev.until("dev-test", READY)
code, text = cargo_test("test")
assert code == 0 and "test features::boards::tests::lists_the_boards_in_order ... ok" in text
replace(FEATURE_FILE, ORDER, ORDER_BACKWARDS)
dev.until("dev-backwards", READY)
code, text = cargo_test("test-backwards")
assert code != 0 and "left: [5, 4, 3, 2, 1]" in text
replace(FEATURE_FILE, ORDER_BACKWARDS, ORDER)
dev.until("dev-forwards", READY)
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 1 passed" in text
status = subprocess.run(["git", "status", "--short", "--untracked-files=all"], cwd=WORK, capture_output=True,
                        text=True)
save("git-status", status.stdout)
assert "playtest.db" not in status.stdout, "the chapter says Git leaves the database out"

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "src/main.rs", "src/app.rs",
             "src/app/boards.rs", "src/app/about.rs", "src/components.rs", "src/components/button.rs",
             "src/components/card.rs", "src/db.rs", "src/features.rs", "src/features/boards.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the files back.
kept = {path: path.read_text() for path in (FEATURE_FILE, BOARDS)}
edit(FEATURE_FILE, ALL_END, COUNT)
edit(FEATURE_FILE, TEST_END, COUNT_TEST)
replace(BOARDS, COUNT_PAGE_OLD, COUNT_PAGE)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
code, text = cargo_test("challenge-test")
assert code == 0 and "test result: ok. 2 passed" in text
dev = Dev()
dev.until("challenge-dev", READY)
assert "5 boards to play" in fetch("/boards")[1]
shoot("x-challenge-count", "/boards", "boards to play", 460)
dev.stop()
for path, text in kept.items():
    path.write_text(text)
