"""Replays tutorial chapter 6 from the end of chapter 5, in the chapter's order.

The work folder starts as a copy of steps/05-one-page-per-board. Every snippet
the chapter shows is applied here as an edit, every command the chapter runs
is run here, and its output is saved to OUT/NN-name.txt, with the work
folder's path written as /path/to/playtest. After each stage the formatters
check the files, because every snippet the chapter shows must be formatted as
the tools would.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs. curl sends the
note form, as a browser would.

With --write-step, the reader's finished project is copied to
steps/06-leave-a-note, without its database file. Without it, the reader's
files must equal that folder's.

Usage: python3 -I replay_06.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/05-one-page-per-board"
STEP = REPO / "tutorial/steps/06-leave-a-note"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
BOARDS, FEATURES_FILE = WORK / "src/app/boards.rs", WORK / "src/features.rs"
NOTES_FILE, BOARD_FILE = WORK / "src/features/notes.rs", WORK / "src/app/boards/number.rs"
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


def post(name, path, body):
    """Sends the note form as a browser would, and saves the status and where it leads."""
    return run(name, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{redirect_url}\n",
               "--data-urlencode", f"body={body}", f"http://127.0.0.1:3000{path}")


def saved(name):
    return (OUT / f"{runs:02d}-{name}.txt").read_text()


# A table for the notes.
MIGRATION = """-- The notes that players leave on the boards.
CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    board INTEGER NOT NULL REFERENCES boards (number),
    body TEXT NOT NULL
);
"""

# Keep and read notes.
NOTES = """//! The notes that players leave on the boards.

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
"""
NOTES_TESTS = """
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
"""
FEATURES_MOD_OLD = "pub mod boards;\n"
FEATURES_MOD = "pub mod notes;\n"
SERDE = 'serde = { version = "1.0.230", features = ["derive"] }\n'

# The board's page, with its notes and the form.
BOARD_PAGE = """//! The page of one board, such as /boards/3 for board 3.

use serde::Deserialize;
use topcoat::{
    Result,
    context::{Cx, memoize},
    metadata::Metadata,
    router::{
        content::Form,
        error::{RouterErrorExt, SeeOther, bad_request, see_other},
        href, module_param, page, route,
    },
    view::{View, attributes, component, element_id, view},
};

use crate::{
    components::{
        button::button,
        card::{card, card_content},
        label::label,
        textarea::textarea,
    },
    db::db,
    features::{
        boards::{self, Board},
        notes,
    },
};

module_param!(pub number: i64 else not_found);

/// The board in the page's address, read once per request.
#[memoize(as_ref)]
async fn board(cx: &Cx) -> Result<Board> {
    Ok(boards::find(db(cx), *number(cx)?)
        .await?
        .ok_or_not_found()?)
}

/// The page's title, with the board's number in it. Without a board, the
/// layout's title stays, and the page itself reports the error.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let Ok(board) = board(cx).await else {
        return Ok(Metadata::new());
    };
    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
}

#[page(with(Metadata::from_fn(metadata)))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let board = board(cx).await?;
    let notes = notes::on_board(db(cx), board.number).await?;
    Ok(view! {
        <h1>
            "Board "
            (board.number)
        </h1>
        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
        note_form(number: board.number)
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                for note in &notes {
                    <li>card(card_content((&note.body)))</li>
                }
            </ul>
        }
    })
}

/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                }
            )
            button(attrs: attributes! { type="submit" }, "Leave the note")
        </form>
    })
}

/// The fields of the note form.
#[derive(Deserialize)]
struct NewNote {
    body: String,
}

/// Keeps a note on this page's board, then sends the browser back to the page.
#[route(POST)]
async fn add(cx: &Cx, Form(note): Form<NewNote>) -> Result<SeeOther> {
    let board = board(cx).await?;
    let body = notes::check(&note.body).map_err(bad_request)?;
    notes::add(db(cx), board.number, body).await?;
    // Back to the board, so that reloading the page doesn't send the note again.
    Ok(see_other(href!(page, number: board.number).resolve(cx)))
}
"""
FIRST_NOTES = [
    "Took me four tries, but the last tap felt great.",
    "I was stuck here for ages. Is there a hint for this one?",
    "The board flashing when it clears is my favourite part.",
]

# Make it yours.
COUNT_LINE_OLD = """        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
"""
COUNT_LINE = """        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
            ", notes: "
            (notes.len())
        </p>
"""
COUNT_QUERY = """
/// How many notes a board has.
pub async fn count(db: &SqlitePool, board: i64) -> sqlx::Result<i64> {
    sqlx::query_scalar("SELECT COUNT(*) FROM notes WHERE board = ?")
        .bind(board)
        .fetch_one(db)
        .await
}
"""
ADD_END = """    Ok(())
}
"""
CARD_COUNT_OLD = """                            card_description((&board.tier))
"""
CARD_COUNT = """                            card_description((&board.tier))
                            note_count(number: board.number)
"""
NOTE_COUNT = """
/// How many notes a board has, under its card's title.
#[component]
async fn note_count(cx: &Cx, number: i64) -> Result<impl View> {
    let count = notes::count(db(cx), number).await?;
    Ok(view! {
        card_description(
            "Notes: "
            (count)
        )
    })
}
"""
BOARDS_FEATURES_OLD = "    features::boards,\n"
BOARDS_FEATURES = "    features::{boards, notes},\n"
BOARDS_VIEW_OLD = "    view::{View, view},\n"
BOARDS_VIEW = "    view::{View, component, view},\n"

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 5 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits. The copy gets new
# timestamps: the build folder is shared with earlier runs from other
# folders, and with the old timestamps Cargo would keep a binary that looks
# for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 5")
dev = Dev()
dev.until("dev-start", READY)

# A table for the notes: the dev server builds and the site runs the new
# migration when it starts.
(WORK / "migrations/0002_notes.sql").write_text(MIGRATION)
dev.until("dev-migration", READY)
tables = subprocess.run(["sqlite3", WORK / "playtest.db", ".tables"], capture_output=True, text=True)
save("tables", tables.stdout)
assert "notes" in tables.stdout

# Keep and read notes, with their tests.
NOTES_FILE.write_text(NOTES + NOTES_TESTS)
edit(FEATURES_FILE, FEATURES_MOD_OLD, FEATURES_MOD)
formatted("the notes")
dev.until("dev-notes", READY)
code, text = cargo_test("test-notes")
assert code == 0 and "test result: ok. 5 passed" in text

# Topcoat UI's label and textarea, then the page with its form and route.
assert run("ui-add", "topcoat", "ui", "add", "label", "textarea") == 0
assert (WORK / "src/components.rs").read_text() == "pub mod button;\npub mod card;\npub mod label;\npub mod textarea;\n"
edit(CARGO, "[dependencies]\n", SERDE)
BOARD_FILE.write_text(BOARD_PAGE)
formatted("the form")
assert "build failed" not in dev.until("dev-form", READY)
html = fetch("/boards/3")[1]
assert "No notes yet." in html and 'action="/boards/3"' in html and 'name="body"' in html
for note in FIRST_NOTES:
    post("post", "/boards/3", note)
    assert saved("post").startswith("303 http://127.0.0.1:3000/boards/3\n")
html = fetch("/boards/3")[1]
assert html.index(FIRST_NOTES[2]) < html.index(FIRST_NOTES[1]) < html.index(FIRST_NOTES[0])
shoot("06-board", "/boards/3", FIRST_NOTES[0], 640)

# The server checks what the browser didn't: an empty note, and a long one.
run("curl-empty", "curl", "-s", "-w", "\n%{http_code}\n", "--data-urlencode", "body=   ",
    "http://127.0.0.1:3000/boards/3")
assert saved("curl-empty").startswith("bad request: a note needs some text\n400")
run("curl-long", "curl", "-s", "-w", "\n%{http_code}\n", "--data-urlencode", "body=" + "a" * 501,
    "http://127.0.0.1:3000/boards/3")
assert "400" in saved("curl-long")
run("curl-board-9", "curl", "-s", "-w", "\n%{http_code}\n", "--data-urlencode", "body=Hello",
    "http://127.0.0.1:3000/boards/9")
assert saved("curl-board-9").startswith("not found\n404")
assert fetch("/boards/3")[1].count("<li>") == 3
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 5 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "migrations/0002_notes.sql",
             "src/main.rs", "src/app.rs", "src/app/boards.rs", "src/app/boards/number.rs", "src/app/about.rs",
             "src/components.rs", "src/components/button.rs", "src/components/card.rs",
             "src/components/label.rs", "src/components/textarea.rs", "src/db.rs", "src/features.rs",
             "src/features/boards.rs", "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the files back.
kept = {path: path.read_text() for path in (BOARD_FILE, BOARDS, NOTES_FILE)}
replace(BOARD_FILE, COUNT_LINE_OLD, COUNT_LINE)
edit(NOTES_FILE, ADD_END, COUNT_QUERY)
replace(BOARDS, CARD_COUNT_OLD, CARD_COUNT)
BOARDS.write_text(BOARDS.read_text() + NOTE_COUNT)
replace(BOARDS, BOARDS_FEATURES_OLD, BOARDS_FEATURES)
replace(BOARDS, BOARDS_VIEW_OLD, BOARDS_VIEW)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
assert "Tier TIDE, notes: 3" in re.sub(r"<!--.*?-->", "", fetch("/boards/3")[1])
assert re.sub(r"<!--.*?-->", "", fetch("/boards")[1]).count("Notes: 0") == 4
shoot("x-challenge-cards", "/boards", "Notes: 3", 480)
dev.stop()
for path, text in kept.items():
    path.write_text(text)
