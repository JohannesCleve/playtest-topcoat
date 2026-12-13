"""Replays tutorial chapter 10 from the end of chapter 9, in the chapter's order.

The work folder starts as a copy of steps/09-sort-and-filter, with the six
notes on board 3 that the reader has at the end of chapter 9. Every snippet
the chapter shows is applied here as an edit, every command the chapter runs
is run here, and its output is saved to OUT/NN-name.txt, with the work
folder's path written as /path/to/playtest. After each stage the formatters
check the files, because every snippet the chapter shows must be formatted as
the tools would.

curl sends the sign-in form and checks the cookie that comes back, and
shot.mjs signs in and out in a real Chrome. The password tests run twice,
before and after the profile that optimizes bcrypt, and the second run must
be more than twice as fast.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/10-sign-in, without its database file. Without it, the reader's files
must equal that folder's.

Usage: python3 -I replay_10.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/09-sort-and-filter"
STEP = REPO / "tutorial/steps/10-sign-in"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
FEATURES_FILE, NOTES_FILE = WORK / "src/features.rs", WORK / "src/features/notes.rs"
MAKER_FILE, MIGRATION = WORK / "src/features/maker.rs", WORK / "migrations/0005_maker.sql"
INBOX, SIGN_IN, SIGN_OUT = WORK / "src/app/inbox.rs", WORK / "src/app/sign_in.rs", WORK / "src/app/sign_out.rs"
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



# The notes on board 3 at the end of chapter 9, oldest first, with their stars
# and the players who agree.
OLD_NOTES = [
    ("Took me four tries, but the last tap felt great.", "NULL", 0),
    ("I was stuck here for ages. Is there a hint for this one?", "NULL", 1),
    ("The board flashing when it clears is my favourite part.", "NULL", 0),
    ("The last move made me laugh out loud.", "4", 2),
    ("Board 3 took me twenty tries. Too hard for the third board.", "1", 0),
    ("The undo button saved me. Five stars!", "5", 0),
]
GENTLE = "A gentle start. I learned the rules without reading them."
PASSWORD = "four tries and a laugh"

# The inbox, open to everyone for now.
NOTE_FIELDS = ("    pub id: i64,\n", "    pub board: i64,\n")
ON_BOARD_SQL = ('        "SELECT id, body, stars, me_too FROM notes \\\n',
                '        "SELECT id, board, body, stars, me_too FROM notes \\\n')
NEWEST_ANCHOR = "/// The LIKE pattern that finds `word` anywhere in a note."
NEWEST = """/// Every note on every board, the newest first.
pub async fn newest(db: &SqlitePool) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT id, board, body, stars, me_too FROM notes ORDER BY id DESC")
        .fetch_all(db)
        .await
}

"""
INBOX_USES_A = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

use crate::{
    components::card::{card, card_content},
    db::db,
    features::notes,
};
"""
INBOX_TITLE = """#[page(with(Metadata::new().title("Inbox | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
"""
INBOX_HEADING_A = """        <h1>"Inbox"</h1>
"""
INBOX_LIST = """        <ul class="space-y-3">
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
INBOX_A = ("//! The game's maker's inbox: every note from every board, the newest first.\n\n"
           + INBOX_USES_A + "\n" + INBOX_TITLE
           + "    let notes = notes::newest(db(cx)).await?;\n    Ok(view! {\n"
           + INBOX_HEADING_A + INBOX_LIST + "    })\n}\n")
MODS = "mod about;\nmod boards;\n"

# Cookies and sessions: the features, and the tables.
FEATURES_OLD = ('features = ["asset", "discover", "font-fontsource", "metadata", "router", "runtime", "serve", '
                '"tailwind", "ui", "view"] }\n\n[build')
FEATURES_NEW = ('features = ["asset", "cookie", "discover", "font-fontsource", "metadata", "router", "runtime", '
                '"serve", "session", "tailwind", "ui", "view"] }\n\n[build')
TABLES = """-- The game's maker's password, as a bcrypt hash. The site has one maker, so
-- the table holds one row at most.
CREATE TABLE maker (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);

-- The maker's sessions: the hash of each session's token, and when the
-- session ends, in seconds since 1970.
CREATE TABLE sessions (
    token_hash BLOB PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
"""

# A password, hashed.
BCRYPT = 'bcrypt = "0.19.3"\n'
SERDE = 'serde = { version = "1.0.230", features = ["derive"] }\n'
MAKER_A = """//! The game's maker: the password they sign in with, and their sessions.

use sqlx::SqlitePool;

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
        "INSERT INTO maker (id, password_hash) VALUES (1, ?) \\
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
"""
FEATURE_MODS = ("pub mod boards;\n", "pub mod maker;\n")
MAKER_TESTS = """
#[cfg(test)]
mod tests {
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
}
"""
PROFILE = """
# bcrypt is slow on purpose, and many times slower without optimizations, so
# build it and its cipher optimized even while developing.
[profile.dev.package.bcrypt]
opt-level = 3

[profile.dev.package.blowfish]
opt-level = 3
"""

# Set the password.
MAIN_OLD = """#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    topcoat::start(app::router(db)).await.unwrap();
}
"""
MAIN_NEW = """use std::io;

use sqlx::SqlitePool;

use crate::features::maker;

#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    if std::env::args().nth(1).as_deref() == Some("set-password") {
        ask_for_password(&db).await;
    } else {
        topcoat::start(app::router(db)).await.unwrap();
    }
}

/// Asks for the maker's new password in the terminal, and keeps it.
async fn ask_for_password(db: &SqlitePool) {
    println!("The maker's new password, from 12 to 72 bytes:");
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let password = line.trim_end_matches(['\\r', '\\n']);
    match maker::check(password) {
        Ok(()) => {
            maker::set_password(db, password).await.unwrap();
            println!("Saved. Sign in at /sign-in.");
        }
        Err(problem) => eprintln!("Not saved: {problem}."),
    }
}
"""

# Sessions.
MAKER_USE_OLD = "use sqlx::SqlitePool;\n"
MAKER_USE_NEW = """use std::time::{SystemTime, UNIX_EPOCH};

use sqlx::SqlitePool;
use topcoat::session::{Session, TokenHash};
"""
SESSIONS = """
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
"""
IS_PASSWORD_END = """    Ok(hash.is_some_and(|hash| bcrypt::verify(password, &hash).unwrap_or(false)))
}
"""
TESTS_USE = ("    use super::*;\n", "    use std::time::Duration;\n\n")
TESTS_END = """        assert!(!is_password(&db, "board three rocks").await.unwrap());
    }
"""
SESSION_TEST = """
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
"""

# The sign-in page.
SIGN_IN_PAGE = """//! The page where the game's maker signs in.

use serde::Deserialize;
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        content::Form,
        error::{SeeOther, see_other},
        href, page, query_params, route,
    },
    session,
    view::{View, attributes, element_id, view},
};

use crate::{
    app::inbox,
    components::{button::button, input::input, label::label},
    db::db,
    features::maker,
};

/// The sign-in page's query, which says when a password was wrong.
#[query_params(error = redirect("?"))]
struct SignInQuery {
    wrong: Option<bool>,
}

#[page(with(Metadata::new().title("Sign in | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let wrong = query_params::<SignInQuery>(cx)?.wrong == Some(true);
    let password = element_id(cx);
    Ok(view! {
        <h1>"Sign in"</h1>
        <p class="text-muted-foreground">
            "This part of the site is for the game's maker."
        </p>
        <form method="post" action=(href!(sign_in)) class="max-w-sm space-y-3">
            label(attrs: attributes! { for=(&password) }, "Password")
            input(
                attrs: attributes! {
                    id=(&password)
                    type="password"
                    name="password"
                    autocomplete="current-password"
                    required=""
                }
            )
            if wrong {
                <p class="text-sm text-destructive">
                    "That isn't the password. Try again."
                </p>
            }
            button(attrs: attributes! { type="submit" }, "Sign in")
        </form>
    })
}
"""
SIGN_IN_ROUTE = """
/// The field of the sign-in form.
#[derive(Deserialize)]
struct SignIn {
    password: String,
}

/// Signs the maker in and sends them to their inbox. A wrong password goes back
/// to the sign-in page, which says so.
#[route(POST)]
async fn sign_in(cx: &Cx, Form(form): Form<SignIn>) -> Result<SeeOther> {
    if !maker::is_password(db(cx), &form.password).await? {
        return Ok(see_other(href!(page).query([("wrong", true)]).resolve(cx)));
    }
    let session = session::start(cx).await?;
    maker::keep_session(db(cx), &session).await?;
    Ok(see_other(href!(inbox::page).resolve(cx)))
}
"""
SIGNED_IN = """
/// Whether the request comes from the game's maker, signed in.
pub async fn signed_in(cx: &Cx) -> Result<bool> {
    let Some(hash) = session::token_hash(cx).await? else {
        return Ok(false);
    };
    Ok(maker::has_session(db(cx), &hash).await?)
}
"""
COOKIE_USE = ("    context::Cx,\n", "    cookie::CookieLayer,\n")
RUNTIME_LAYER = ("        .layer(RuntimeLayer::new())\n", "        .layer(CookieLayer::new())\n")
NO_LAYER = "attempted to access cookies, but the cookie layer is not installed"

# Guard the inbox.
INBOX_USES_B = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{error::redirect, href, page},
    view::{View, view},
};

use crate::{
    app::sign_in,
    components::card::{card, card_content},
    db::db,
    features::notes,
};
"""
GUARD = """    if !sign_in::signed_in(cx).await? {
        return Err(redirect(href!(sign_in::page).resolve(cx)).into());
    }
"""
NOT_FOUND_ERRORS = ("""    router::{
        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode, error::NotFoundError, href,
        layout, module_router, not_found, page, request,
    },
""", """    router::{
        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode,
        error::{NotFoundError, RedirectError},
        href, layout, module_router, not_found, page, request,
    },
""")
NOT_FOUND_OLD = """/// The page for an address the site doesn't have. Any other error is printed
/// in the terminal, then goes on to the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
"""
NOT_FOUND_NEW = """/// The page for an address the site doesn't have. A redirect goes on to the
/// router as it is, and any other error is printed in the terminal first.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<RedirectError>().is_some() {
        return Err(error);
    }
"""

# Sign out.
SIGN_OUT_FILE = """//! Where the game's maker signs out.

use topcoat::{
    Result,
    context::Cx,
    router::{
        error::{SeeOther, see_other},
        href, route,
    },
    session,
};

use crate::{db::db, features::maker};

/// Ends the maker's session, and sends them to the home page.
#[route(POST)]
pub async fn sign_out(cx: &Cx) -> Result<SeeOther> {
    if let Some(hash) = session::stop(cx).await? {
        maker::end_session(db(cx), &hash).await?;
    }
    Ok(see_other(href!(super::home).resolve(cx)))
}
"""
INBOX_USES_C = """use topcoat::{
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
INBOX_HEADING_C = """        <div class="flex items-center justify-between">
            <h1>"Inbox"</h1>
            <form method="post" action=(href!(sign_out::sign_out))>
                button(
                    variant: ButtonVariant::Outline,
                    attrs: attributes! { type="submit" },
                    "Sign out"
                )
            </form>
        </div>
"""

# Make it yours.
MENU_ANCHOR = """const MENU: &[(&str, &(dyn HrefTarget + Sync))] =
    &[("Boards", &boards::page), ("About", &about::page)];
"""
MAKER_MENU = """
/// The pages in the header for the signed-in maker, with the inbox too.
const MAKER_MENU: &[(&str, &(dyn HrefTarget + Sync))] = &[
    ("Boards", &boards::page),
    ("About", &about::page),
    ("Inbox", &inbox::page),
];
"""
MENU_OLD = """async fn menu(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <nav class="flex gap-6">
            for (label, target) in MENU {
"""
MENU_NEW = """async fn menu(cx: &Cx) -> Result<impl View> {
    let pages = if sign_in::signed_in(cx).await? {
        MAKER_MENU
    } else {
        MENU
    };
    Ok(view! {
        <nav class="flex gap-6">
            for (label, target) in pages {
"""
OLD_SESSIONS = """
/// Ends every session whose time is up.
pub async fn end_old_sessions(db: &SqlitePool) -> sqlx::Result<()> {
    sqlx::query("DELETE FROM sessions WHERE expires_at <= ?")
        .bind(seconds(SystemTime::now()))
        .execute(db)
        .await?;
    Ok(())
}
"""
KEEP_SESSION_CALL = "    maker::keep_session(db(cx), &session).await?;\n"
END_OLD_CALL = "    maker::end_old_sessions(db(cx)).await?;\n"


def signing_in(password):
    """JavaScript that sends the sign-in form with a password."""
    return f"""(() => {{
        document.querySelector('input[name=password]').value = {json.dumps(password)};
        document.querySelector('main form').requestSubmit();
        return true;
    }})()"""


def sessions():
    """How many sessions the database holds."""
    done = subprocess.run(["sqlite3", WORK / "playtest.db", "SELECT count(*) FROM sessions"],
                          capture_output=True, text=True, check=True)
    return int(done.stdout)


# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 9 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits. The copy gets new timestamps:
# the build folder is shared with earlier runs from other folders, and with
# the old timestamps Cargo would keep a binary that looks for its assets in one
# of those. The notes and counts the reader has at the end of chapter 9 go
# straight into the database.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 9")
dev = Dev()
dev.until("dev-start", READY)
values = ", ".join(f"(3, '{body}', {stars}, {me_too})" for body, stars, me_too in OLD_NOTES)
assert run("setup-old-notes", "sqlite3", WORK / "playtest.db",
           f"INSERT INTO notes (board, body, stars, me_too) VALUES {values}") == 0

# The inbox, open to everyone for now. First a note on another board.
post("gentle-note", "/boards/1", f"body={GENTLE}", "stars=4")
assert saved("gentle-note").startswith("HTTP/1.1 303")
replace(NOTES_FILE, NOTE_FIELDS[0], NOTE_FIELDS[0] + NOTE_FIELDS[1])
replace(NOTES_FILE, *ON_BOARD_SQL)
edit(NOTES_FILE, NEWEST_ANCHOR, NEWEST, before=True)
INBOX.write_text(INBOX_A)
replace(APP, MODS, MODS + "mod inbox;\n")
formatted("the inbox")
snapshot("inbox", "src/app/inbox.rs", "src/features/notes.rs")
dev.until("dev-inbox", READY)
status, html = fetch("/inbox")
order = [GENTLE] + [body for body, _, _ in reversed(OLD_NOTES)]
assert status == 200 and [html.index(body) for body in order] == sorted(html.index(body) for body in order), status
assert "Board 1 · 4 of 5 stars · Me too: 0" in html and "Board 3 · Me too: 1" in html

# Cookies and sessions: the features, and the tables.
replace(CARGO, FEATURES_OLD, FEATURES_NEW)
MIGRATION.write_text(TABLES)
formatted("the tables")
dev.until("dev-tables", READY)
assert run("tables", "sqlite3", WORK / "playtest.db", ".tables") == 0
assert "maker" in saved("tables") and "sessions" in saved("tables")

# A password, hashed. First without the profile, which makes the tests slow.
edit(CARGO, SERDE, BCRYPT, before=True)
MAKER_FILE.write_text(MAKER_A)
edit(FEATURES_FILE, FEATURE_MODS[0], FEATURE_MODS[1])
formatted("the password")
dev.until("dev-password", READY)
edit(MAKER_FILE, IS_PASSWORD_END, MAKER_TESTS)
formatted("the password tests")
snapshot("password", "src/features/maker.rs")
dev.until("dev-password-tests", READY, UP_TO_DATE)
code, slow = cargo_test("test-slow")
assert code == 0 and "test result: ok. 10 passed" in slow
CARGO.write_text(CARGO.read_text() + PROFILE)
dev.until("dev-profile", READY, UP_TO_DATE)
code, fast = cargo_test("test-fast")
assert code == 0 and "test result: ok. 10 passed" in fast


def took(text):
    return float(re.search(r"test result: ok\. 10 passed.*finished in ([\d.]+)s", text).group(1))


assert took(slow) > 2 * took(fast), (took(slow), took(fast))

# Set the password: a short one first, then a good one.
replace(MAIN, MAIN_OLD, MAIN_NEW)
formatted("set-password")
dev.until("dev-set-password", READY)
assert run("short-password", "cargo", "run", "--", "set-password", typed="plusout\n") == 0
assert "Not saved: a password needs at least 12 bytes." in saved("short-password")
assert run("set-password", "cargo", "run", "--", "set-password", typed=PASSWORD + "\n") == 0
assert "Saved. Sign in at /sign-in." in saved("set-password")
assert run("password-hash", "sqlite3", WORK / "playtest.db", "SELECT id, password_hash FROM maker") == 0
assert re.fullmatch(r"1\|\$2b\$12\$[./A-Za-z0-9]{53}", saved("password-hash").splitlines()[0])

# Sessions.
replace(MAKER_FILE, MAKER_USE_OLD, MAKER_USE_NEW)
edit(MAKER_FILE, IS_PASSWORD_END, SESSIONS)
edit(MAKER_FILE, TESTS_USE[0], TESTS_USE[1], before=True)
edit(MAKER_FILE, TESTS_END, SESSION_TEST)
formatted("the sessions")
dev.until("dev-sessions", READY, UP_TO_DATE)
code, text = cargo_test("test-sessions")
assert code == 0 and "test result: ok. 11 passed" in text

# The sign-in page, first without the cookie layer.
SIGN_IN.write_text(SIGN_IN_PAGE + SIGN_IN_ROUTE + SIGNED_IN)
replace(APP, "mod inbox;\n", "mod inbox;\nmod sign_in;\n")
formatted("the sign-in page")
dev.until("dev-sign-in", READY)
status, html = fetch("/sign-in")
assert status == 200 and "This part of the site is for the game's maker." in html
post("sign-in-no-layer", "/sign-in", f"password={PASSWORD}")
assert saved("sign-in-no-layer").startswith("HTTP/1.1 500")
dev.until("dev-no-layer", NO_LAYER)
edit(APP, *COOKIE_USE)
edit(APP, *RUNTIME_LAYER)
formatted("the cookie layer")
snapshot("sign-in", "src/app.rs")
dev.until("dev-layer", READY)
post("wrong-password", "/sign-in", "password=plus out rocks")
assert "location: /sign-in?wrong=true" in saved("wrong-password") and "set-cookie" not in saved("wrong-password")
status, html = fetch("/sign-in?wrong=true")
assert "That isn't the password. Try again." in html
assert run("wrong-query", "curl", "-s", "-i", "http://127.0.0.1:3000/sign-in?wrong=banana") == 0
assert saved("wrong-query").startswith("HTTP/1.1 307 Temporary Redirect\nlocation: ?\n"), saved("wrong-query")
post("right-password", "/sign-in", f"password={PASSWORD}")
headers = saved("right-password")
assert "location: /inbox" in headers, headers
cookie = re.search(r"set-cookie: (__Host-session=[^;]+); (.*)", headers).group(2)
assert cookie == "HttpOnly; SameSite=Lax; Secure; Path=/; Max-Age=2592000", cookie
assert sessions() == 1
seen = shoot("x-sign-in", "/sign-in", "Sign in", 700,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", "[location.pathname, document.cookie]")
assert seen["ran"] == [True, ["/inbox", ""]], seen["ran"]
assert sessions() == 2

# Guard the inbox. The redirect first shows up as an error in the terminal.
replace(INBOX, INBOX_USES_A, INBOX_USES_B)
edit(INBOX, INBOX_TITLE, GUARD)
formatted("the guard")
snapshot("guard", "src/app/inbox.rs")
dev.until("dev-guard", READY)
assert run("curl-inbox", "curl", "-i", "http://127.0.0.1:3000/inbox") == 0
assert saved("curl-inbox").startswith("HTTP/1.1 307 Temporary Redirect\nlocation: /sign-in\n"), saved("curl-inbox")
assert "/inbox failed: redirect" in dev.until("dev-redirect-printed", "/inbox failed: redirect")
replace(APP, *NOT_FOUND_ERRORS)
replace(APP, NOT_FOUND_OLD, NOT_FOUND_NEW)
formatted("the redirect")
dev.until("dev-redirect", READY)
status, html = fetch("/inbox")  # urllib follows the redirect to the sign-in page
assert status == 200 and "This part of the site is for the game's maker." in html
time.sleep(2)
assert "failed" not in clean(dev.log.read_text())[dev.seen:]

# Sign out.
SIGN_OUT.write_text(SIGN_OUT_FILE)
replace(APP, "mod sign_in;\n", "mod sign_in;\nmod sign_out;\n")
replace(INBOX, INBOX_USES_B, INBOX_USES_C)
replace(INBOX, INBOX_HEADING_A, INBOX_HEADING_C)
formatted("sign out")
dev.until("dev-sign-out", READY)
before = sessions()
seen = shoot("x-sign-out", "/sign-in", "Sign in", 700,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", "location.pathname",
             "--run", "(() => { [...document.querySelectorAll('button')].find((b) => b.innerText.trim() === 'Sign out').click(); return true; })()",
             "--then", "Played Plus Out",
             "--run", "location.pathname",
             "--run", "(() => { location.href = '/inbox'; return true; })()",
             "--then", "This part of the site is for the game's maker.",
             "--run", "location.pathname")
assert seen["ran"] == [True, "/inbox", True, "/", True, "/sign-in"], seen["ran"]
assert sessions() == before

# The tests, and the picture.
code, text = cargo_test("test-all")
assert code == 0 and "test result: ok. 11 passed" in text
seen = shoot("10-inbox", "/sign-in", "Sign in", 700,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", "[...document.querySelectorAll('main li')].length")
assert seen["ran"] == [True, 7], seen["ran"]
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 11 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "migrations/0002_notes.sql",
             "migrations/0003_stars.sql", "migrations/0004_me_too.sql", "migrations/0005_maker.sql",
             "src/main.rs", "src/app.rs", "src/app/boards.rs", "src/app/boards/number.rs", "src/app/about.rs",
             "src/app/inbox.rs", "src/app/sign_in.rs", "src/app/sign_out.rs", "src/components.rs",
             "src/components/button.rs", "src/components/card.rs", "src/components/input.rs",
             "src/components/label.rs", "src/components/textarea.rs", "src/components/toggle.rs", "src/db.rs",
             "src/features.rs", "src/features/boards.rs", "src/features/maker.rs", "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the files back.
kept = APP.read_text(), MAKER_FILE.read_text(), SIGN_IN.read_text()
edit(APP, MENU_ANCHOR, MAKER_MENU)
replace(APP, MENU_OLD, MENU_NEW)
edit(MAKER_FILE, "/// A time as whole seconds since 1970", OLD_SESSIONS.lstrip("\n") + "\n", before=True)
edit(SIGN_IN, KEEP_SESSION_CALL, END_OLD_CALL)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
assert ">Inbox</a>" not in fetch("/")[1]
assert run("expired-session", "sqlite3", WORK / "playtest.db",
           "INSERT INTO sessions (token_hash, expires_at) VALUES (zeroblob(32), 0)") == 0
seen = shoot("x-challenge", "/sign-in", "Sign in", 700,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", "[...document.querySelectorAll('header nav a')].map((a) => [a.innerText, a.getAttribute('aria-current')])")
assert seen["ran"] == [True, [["Boards", None], ["About", None], ["Inbox", "page"]]], seen["ran"]
assert run("old-sessions", "sqlite3", WORK / "playtest.db",
           "SELECT count(*) FROM sessions WHERE expires_at <= unixepoch()") == 0
assert saved("old-sessions").splitlines()[0] == "0", saved("old-sessions")
dev.stop()
APP.write_text(kept[0])
MAKER_FILE.write_text(kept[1])
SIGN_IN.write_text(kept[2])
