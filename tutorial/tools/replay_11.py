"""Replays tutorial chapter 11 from the end of chapter 10, in the chapter's order.

The work folder starts as a copy of steps/10-sign-in, with the seven notes
the reader has at the end of chapter 10 and the maker's password, which the
replay sets with `cargo run -- set-password` as the reader did. Every snippet
the chapter shows is applied here as an edit, every command the chapter runs
is run here, and its output is saved to OUT/NN-name.txt, with the work
folder's path written as /path/to/playtest. After each stage the formatters
check the files, because every snippet the chapter shows must be formatted as
the tools would.

shot.mjs signs in to a real Chrome, presses the status toggles in the inbox
and reads them back after a reload. It also signs out from inside the page
and presses a toggle, which the procedure must refuse. Then it reads the
badges on board 3.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/11-triage, without its database file. Without it, the reader's files
must equal that folder's.

Usage: python3 -I replay_11.py REPO OUT [--write-step]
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
from html import unescape

REPO = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
WRITE_STEP = "--write-step" in sys.argv
WORK = OUT / "playtest"
START = REPO / "tutorial/steps/10-sign-in"
STEP = REPO / "tutorial/steps/11-triage"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
FEATURES_FILE, NOTES_FILE = WORK / "src/features.rs", WORK / "src/features/notes.rs"
INBOX, BOARD_FILE = WORK / "src/app/inbox.rs", WORK / "src/app/boards/number.rs"
MIGRATION, BADGE_FILE = WORK / "migrations/0006_status.sql", WORK / "src/components/badge.rs"
ENV = dict(os.environ, CARGO_NET_OFFLINE="true", PATH=f"{OUT / 'cli/bin'}:{os.environ['PATH']}")
ENV.pop("PORT", None)
READY = "ready on http://127.0.0.1:3000"
FAILED = "waiting for changes"
UP_TO_DATE = "no changes; application up to date"
runs = 0


def clean(text):
    """The text without colours, spinners and carriage returns."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\x00", "")
    lines = [line.removesuffix("\r").split("\r")[-1] for line in text.split("\n")]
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


def run(name, *command, cwd=WORK, env=ENV, typed=None):
    """Runs a command, with `typed` as what the reader types into it, and saves what it printed."""
    start = time.monotonic()
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, env=env, input=typed)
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
    """The status and the text of a page, with entities such as &#39; written as the characters they stand for."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:3000{path}", timeout=5) as response:
            return response.status, unescape(response.read().decode(errors="replace"))
    except urllib.error.HTTPError as error:
        return error.code, unescape(error.read().decode(errors="replace"))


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

    def until(self, name, *texts, seconds=900):
        """Waits until the dev server prints one of `texts`, then saves what it printed since the last save."""
        end = time.monotonic() + seconds
        while not any(text in clean(self.log.read_text())[self.seen:] for text in texts):
            assert self.process.poll() is None, f"the dev server stopped, see {self.log}"
            assert time.monotonic() < end, f"none of {texts!r} from the dev server, see {self.log}"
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
    """Sends a form as a browser would, and saves the answer's headers and body."""
    data = [part for field in fields for part in ("--data-urlencode", field)]
    return run(name, "curl", "-s", "-i", *data, f"http://127.0.0.1:3000{path}")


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




# The notes the reader has at the end of chapter 10, oldest first: six on
# board 3 and one on board 1, with their stars and the players who agree.
OLD_NOTES = [
    (3, "Took me four tries, but the last tap felt great.", "NULL", 0),
    (3, "I was stuck here for ages. Is there a hint for this one?", "NULL", 1),
    (3, "The board flashing when it clears is my favourite part.", "NULL", 0),
    (3, "The last move made me laugh out loud.", "4", 2),
    (3, "Board 3 took me twenty tries. Too hard for the third board.", "1", 0),
    (3, "The undo button saved me. Five stars!", "5", 0),
    (1, "A gentle start. I learned the rules without reading them.", "4", 0),
]
TRIES, STUCK, FLASH, LAUGH, HARD, UNDO, GENTLE = (body for _, body, _, _ in OLD_NOTES)
BUG = "The last tile didn't light up when I tapped it."
PASSWORD = "four tries and a laugh"

# A status for every note.
STATUS_SQL = """-- What the game's maker decided about each note. Every note starts open, and
-- the database refuses any status but these four.
ALTER TABLE notes ADD COLUMN status TEXT NOT NULL DEFAULT 'open'
    CHECK (status IN ('open', 'planned', 'fixed', 'wont_fix'));
"""

# The statuses in Rust.
NOTE_DOC = "/// One note on a board.\n"
STATUS = """/// What the game's maker decided about a note.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    /// Nobody has decided yet. Every note starts here.
    Open,
    /// The maker means to change the game.
    Planned,
    /// The game has changed.
    Fixed,
    /// The maker leaves the game as it is.
    WontFix,
}

impl Status {
    /// Every status, in the order the inbox shows them.
    pub const ALL: [Status; 4] = [
        Status::Open,
        Status::Planned,
        Status::Fixed,
        Status::WontFix,
    ];

    /// The status's name, as the database and the page keep it.
    pub fn name(self) -> &'static str {
        match self {
            Status::Open => "open",
            Status::Planned => "planned",
            Status::Fixed => "fixed",
            Status::WontFix => "wont_fix",
        }
    }

    /// The status's words, as people read them.
    pub fn label(self) -> &'static str {
        match self {
            Status::Open => "Open",
            Status::Planned => "Planned",
            Status::Fixed => "Fixed",
            Status::WontFix => "Won't fix",
        }
    }
}

/// Reads a status from its name.
impl FromStr for Status {
    type Err = &'static str;

    fn from_str(name: &str) -> Result<Status, &'static str> {
        Status::ALL
            .into_iter()
            .find(|status| status.name() == name)
            .ok_or("there's no such status")
    }
}

/// Reads a status from the text the database keeps.
impl TryFrom<String> for Status {
    type Error = &'static str;

    fn try_from(name: String) -> Result<Status, &'static str> {
        name.parse()
    }
}

"""
NOTE_END = ("    pub me_too: i64,\n}\n",
            "    pub me_too: i64,\n    #[sqlx(try_from = \"String\")]\n    pub status: Status,\n}\n")
SELECT_ON_BOARD = ('        "SELECT id, board, body, stars, me_too FROM notes \\\n',
                   '        "SELECT id, board, body, stars, me_too, status FROM notes \\\n')
SELECT_NEWEST = ('"SELECT id, board, body, stars, me_too FROM notes ORDER BY id DESC"',
                 '"SELECT id, board, body, stars, me_too, status FROM notes ORDER BY id DESC"')
TESTS_START = "#[cfg(test)]\nmod tests {\n"
SET_STATUS = """/// Gives a note a new status, and says whether there was such a note.
pub async fn set_status(db: &SqlitePool, id: i64, status: Status) -> sqlx::Result<bool> {
    let done = sqlx::query("UPDATE notes SET status = ? WHERE id = ?")
        .bind(status.name())
        .bind(id)
        .execute(db)
        .await?;
    Ok(done.rows_affected() == 1)
}

"""
STATUS_TESTS = """
    #[test]
    fn reads_a_status_by_its_name() {
        for status in Status::ALL {
            assert_eq!(status.name().parse(), Ok(status));
        }
        assert!("done".parse::<Status>().is_err());
    }

    #[tokio::test]
    async fn keeps_a_status() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        let note = &newest(&db).await.unwrap()[0];
        assert_eq!(note.status, Status::Open);
        assert!(set_status(&db, note.id, Status::Planned).await.unwrap());
        assert_eq!(newest(&db).await.unwrap()[0].status, Status::Planned);
        assert!(!set_status(&db, note.id + 1, Status::Fixed).await.unwrap());
    }
"""

# Mark a note.
INBOX_DOC = ("//! The game's maker's inbox: every note from every board, the newest first.\n",
             "//! The game's maker's inbox: every note from every board, the newest first,\n"
             "//! with a status for each.\n")
INBOX_USES_OLD = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{error::redirect, href, page},
    view::{View, attributes, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
    },
    db::db,
    features::notes,
};
"""
INBOX_USES_NEW = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        error::{bad_request, not_found, redirect, unauthorized},
        href, page,
    },
    runtime::{Event, procedure, signal},
    view::{View, attributes, component, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},
    },
    db::db,
    features::notes::{self, Note, Status},
};
"""
INBOX_LOOP_OLD = """        <ul class="space-y-3">
            for note in notes {
                <li>
                    card(
                        card_content(
                            <p class="text-sm text-muted-foreground">
                                "Board "
                                (note.board)
                                if let Some(stars) = note.stars {
                                    " · "
                                    (stars)
                                    " of 5 stars"
                                }
                                " · Me too: "
                                (note.me_too)
                            </p>
                            <p>(note.body)</p>
                        )
                    )
                </li>
            }
        </ul>
"""
INBOX_LOOP_NEW = """        <ul class="space-y-3">
            #[key(note.id)]
            for note in notes {
                inbox_card(note: note)
            }
        </ul>
"""
INBOX_CARD = """
/// One note in the inbox, with a toggle for each status.
#[component]
async fn inbox_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let group = format!("status-{id}");
    let current = signal(cx, || note.status.name().to_owned());
    Ok(view! {
        <li>
            card(
                card_content(
                    <p class="text-sm text-muted-foreground">
                        "Board "
                        (note.board)
                        if let Some(stars) = note.stars {
                            " · "
                            (stars)
                            " of 5 stars"
                        }
                        " · Me too: "
                        (note.me_too)
                    </p>
                    <p>(&note.body)</p>
                    toggle_group(
                        attrs: attributes! { class="mt-3" },
                        for status in Status::ALL {
                            let name = status.name();
                            toggle(
                                kind: ToggleKind::Exclusive,
                                size: ToggleSize::Sm,
                                attrs: attributes! {
                                    name=(&group)
                                    value=(name)
                                    :checked=$(current.get() == name)
                                    @change=$(async |_e: Event| {
                                        let saved = set_status(id, name.to_owned()).await;
                                        current.set(saved);
                                    })
                                },
                                (status.label())
                            )
                        }
                    )
                )
            )
        </li>
    })
}

/// Gives a note a new status, and returns the name of the status it has now.
/// Only the game's maker may.
#[procedure]
async fn set_status(cx: &Cx, id: i64, status: String) -> Result<String> {
    if !sign_in::signed_in(cx).await? {
        return Err(unauthorized().into());
    }
    let status: Status = status.parse().map_err(bad_request)?;
    if !notes::set_status(db(cx), id, status).await? {
        return Err(not_found().into());
    }
    Ok(status.name().to_owned())
}
"""

# Show the players.
BADGE_HELPER = ("#[must_use]\npub fn badge_variants(", "#[must_use]\n#[allow(dead_code)]\npub fn badge_variants(")
BOARD_USES = [
    ("    components::{\n        button::{ButtonSize, ButtonVariant, button},\n",
     "    components::{\n        badge::{BadgeVariant, badge},\n        button::{ButtonSize, ButtonVariant, button},\n"),
    ("        notes::{self, MAX_LEN, MAX_STARS, Note, Order},\n",
     "        notes::{self, MAX_LEN, MAX_STARS, Note, Order, Status},\n"),
]
BADGE = """                    if note.status != Status::Open {
                        badge(
                            variant: BadgeVariant::Secondary,
                            attrs: attributes! { class="mb-2" },
                            (note.status.label())
                        )
                    }
"""

# Make it yours.
OPEN_FIRST = ("""    sqlx::query_as("SELECT id, board, body, stars, me_too, status FROM notes ORDER BY id DESC")
        .fetch_all(db)
        .await
""", """    sqlx::query_as(
        "SELECT id, board, body, stars, me_too, status FROM notes \\
         ORDER BY status = 'open' DESC, id DESC",
    )
    .fetch_all(db)
    .await
""")
COLOURS_OLD = """                        badge(
                            variant: BadgeVariant::Secondary,
"""
COLOURS_NEW = """                        badge(
                            variant: match note.status {
                                Status::Fixed => BadgeVariant::Primary,
                                Status::WontFix => BadgeVariant::Outline,
                                _ => BadgeVariant::Secondary,
                            },
"""

# What the inbox shows: each card's note and the status whose toggle is on.
MARKS = """[...document.querySelectorAll('main li')].map((li) => [
    li.querySelectorAll('p')[1].innerText,
    li.querySelector('input:checked')?.value ?? null,
])"""
# What the board shows: each card's note and its badge, if it has one.
BADGES = """[...document.querySelectorAll('main ul li')].map((li) => [
    li.querySelector('p:not([role])').innerText,
    li.querySelector('span.rounded-md')?.innerText ?? null,
])"""


def signing_in(password):
    """JavaScript that sends the sign-in form with a password."""
    return f"""(() => {{
        document.querySelector('input[name=password]').value = {json.dumps(password)};
        document.querySelector('main form').requestSubmit();
        return true;
    }})()"""


def marking(body, label):
    """JavaScript that presses a status's toggle on the card of a note, then waits for the procedure."""
    return f"""(async () => {{
        const card = [...document.querySelectorAll('main li')].find((li) => li.innerText.includes({json.dumps(body)}));
        [...card.querySelectorAll('label')].find((l) => l.innerText.trim() === {json.dumps(label)}).click();
        await new Promise((done) => setTimeout(done, 800));
        return card.querySelector('input:checked').value;
    }})()"""


# JavaScript that signs out as another tab would, and keeps the errors the page
# runs into from then on.
SIGN_OUT_ELSEWHERE = """(async () => {
    window.caught = [];
    window.addEventListener('unhandledrejection', (e) => window.caught.push(String(e.reason)));
    window.addEventListener('error', (e) => window.caught.push(String(e.error ?? e.message)));
    const log = console.error.bind(console);
    console.error = (...args) => { window.caught.push(args.map(String).join(' ')); log(...args); };
    await fetch('/sign-out', { method: 'POST', redirect: 'manual' });
    return true;
})()"""


def statuses():
    """Each note's status in the database, by its text."""
    done = subprocess.run(["sqlite3", WORK / "playtest.db", "SELECT body, status FROM notes"],
                          capture_output=True, text=True, check=True)
    return dict(line.rsplit("|", 1) for line in done.stdout.splitlines())


# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 10 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits. The copy gets new timestamps:
# the build folder is shared with earlier runs from other folders, and with
# the old timestamps Cargo would keep a binary that looks for its assets in one
# of those. The notes the reader has go straight into the database, and the
# maker's password goes in as chapter 10 sets it.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 10")
dev = Dev()
dev.until("dev-start", READY)
values = ", ".join(f"({board}, '{body}', {stars}, {me_too})" for board, body, stars, me_too in OLD_NOTES)
assert run("setup-old-notes", "sqlite3", WORK / "playtest.db",
           f"INSERT INTO notes (board, body, stars, me_too) VALUES {values}") == 0
assert run("setup-password", "cargo", "run", "--", "set-password", typed=PASSWORD + "\n") == 0
assert "Saved." in saved("setup-password")

# A bug to fix, through the form, then the column.
post("bug-note", "/boards/3", f"body={BUG}", "stars=3")
assert saved("bug-note").startswith("HTTP/1.1 303")
MIGRATION.write_text(STATUS_SQL)
formatted("the column")
dev.until("dev-column", READY)
assert run("status-column", "sqlite3", WORK / "playtest.db", "SELECT status, body FROM notes") == 0
assert saved("status-column").count("open|") == 8, saved("status-column")
assert run("bad-status", "sqlite3", WORK / "playtest.db", "UPDATE notes SET status = 'done' WHERE id = 1") != 0
assert "CHECK constraint failed" in saved("bad-status"), saved("bad-status")

# The statuses in Rust.
edit(NOTES_FILE, NOTE_DOC, STATUS, before=True)
replace(NOTES_FILE, *NOTE_END)
replace(NOTES_FILE, *SELECT_ON_BOARD)
replace(NOTES_FILE, *SELECT_NEWEST)
edit(NOTES_FILE, TESTS_START, SET_STATUS, before=True)
text = NOTES_FILE.read_text()
assert text.endswith("    }\n}\n")
NOTES_FILE.write_text(text[:-2] + STATUS_TESTS + "}\n")
formatted("the statuses")
snapshot("statuses", "src/features/notes.rs")
dev.until("dev-statuses", READY)
code, text = cargo_test("test-statuses")
assert code == 0 and "test result: ok. 13 passed" in text

# Mark a note, in the inbox.
replace(INBOX, *INBOX_DOC)
replace(INBOX, INBOX_USES_OLD, INBOX_USES_NEW)
replace(INBOX, INBOX_LOOP_OLD, INBOX_LOOP_NEW)
INBOX.write_text(INBOX.read_text() + INBOX_CARD)
formatted("the inbox")
dev.until("dev-inbox", READY)
seen = shoot("x-mark", "/sign-in", "Sign in", 900,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", marking(BUG, "Fixed"),
             "--run", marking(STUCK, "Planned"),
             "--run", marking(HARD, "Won't fix"),
             "--run", marking(HARD, "Planned"),
             "--run", marking(HARD, "Won't fix"))
assert seen["ran"] == [True, "fixed", "planned", "wont_fix", "planned", "wont_fix"], seen["ran"]

# A new browser, signed in again, finds the toggles as they were left.
seen = shoot("x-marked", "/sign-in", "Sign in", 900,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", MARKS)
assert seen["ran"][-1][:3] == [[BUG, "fixed"], [GENTLE, "open"], [UNDO, "open"]], seen["ran"]
assert dict(seen["ran"][-1])[HARD] == "wont_fix" and dict(seen["ran"][-1])[STUCK] == "planned"
assert statuses()[BUG] == "fixed" and statuses()[STUCK] == "planned" and statuses()[HARD] == "wont_fix"

# Without a session, the procedure refuses: sign out from inside the page,
# then press a toggle.
seen = shoot("x-refused", "/sign-in", "Sign in", 900,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", SIGN_OUT_ELSEWHERE,
             "--run", marking(LAUGH, "Fixed"),
             "--run", "window.caught")
assert seen["ran"][2] == "fixed", seen["ran"]
assert any("Procedure call failed: 401 Unauthorized" in text for text in seen["ran"][3]), seen["ran"]
assert statuses()[LAUGH] == "open", statuses()

# Show the players.
assert run("ui-add", "topcoat", "ui", "add", "badge") == 0
assert run("ui-add-fmt", "cargo", "fmt") == 0
for old, new in BOARD_USES:
    replace(BOARD_FILE, old, new)
edit(BOARD_FILE, "                    if let Some(stars) = note.stars {\n", BADGE, before=True)
formatted("the badges")
snapshot("badges", "src/app/boards/number.rs")
dev.until("dev-badges", READY)
assert run("clippy-badge", "cargo", "clippy") == 0
assert "warning: function `badge_variants` is never used" in saved("clippy-badge"), saved("clippy-badge")
assert saved("clippy-badge").count("warning:") == 2, saved("clippy-badge")
replace(BADGE_FILE, *BADGE_HELPER)
formatted("the helper")
passes("clippy-badges", "cargo", "clippy")
seen = shoot("x-badges", "/boards/3", "Most agreed", 900, "--run", BADGES)
assert seen["ran"] == [[[BUG, "Fixed"], [UNDO, None], [HARD, "Won't fix"], [LAUGH, None], [FLASH, None],
                        [STUCK, "Planned"], [TRIES, None]]], seen["ran"]

# The tests, and the picture.
code, text = cargo_test("test-all")
assert code == 0 and "test result: ok. 13 passed" in text
TO_LIST = "window.scrollTo(0, document.querySelector('main ul').getBoundingClientRect().top + window.scrollY - 12)"
seen = shoot("11-board", "/boards/3", "Most agreed", 540, "--run", TO_LIST)
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 13 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "migrations/0002_notes.sql",
             "migrations/0003_stars.sql", "migrations/0004_me_too.sql", "migrations/0005_maker.sql",
             "migrations/0006_status.sql", "src/main.rs", "src/app.rs", "src/app/boards.rs",
             "src/app/boards/number.rs", "src/app/about.rs", "src/app/inbox.rs", "src/app/sign_in.rs",
             "src/app/sign_out.rs", "src/components.rs", "src/components/badge.rs", "src/components/button.rs",
             "src/components/card.rs", "src/components/input.rs", "src/components/label.rs",
             "src/components/textarea.rs", "src/components/toggle.rs", "src/db.rs", "src/features.rs",
             "src/features/boards.rs", "src/features/maker.rs", "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the files back.
kept = NOTES_FILE.read_text(), BOARD_FILE.read_text()
replace(NOTES_FILE, *OPEN_FIRST)
replace(BOARD_FILE, COLOURS_OLD, COLOURS_NEW)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
seen = shoot("x-challenge", "/sign-in", "Sign in", 900,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", MARKS)
marks = seen["ran"][-1]
assert [status for _, status in marks] == ["open"] * 5 + ["fixed", "wont_fix", "planned"], marks
seen = shoot("x-challenge-badges", "/boards/3", "Most agreed", 900,
             "--run", """[...document.querySelectorAll('main ul li span.rounded-md')].map((s) => [s.innerText, s.className])""")
classes = dict(seen["ran"][0])
assert "bg-primary" in classes["Fixed"] and "border-border" in classes["Won't fix"], classes
assert "bg-foreground/5" in classes["Planned"], classes
dev.stop()
NOTES_FILE.write_text(kept[0])
BOARD_FILE.write_text(kept[1])
