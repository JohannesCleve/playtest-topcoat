"""Replays tutorial chapter 9 from the end of chapter 8, in the chapter's order.

The work folder starts as a copy of steps/08-me-too, with the notes on board 3
that the reader has at the end of chapter 8, and their Me too counts. Every
snippet the chapter shows is applied here as an edit, every command the
chapter runs is run here, and its output is saved to OUT/NN-name.txt, with the
work folder's path written as /path/to/playtest. After each stage the
formatters check the files, because every snippet the chapter shows must be
formatted as the tools would.

shot.mjs drives a real Chrome: it picks each order, types in the search box,
and checks that the box keeps the cursor and that each card keeps its
element id when the list changes order.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/09-sort-and-filter, without its database file. Without it, the reader's
files must equal that folder's.

Usage: python3 -I replay_09.py REPO OUT [--write-step]
"""
import atexit
import json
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
START = REPO / "tutorial/steps/08-me-too"
STEP = REPO / "tutorial/steps/09-sort-and-filter"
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


def cargo_test(name):
    """Runs the tests, and returns what they printed and whether they passed."""
    code = run(name, "cargo", "test")
    return code, (OUT / f"{runs:02d}-{name}.txt").read_text()


def post(name, path, *fields):
    """Sends the note form as a browser would, and saves the answer's body and status."""
    data = [part for field in fields for part in ("--data-urlencode", field)]
    return run(name, "curl", "-s", "-w", "\n%{http_code}\n", *data, f"http://127.0.0.1:3000{path}")


def saved(name):
    return (OUT / f"{runs:02d}-{name}.txt").read_text()


def shoot(name, path, wait, height, *actions):
    """Takes a picture of a page after the actions, and returns what the page showed."""
    command = ["node", SHOT, f"http://127.0.0.1:3000{path}", OUT / f"{name}.png", "--height", str(height),
               "--wait", wait, *actions]
    done = subprocess.run(command, capture_output=True, text=True, env=ENV, timeout=180)
    assert done.returncode == 0, done.stderr
    save(name, done.stdout)
    return json.loads(done.stdout)


# What the list shows: each note's text, in order, or the line that stands in
# for an empty list.
LIST = """(document.querySelector('main ul')
    ? [...document.querySelectorAll('main ul li p:not([role])')].map((p) => p.innerText)
    : document.querySelector('main').innerText.split('\\n').at(-1))"""
# Each card's element id and its note's text.
CARDS = "[...document.querySelectorAll('main ul li')].map((li) => [li.id, li.querySelector('p:not([role])').innerText])"


def picking(words):
    """JavaScript that picks an order by the words on its toggle, then reads the list."""
    return f"""(async () => {{
        [...document.querySelectorAll('label')].find((label) => label.innerText.trim() === {json.dumps(words)}).click();
        await new Promise((done) => setTimeout(done, 800));
        return {LIST};
    }})()"""


def typing(word):
    """JavaScript that types a word in the search box, then reads the list and whether the box kept the cursor."""
    return f"""(async () => {{
        const box = document.querySelector('input[type=search]');
        box.focus();
        box.value = {json.dumps(word)};
        box.dispatchEvent(new Event('input', {{ bubbles: true }}));
        await new Promise((done) => setTimeout(done, 800));
        return [document.activeElement === box, {LIST}];
    }})()"""


# Scrolls the page to the row of toggles, so that the picture shows them and the notes.
TO_TOGGLES = "window.scrollTo(0, document.querySelector('input[name=order]').closest('div').getBoundingClientRect().top + window.scrollY - 24)"

# The notes on board 3 at the end of chapter 8, with the players who agree.
OLD_NOTES = [
    ("Took me four tries, but the last tap felt great.", "NULL", 0),
    ("I was stuck here for ages. Is there a hint for this one?", "NULL", 1),
    ("The board flashing when it clears is my favourite part.", "NULL", 0),
    ("The last move made me laugh out loud.", "4", 2),
]
TRIES, STUCK, FLASH, LAUGH = (note for note, _, _ in OLD_NOTES)
# Two more, so that the orders have something to sort.
HARD = "Board 3 took me twenty tries. Too hard for the third board."
UNDO = "The undo button saved me. Five stars!"
NEW_NOTES = [(HARD, 1), (UNDO, 5)]

# The list, in a shard.
PAGE_EDITS = [
    ("    runtime::{Event, procedure, signal},\n", "    runtime::{Event, procedure, shard, signal},\n"),
]
NOTES_LINE = "    let notes = notes::on_board(db(cx), board.number).await?;\n"
OLD_LIST_START = "        if notes.is_empty() {\n"
OLD_LIST_END = "            </ul>\n        }\n"
SHARD_CALL = "        note_list(board: board.number)\n"
CARD_DOC = "/// One note, with its stars and a button for players who agree.\n"
SHARD_A = """/// The notes on a board. The server can render the list again on its own,
/// without the rest of the page.
#[shard]
async fn note_list(cx: &Cx, board: i64) -> Result<impl View> {
    let notes = notes::on_board(db(cx), board).await?;
    Ok(view! {
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                #[key(note.id)]
                for note in notes {
                    note_card(note: note)
                }
            </ul>
        }
    })
}

"""
LI_OPEN = "        <li id=(element_id(cx))>\n"
CARD_START = "    Ok(view! {\n        card(\n"
CARD_END = "            )\n        )\n    })\n}\n\n/// Counts one more"
LI_CLOSE = "        </li>\n"
LIST_ITEM = "                    <li>note_card(note: note)</li>\n"

# Sorting: the orders, and the query that uses one.
NOTES_USE_OLD = "use sqlx::{FromRow, SqlitePool};\n"
NOTES_USE = "use std::str::FromStr;\n\nuse sqlx::{FromRow, SqlitePool};\n"
NOTES_USE_SAFE = "use std::str::FromStr;\n\nuse sqlx::{AssertSqlSafe, FromRow, SqlitePool};\n"
NOTE_DOC = "/// One note on a board.\n"
ORDER = """/// The orders a board's notes can be listed in.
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

"""
ON_BOARD_OLD = """/// The notes on a board, the newest first.
pub async fn on_board(db: &SqlitePool, board: i64) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY id DESC")
        .bind(board)
        .fetch_all(db)
        .await
}
"""
ON_BOARD_FORMAT = """/// The notes on a board, in the given order.
pub async fn on_board(db: &SqlitePool, board: i64, order: Order) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(&sql).bind(board).fetch_all(db).await
}
"""
QUERY_FORMAT = "    sqlx::query_as(&sql).bind(board).fetch_all(db).await\n"
QUERY_SAFE = """    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .fetch_all(db)
        .await
"""
PAGE_SORT_EDITS = [
    ("        textarea::textarea,\n", "        textarea::textarea,\n        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},\n"),
    ("        notes::{self, MAX_LEN, MAX_STARS, Note},\n", "        notes::{self, MAX_LEN, MAX_STARS, Note, Order},\n"),
]
BOARD_LINE = "pub async fn page(cx: &Cx) -> Result<impl View> {\n    let board = board(cx).await?;\n"
ORDER_SIGNAL = "    let order = signal(cx, || \"newest\".to_owned());\n"
TOGGLES = """        <div class="flex flex-wrap items-center gap-3">
            toggle_group(
                for (name, words) in ORDERS {
                    toggle(
                        kind: ToggleKind::Exclusive,
                        size: ToggleSize::Sm,
                        attrs: attributes! {
                            name="order"
                            value=(name)
                            :checked=$(order.get() == name)
                            @change=$(|_e: Event| order.set(name.to_owned()))
                        },
                        (words)
                    )
                }
            )
        </div>
"""
SHARD_CALL_ORDER = "        note_list(board: board.number, order: $(order.get()))\n"
SHARD_DOC_A = "/// The notes on a board. The server can render the list again on its own,\n"
ORDERS_CONST = """/// The orders a player can pick, by the name the page sends and the words it shows.
const ORDERS: [(&str, &str); 3] = [
    ("newest", "Newest"),
    ("agreed", "Most agreed"),
    ("fewest", "Fewest stars"),
];

"""
SHARD_START_A = """/// The notes on a board. The server can render the list again on its own,
/// without the rest of the page.
#[shard]
async fn note_list(cx: &Cx, board: i64) -> Result<impl View> {
    let notes = notes::on_board(db(cx), board).await?;
"""
SHARD_START_B = """/// The notes on a board, in the order the player picked. The server renders the
/// list again whenever the order changes.
#[shard]
async fn note_list(cx: &Cx, board: i64, order: String) -> Result<impl View> {
    let order: Order = order.parse().map_err(bad_request)?;
    let notes = notes::on_board(db(cx), board, order).await?;
"""

# Finding a word.
ON_BOARD_B = """/// The notes on a board, in the given order.
pub async fn on_board(db: &SqlitePool, board: i64, order: Order) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .fetch_all(db)
        .await
}
"""
ON_BOARD_C = """/// The notes on a board that have `word` in them, in the given order. An empty
/// word finds every note.
pub async fn on_board(
    db: &SqlitePool,
    board: i64,
    order: Order,
    word: &str,
) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, body, stars, me_too FROM notes \\
         WHERE board = ? AND lower(body) LIKE lower(?) ESCAPE '\\\\' \\
         ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .bind(pattern(word))
        .fetch_all(db)
        .await
}

/// The LIKE pattern that finds `word` anywhere in a note. A backslash before
/// `%` and `_` makes them stand for themselves, not for any text.
fn pattern(word: &str) -> String {
    let word = word
        .replace('\\\\', "\\\\\\\\")
        .replace('%', "\\\\%")
        .replace('_', "\\\\_");
    format!("%{word}%")
}
"""
PAGE_FIND_EDITS = [
    ("        card::{card, card_content},\n", "        card::{card, card_content},\n        input::input,\n"),
]
WORD_SIGNAL = "    let word = signal(cx, String::new);\n"
TOGGLES_END = "                }\n            )\n        </div>\n"
SEARCH = """            <div class="min-w-48 flex-1">
                input(
                    attrs: attributes! {
                        type="search"
                        placeholder="Find a word"
                        aria-label="Find a word"
                        @input=$(|e: Event| word.set(e.target.value))
                    }
                )
            </div>
"""
SHARD_CALL_WORD = "        note_list(board: board.number, order: $(order.get()), word: $(word.get()))\n"
SHARD_C = """/// The notes on a board, in the order the player picked and with the word they
/// typed. The server renders the list again whenever either changes.
#[shard]
async fn note_list(cx: &Cx, board: i64, order: String, word: String) -> Result<impl View> {
    let order: Order = order.parse().map_err(bad_request)?;
    let notes = notes::on_board(db(cx), board, order, word.trim()).await?;
    let none = if word.trim().is_empty() {
        "No notes yet."
    } else {
        "No notes have that word."
    };
    Ok(view! {
        if notes.is_empty() {
            <p>(none)</p>
        } else {
"""
SHARD_B_END = """    Ok(view! {
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
"""

# The tests.
TEST_CALLS = [
    ("        let notes = on_board(&db, 3).await.unwrap();\n",
     "        let notes = on_board(&db, 3, Order::Newest, \"\").await.unwrap();\n"),
    ("        let id = on_board(&db, 3).await.unwrap()[0].id;\n",
     "        let id = on_board(&db, 3, Order::Newest, \"\").await.unwrap()[0].id;\n"),
    ("        assert_eq!(on_board(&db, 3).await.unwrap()[0].me_too, 2);\n",
     "        let notes = on_board(&db, 3, Order::Newest, \"\").await.unwrap();\n"
     "        assert_eq!(notes[0].me_too, 2);\n"),
]
TESTS_ANCHOR = """        assert_eq!(agree(&db, id + 1).await.unwrap(), None);
    }
"""
TESTS = """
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
"""

# Make it yours.
MOST_ANCHOR = """    /// The note with the fewest stars first, and the notes without stars last.
    FewestStars,
"""
MOST = """    /// The note with the most stars first, and the notes without stars last.
    MostStars,
"""
MOST_SQL_ANCHOR = """            Order::FewestStars => "stars IS NULL, stars, id DESC",
"""
MOST_SQL = """            Order::MostStars => "stars IS NULL, stars DESC, id DESC",
"""
MOST_NAME_ANCHOR = """            "fewest" => Ok(Order::FewestStars),
"""
MOST_NAME = """            "most" => Ok(Order::MostStars),
"""
ORDERS_OLD = """const ORDERS: [(&str, &str); 3] = [
    ("newest", "Newest"),
    ("agreed", "Most agreed"),
    ("fewest", "Fewest stars"),
];
"""
ORDERS_MOST = """const ORDERS: [(&str, &str); 4] = [
    ("newest", "Newest"),
    ("agreed", "Most agreed"),
    ("fewest", "Fewest stars"),
    ("most", "Most stars"),
];
"""
LIST_OPEN = """            <ul class="space-y-3">
"""
COUNT = """            <p class="text-sm text-muted-foreground">
                (notes.len())
                if notes.len() == 1 {
                    " note"
                } else {
                    " notes"
                }
            </p>
"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 8 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits. The copy gets new timestamps:
# the build folder is shared with earlier runs from other folders, and with
# the old timestamps Cargo would keep a binary that looks for its assets in one
# of those. The notes and counts the reader has at the end of chapter 8 go
# straight into the database, and the two new notes go through the form.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 8")
dev = Dev()
dev.until("dev-start", READY)
values = ", ".join(f"(3, '{body}', {stars}, {me_too})" for body, stars, me_too in OLD_NOTES)
assert run("setup-old-notes", "sqlite3", WORK / "playtest.db",
           f"INSERT INTO notes (board, body, stars, me_too) VALUES {values}") == 0
for n, (body, stars) in enumerate(NEW_NOTES):
    post(f"new-note-{n + 1}", "/boards/3", f"body={body}", f"stars={stars}")
    assert saved(f"new-note-{n + 1}").startswith("\n303")

# The list, in a shard.
for old, new in PAGE_EDITS:
    replace(BOARD_FILE, old, new)
replace(BOARD_FILE, NOTES_LINE, "")
text = BOARD_FILE.read_text()
start = text.index(OLD_LIST_START)
end = text.index(OLD_LIST_END, start) + len(OLD_LIST_END)
assert LIST_ITEM in text[start:end]
BOARD_FILE.write_text(text[:start] + SHARD_CALL + text[end:])
edit(BOARD_FILE, CARD_DOC, SHARD_A, before=True)
text = BOARD_FILE.read_text()
card = text.index("async fn note_card")
start = text.index(CARD_START, card) + len("    Ok(view! {\n")
end = text.index(CARD_END, card) + len("            )\n        )\n")
BOARD_FILE.write_text(text[:start] + LI_OPEN + text[start:end] + LI_CLOSE + text[end:])
assert run("topcoat-fmt-li", "topcoat", "fmt") == 0
assert "1 modified" in saved("topcoat-fmt-li")
formatted("the shard")
snapshot("shard", "src/app/boards/number.rs")
dev.until("dev-shard", READY)
status, html = fetch("/boards/3")
assert status == 200 and html.count('<li id="tc-') == 6, status

# Sorting, first with a query built by format!, which sqlx turns away.
assert run("ui-add", "topcoat", "ui", "add", "toggle", "input") == 0
assert run("ui-add-fmt", "cargo", "fmt") == 0
replace(NOTES_FILE, NOTES_USE_OLD, NOTES_USE)
edit(NOTES_FILE, NOTE_DOC, ORDER, before=True)
replace(NOTES_FILE, ON_BOARD_OLD, ON_BOARD_FORMAT)
for old, new in PAGE_SORT_EDITS:
    replace(BOARD_FILE, old, new)
edit(BOARD_FILE, BOARD_LINE, ORDER_SIGNAL)
edit(BOARD_FILE, SHARD_CALL, TOGGLES, before=True)
replace(BOARD_FILE, SHARD_CALL, SHARD_CALL_ORDER)
replace(BOARD_FILE, SHARD_START_A, SHARD_START_B)
edit(BOARD_FILE, SHARD_START_B, ORDERS_CONST, before=True)
formatted("the orders")
unsafe = dev.until("dev-format", FAILED)
assert "error[E0277]: dynamic SQL strings should be audited for possible injections" in unsafe
assert unsafe.count("error[") == 1, unsafe
replace(NOTES_FILE, NOTES_USE, NOTES_USE_SAFE)
replace(NOTES_FILE, QUERY_FORMAT, QUERY_SAFE)
assert ON_BOARD_B in NOTES_FILE.read_text()
formatted("AssertSqlSafe")
snapshot("sort", "src/app/boards/number.rs", "src/features/notes.rs")
dev.until("dev-sort", READY)
seen = shoot("x-sort", "/boards/3", "Most agreed", 900,
             "--run", LIST,
             "--run", picking("Most agreed"),
             "--run", picking("Fewest stars"),
             "--run", picking("Newest"))
newest = [UNDO, HARD, LAUGH, FLASH, STUCK, TRIES]
assert seen["ran"] == [newest, [LAUGH, STUCK, UNDO, HARD, FLASH, TRIES],
                       [HARD, LAUGH, UNDO, FLASH, STUCK, TRIES], newest], seen["ran"]

# Finding a word.
replace(NOTES_FILE, ON_BOARD_B, ON_BOARD_C)
for old, new in PAGE_FIND_EDITS:
    replace(BOARD_FILE, old, new)
edit(BOARD_FILE, ORDER_SIGNAL, WORD_SIGNAL)
replace(BOARD_FILE, TOGGLES_END, "                }\n            )\n" + SEARCH + "        </div>\n")
replace(BOARD_FILE, SHARD_CALL_ORDER, SHARD_CALL_WORD)
text = BOARD_FILE.read_text()
assert text.count(SHARD_START_B + SHARD_B_END) == 1
BOARD_FILE.write_text(text.replace(SHARD_START_B + SHARD_B_END, SHARD_C))
formatted("the search box")
dev.until("dev-find", READY)
seen = shoot("x-find", "/boards/3", "Most agreed", 900,
             "--run", typing("board"),
             "--run", typing("BOARD"),
             "--run", typing("zebra"),
             "--run", typing(""))
assert seen["ran"] == [[True, [HARD, FLASH]], [True, [HARD, FLASH]], [True, "No notes have that word."],
                       [True, newest]], seen["ran"]
seen = shoot("x-ids", "/boards/3", "Most agreed", 900,
             "--run", CARDS,
             "--run", f"(async () => {{ await {picking('Most agreed')}; return {CARDS}; }})()")
before, after = seen["ran"]
assert sorted(before) == sorted(after) and before != after, seen["ran"]

# The tests.
for old, new in TEST_CALLS:
    replace(NOTES_FILE, old, new)
edit(NOTES_FILE, TESTS_ANCHOR, TESTS)
formatted("the tests")
code, text = cargo_test("test-orders")
assert code == 0 and "test result: ok. 8 passed" in text

# The picture.
seen = shoot("09-board", "/boards/3", "Fewest stars", 620,
             "--run", picking("Fewest stars"),
             "--run", typing("board"),
             "--run", TO_TOGGLES)
assert seen["ran"][:2] == [[HARD, LAUGH, UNDO, FLASH, STUCK, TRIES], [True, [HARD, FLASH]]], seen["ran"]
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 8 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "migrations/0002_notes.sql",
             "migrations/0003_stars.sql", "migrations/0004_me_too.sql", "src/main.rs", "src/app.rs",
             "src/app/boards.rs", "src/app/boards/number.rs", "src/app/about.rs", "src/components.rs",
             "src/components/button.rs", "src/components/card.rs", "src/components/input.rs",
             "src/components/label.rs", "src/components/textarea.rs", "src/components/toggle.rs", "src/db.rs",
             "src/features.rs", "src/features/boards.rs", "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the files back.
kept = BOARD_FILE.read_text(), NOTES_FILE.read_text()
edit(NOTES_FILE, MOST_ANCHOR, MOST)
edit(NOTES_FILE, MOST_SQL_ANCHOR, MOST_SQL)
edit(NOTES_FILE, MOST_NAME_ANCHOR, MOST_NAME)
replace(BOARD_FILE, ORDERS_OLD, ORDERS_MOST)
edit(BOARD_FILE, LIST_OPEN, COUNT, before=True)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
seen = shoot("x-challenge", "/boards/3", "Most stars", 900,
             "--run", picking("Most stars"),
             "--run", "document.querySelector('main ul').previousElementSibling.innerText",
             "--run", typing("undo"),
             "--run", "document.querySelector('main ul').previousElementSibling.innerText")
assert seen["ran"] == [[UNDO, LAUGH, HARD, FLASH, STUCK, TRIES], "6 notes", [True, [UNDO]], "1 note"], seen["ran"]
dev.stop()
BOARD_FILE.write_text(kept[0])
NOTES_FILE.write_text(kept[1])
