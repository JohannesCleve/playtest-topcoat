"""Replays tutorial chapter 12 from the end of chapter 11, in the chapter's order.

The work folder starts as a copy of steps/11-triage. The reader's notes stay
in their SQLite file, because the site moves to a new, empty database: a
Postgres server that the replay starts for itself with initdb, on its own
port, so a server the machine already runs is left alone. PGHOST and PGPORT
point createdb, psql and sqlx at it, and the reader's address,
postgres://localhost/playtest, works unchanged. Every snippet the chapter
shows is applied here as an edit, every command it runs is run here, and its
output is saved to OUT/NN-name.txt, with the work folder's path written as
/path/to/playtest. After each stage the formatters check the files.

The replay saves the test failure that Postgres's stricter types cause, then
fixes it. It builds the release binary with `topcoat asset bundle`, runs it
as a host would, bound to `::` on port 8080, and checks every asset the page
asks for and the answer over IPv6. Laravel Cloud itself isn't replayed: it
needs an account, so the chapter's last part follows Laravel Cloud's own
documentation.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, Postgres 5434 and the release build 8080.

With --write-step, the reader's finished project is copied to
steps/12-ship-it, without .env and the asset bundle. Without it, the reader's
files must equal that folder's.

Usage: python3 -I replay_12.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/11-triage"
STEP = REPO / "tutorial/steps/12-ship-it"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
FEATURES_FILE, NOTES_FILE = WORK / "src/features.rs", WORK / "src/features/notes.rs"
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
    """Takes a picture of a page, a path on the dev server or a whole address, after the actions, and returns what the page showed."""
    url = path if path.startswith("http") else f"http://127.0.0.1:3000{path}"
    command = ["node", SHOT, url, OUT / f"{name}.png", "--height", str(height),
               "--wait", wait, *actions]
    done = subprocess.run(command, capture_output=True, text=True, env=ENV, timeout=180)
    assert done.returncode == 0, done.stderr
    save(name, done.stdout)
    return json.loads(done.stdout)





# A Postgres server of the replay's own, so the reader's commands run as
# written while the machine's own server, if any, is left alone.
PG_PORT = 5434
ENV.update(PGHOST="localhost", PGPORT=str(PG_PORT))
ENV.pop("DATABASE_URL", None)
RELEASE_PORT = 8080

# The first note the site keeps in Postgres.
FIRST = "Board 3 is my favourite so far. The last tap is so satisfying."
PASSWORD = "four tries and a laugh"
DB_FILE, MIGRATIONS = WORK / "src/db.rs", WORK / "migrations"
BOARDS_FILE, MAKER_FILE = WORK / "src/features/boards.rs", WORK / "src/features/maker.rs"
INBOX, GITIGNORE, DOTENV_FILE = WORK / "src/app/inbox.rs", WORK / ".gitignore", WORK / ".env"

# The database's address.
DOTENV = "DATABASE_URL=postgres://localhost/playtest\n"
GITIGNORE_ENV = ("/playtest.db*\n", "/.env\n")
GITIGNORE_ASSETS = ("/.env\n", "/.env\n/assets\n")
CARGO_EDITS = [
    ('bcrypt = "0.19.3"\n', 'bcrypt = "0.19.3"\ndotenvy = "0.15.7"\n'),
    ('sqlx = { version = "0.9.1", default-features = false, features = ["macros", "migrate", "runtime-tokio", "sqlite"] }',
     'sqlx = { version = "0.9.1", default-features = false, features = ["macros", "migrate", "postgres", "runtime-tokio", "tls-rustls"] }'),
]

# The migrations, in Postgres's words.
MIGRATION_EDITS = {
    "0001_boards.sql": [("    number INTEGER PRIMARY KEY,", "    number BIGINT PRIMARY KEY,")],
    "0002_notes.sql": [
        ("-- The notes that players leave on the boards.\n",
         "-- The notes that players leave on the boards. The database numbers them.\n"),
        ("    id INTEGER PRIMARY KEY,", "    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"),
        ("    board INTEGER NOT NULL REFERENCES boards (number),", "    board BIGINT NOT NULL REFERENCES boards (number),"),
    ],
    "0003_stars.sql": [("ALTER TABLE notes ADD COLUMN stars INTEGER;", "ALTER TABLE notes ADD COLUMN stars BIGINT;")],
    "0004_me_too.sql": [("ALTER TABLE notes ADD COLUMN me_too INTEGER NOT NULL DEFAULT 0;",
                         "ALTER TABLE notes ADD COLUMN me_too BIGINT NOT NULL DEFAULT 0;")],
    "0005_maker.sql": [
        ("    id INTEGER PRIMARY KEY CHECK (id = 1),", "    id BIGINT PRIMARY KEY CHECK (id = 1),"),
        ("    token_hash BLOB PRIMARY KEY,", "    token_hash BYTEA PRIMARY KEY,"),
        ("    expires_at INTEGER NOT NULL", "    expires_at BIGINT NOT NULL"),
    ],
}

# The pool and the connection.
MAIN_CONNECT = ('    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();\n',
                """    let url = dotenvy::var("DATABASE_URL")
        .expect("DATABASE_URL is set neither in the environment nor in .env");
    let db = db::connect(&url).await.unwrap();
""")
POOL_FILES = [DB_FILE, MAIN, APP, BOARDS_FILE, NOTES_FILE, MAKER_FILE]

# Numbered placeholders.
PLACEHOLDERS = {
    BOARDS_FILE: [('WHERE number = ?")', 'WHERE number = $1")')],
    NOTES_FILE: [
        ("WHERE board = ? AND lower(body) LIKE lower(?) ESCAPE", "WHERE board = $1 AND lower(body) LIKE lower($2) ESCAPE"),
        ('VALUES (?, ?, ?)")', 'VALUES ($1, $2, $3)")'),
        ('WHERE id = ? RETURNING me_too")', 'WHERE id = $1 RETURNING me_too")'),
        ('"UPDATE notes SET status = ? WHERE id = ?"', '"UPDATE notes SET status = $1 WHERE id = $2"'),
    ],
    MAKER_FILE: [
        ("VALUES (1, ?) \\", "VALUES (1, $1) \\"),
        ('VALUES (?, ?)")', 'VALUES ($1, $2)")'),
        ('WHERE token_hash = ? AND expires_at > ?")', 'WHERE token_hash = $1 AND expires_at > $2")'),
        ('"DELETE FROM sessions WHERE token_hash = ?"', '"DELETE FROM sessions WHERE token_hash = $1"'),
    ],
}

# The tests, one database each.
TEST_OLD = """    #[tokio::test]
    async fn knows_the_password() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
"""
TEST_NEW = """    #[sqlx::test]
    async fn knows_the_password(db: PgPool) {
"""
TEST_PATTERN = (r'    #\[tokio::test\]\n    async fn (\w+)\(\) \{\n'
                r'        let db = crate::db::connect\("sqlite::memory:"\)\.await\.unwrap\(\);\n')
TEST_REPLACEMENT = r"    #[sqlx::test]\n    async fn \1(db: PgPool) {\n"
TEST_FAILED = "mismatched types; Rust type `i64` (as SQL type `INT8`) is not compatible with SQL type `INT4`"
HAS_SESSION_OLD = """    let found: Option<i64> =
        sqlx::query_scalar("SELECT 1 FROM sessions WHERE token_hash = $1 AND expires_at > $2")
            .bind(&hash[..])
            .bind(seconds(SystemTime::now()))
            .fetch_optional(db)
            .await?;
    Ok(found.is_some())
"""
HAS_SESSION_NEW = """    sqlx::query_scalar(
        "SELECT EXISTS (SELECT 1 FROM sessions WHERE token_hash = $1 AND expires_at > $2)",
    )
    .bind(&hash[..])
    .bind(seconds(SystemTime::now()))
    .fetch_one(db)
    .await
"""

# A build for the internet.
ASSETS_CALL = ("        .assets(AssetBundle::load().unwrap())\n", "        .assets(assets())\n")
ASSETS_FN = """/// The site's assets: the bundle beside the program, where `topcoat dev` puts it,
/// or else the `assets` folder that a release build is bundled into.
fn assets() -> AssetBundle {
    AssetBundle::load()
        .or_else(|_| AssetBundle::load_dir("assets"))
        .expect("no asset bundle beside the program or in ./assets")
}

"""
# What Laravel Cloud runs instead of `cargo build --release`.
# The CLI goes outside the project, because Tailwind would read its binary
# for class names and put the whole of Topcoat UI in the stylesheet.
CLOUD_BUILD = ("cargo install topcoat-cli --version 0.12.1 --locked --root /tmp/topcoat && "
               "/tmp/topcoat/bin/topcoat asset bundle --release --out assets")

# Make it yours.
MOD_UP = ("mod sign_out;\n", "mod sign_out;\nmod up;\n")
UP = """//! The address that says whether the site is up.

use topcoat::{Result, context::Cx, router::route};

use crate::db::db;

/// Answers `ok` while the site can reach its database, and 500 when it can't.
#[route(GET)]
pub async fn up(cx: &Cx) -> Result<&'static str> {
    sqlx::query("SELECT 1").execute(db(cx)).await?;
    Ok("ok")
}
"""
COUNT_OPEN = """/// How many notes are still open.
pub async fn count_open(db: &PgPool) -> sqlx::Result<i64> {
    sqlx::query_scalar("SELECT count(*) FROM notes WHERE status = 'open'")
        .fetch_one(db)
        .await
}

"""
OPEN_LINE = ("    let notes = notes::newest(db(cx)).await?;\n",
             "    let notes = notes::newest(db(cx)).await?;\n    let open = notes::count_open(db(cx)).await?;\n")
HEADING = ('            <h1>"Inbox"</h1>\n', """            <h1>
                "Inbox · "
                (open)
                " open"
            </h1>
""")
HEADING_TEXT = "document.querySelector('main h1').innerText"


def signing_in(password):
    """JavaScript that sends the sign-in form with a password."""
    return f"""(() => {{
        document.querySelector('input[name=password]').value = {json.dumps(password)};
        document.querySelector('main form').requestSubmit();
        return true;
    }})()"""


def postgres():
    """Starts the replay's own Postgres server, with no data yet, and stops it when the replay ends."""
    assert free(PG_PORT), f"port {PG_PORT} is taken"
    data = OUT / "postgres"
    subprocess.run(["initdb", "-D", data, "--auth=trust", "-E", "UTF8", "--locale=C"],
                   check=True, capture_output=True)
    # Postgres stops at startup on macOS unless LC_ALL names a locale.
    subprocess.run(["pg_ctl", "-D", data, "-l", OUT / "postgres.log", "-w", "start",
                    "-o", f"-p {PG_PORT} -k '' -c listen_addresses=localhost"],
                   check=True, capture_output=True, env=dict(os.environ, LC_ALL="C"))
    atexit.register(lambda: subprocess.run(["pg_ctl", "-D", data, "-m", "fast", "-w", "stop"], capture_output=True))


class Release:
    """The release build, run as a host runs it: bound to every address, IPv6 included."""

    def __init__(self):
        assert free(RELEASE_PORT), f"port {RELEASE_PORT} is taken"
        self.log = OUT / "release.log"
        env = dict(ENV, HOST="::", PORT=str(RELEASE_PORT))
        self.process = subprocess.Popen([WORK / "target/release/playtest"], cwd=WORK, env=env,
                                        stdout=self.log.open("w"), stderr=subprocess.STDOUT)
        atexit.register(self.stop)
        end = time.monotonic() + 60
        while free(RELEASE_PORT):
            assert self.process.poll() is None, f"the release build stopped, see {self.log}"
            assert time.monotonic() < end, "the release build never listened"
            time.sleep(0.2)

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=20)


# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 11 ends, with a Git repository and fresh timestamps, as
# in every replay. The reader's SQLite file stays behind: Postgres starts empty.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 11")
postgres()

# A database for the site.
assert run("createdb", "createdb", "playtest") == 0
DOTENV_FILE.write_text(DOTENV)
replace(GITIGNORE, *GITIGNORE_ENV)
for old, new in CARGO_EDITS:
    replace(CARGO, old, new)
for name, edits in MIGRATION_EDITS.items():
    for old, new in edits:
        replace(MIGRATIONS / name, old, new)
snapshot("migrations", *(f"migrations/{name}" for name in MIGRATION_EDITS))

# PgPool everywhere, and numbered placeholders.
for path in POOL_FILES:
    text = path.read_text()
    assert "SqlitePool" in text, path
    path.write_text(text.replace("SqlitePool", "PgPool"))
replace(MAIN, *MAIN_CONNECT)
for path, edits in PLACEHOLDERS.items():
    for old, new in edits:
        replace(path, old, new)

# The tests, on a fresh database each.
assert TEST_OLD in MAKER_FILE.read_text()
for path in (BOARDS_FILE, NOTES_FILE, MAKER_FILE):
    text = re.sub(TEST_PATTERN, TEST_REPLACEMENT, path.read_text())
    assert "sqlite" not in text, path
    path.write_text(text)
assert TEST_NEW in MAKER_FILE.read_text() and HAS_SESSION_OLD in MAKER_FILE.read_text()
formatted("postgres")
snapshot("postgres", "src/features/maker.rs", "src/features/notes.rs", "src/features/boards.rs")

dev = Dev()
dev.until("dev-start", READY)
assert run("boards", "psql", "playtest", "-c", "SELECT number, tier FROM boards") == 0
assert "(5 rows)" in saved("boards"), saved("boards")

code, text = cargo_test("test-int4")
assert code != 0 and TEST_FAILED in text and "test result: FAILED. 12 passed; 1 failed" in text, text
replace(MAKER_FILE, HAS_SESSION_OLD, HAS_SESSION_NEW)
formatted("exists")
dev.until("dev-exists", READY)
code, text = cargo_test("test-exists")
assert code == 0 and "test result: ok. 13 passed" in text, text
assert subprocess.run(["psql", "-d", "postgres", "-Atc",
                       "SELECT count(*) FROM pg_database WHERE datname LIKE '_sqlx_test%'"],
                      capture_output=True, text=True, env=ENV).stdout.strip() == "0"

# The maker's password, and the first note, in the new database.
assert run("set-password", "cargo", "run", "--", "set-password", typed=PASSWORD + "\n") == 0
assert "Saved. Sign in at /sign-in." in saved("set-password")
post("first-note", "/boards/3", f"body={FIRST}", "stars=5")
assert saved("first-note").startswith("HTTP/1.1 303")
assert run("notes", "psql", "playtest", "-c", "SELECT id, board, stars, status FROM notes") == 0
assert "(1 row)" in saved("notes"), saved("notes")
dev.stop()

# A build for the internet.
replace(APP, *ASSETS_CALL)
edit(APP, "not_found!();\n", ASSETS_FN, before=True)
replace(GITIGNORE, *GITIGNORE_ASSETS)
formatted("the assets")
snapshot("assets", "src/app.rs")
passes("clippy-assets", "cargo", "clippy")
assert run("bundle", "topcoat", "asset", "bundle", "--release", "--out", "assets") == 0
assert "bundled assets into assets" in saved("bundle"), saved("bundle")
assert run("ls-assets", "ls", "assets") == 0
assert "manifest.toml" in saved("ls-assets")
release = Release()
assert run("curl-release", "curl", "-s", "-i", f"http://localhost:{RELEASE_PORT}/boards/3") == 0
page = saved("curl-release")
assert page.startswith("HTTP/1.1 200 OK"), page
for asset in sorted(set(re.findall(r'/_topcoat/assets/[^"]+', page))):
    with urllib.request.urlopen(f"http://127.0.0.1:{RELEASE_PORT}{asset}", timeout=5) as response:
        assert response.status == 200, asset
with urllib.request.urlopen(f"http://[::1]:{RELEASE_PORT}/", timeout=5) as response:
    assert response.status == 200
seen = shoot("12-release", f"http://localhost:{RELEASE_PORT}/boards/3", "Most agreed", 700,
             "--run", "document.documentElement.scrollHeight")
assert FIRST in seen["text"], seen
release.stop()
assert (OUT / "release.log").read_text() == "", (OUT / "release.log").read_text()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 13 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", ".env", "assets"), symlinks=True)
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
assert not (STEP / ".env").exists() and not (STEP / "assets").exists()

# Make it yours, both answers, then put the files back.
kept = APP.read_text(), NOTES_FILE.read_text(), INBOX.read_text()
replace(APP, *MOD_UP)
(WORK / "src/app/up.rs").write_text(UP)
edit(NOTES_FILE, "/// Gives a note a new status", COUNT_OPEN, before=True)
replace(INBOX, *OPEN_LINE)
replace(INBOX, *HEADING)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
assert run("curl-up", "curl", "-s", "-i", "http://127.0.0.1:3000/up") == 0
assert saved("curl-up").startswith("HTTP/1.1 200 OK") and "\nok\n" in saved("curl-up"), saved("curl-up")
seen = shoot("x-challenge", "/sign-in", "Sign in", 900,
             "--run", signing_in(PASSWORD),
             "--then", "Inbox",
             "--run", HEADING_TEXT)
assert seen["ran"][-1] == "Inbox · 1 open", seen["ran"]
dev.stop()
(WORK / "src/app/up.rs").unlink()
APP.write_text(kept[0])
NOTES_FILE.write_text(kept[1])
INBOX.write_text(kept[2])
