"""Replays tutorial chapter 5 from the end of chapter 4, in the chapter's order.

The work folder starts as a copy of steps/04-a-database. Every snippet the
chapter shows is applied here as an edit, every command the chapter runs is
run here, and its output is saved to OUT/NN-name.txt, with the work folder's
path written as /path/to/playtest. After each stage the formatters check the
files, because every snippet the chapter shows must be formatted as the tools
would.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/05-one-page-per-board, without its database file. Without it, the
reader's files must equal that folder's.

Usage: python3 -I replay_05.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/04-a-database"
STEP = REPO / "tutorial/steps/05-one-page-per-board"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, MAIN = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "src/main.rs"
BOARDS, FEATURES_FILE = WORK / "src/app/boards.rs", WORK / "src/features.rs"
FEATURE_FILE, BOARD_FILE = WORK / "src/features/boards.rs", WORK / "src/app/boards/number.rs"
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




def status(path):
    """The status code a page answers with."""
    return fetch(path)[0]


# Find one board.
ALL_END = """        .fetch_all(db)
        .await
}
"""
FIND = """
/// The board with this number, if there is one.
pub async fn find(db: &SqlitePool, number: i64) -> sqlx::Result<Option<Board>> {
    sqlx::query_as("SELECT number, tier FROM boards WHERE number = ?")
        .bind(number)
        .fetch_optional(db)
        .await
}
"""
FIRST_TEST_END = """        assert_eq!(numbers, [1, 2, 3, 4, 5]);
    }
"""
FIND_TEST = """
    #[tokio::test]
    async fn finds_a_board_by_its_number() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let board = find(&db, 3).await.unwrap().unwrap();
        assert_eq!(board.number, 3);
        assert!(find(&db, 9).await.unwrap().is_none());
    }
"""

# A page with a parameter.
BOARD_PAGE = """//! The page of one board, such as /boards/3 for board 3.

use topcoat::{
    Result,
    context::{Cx, memoize},
    metadata::Metadata,
    router::{error::RouterErrorExt, module_param, page},
    view::{View, view},
};

use crate::{
    db::db,
    features::boards::{self, Board},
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
    Ok(view! {
        <h1>
            "Board "
            (board.number)
        </h1>
        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
        <p>"No notes yet."</p>
    })
}
"""
METADATA_FIRST = """/// The page's title, with the board's number in it.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let board = board(cx).await?;
    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
}
"""
METADATA = """/// The page's title, with the board's number in it. Without a board, the
/// layout's title stays, and the page itself reports the error.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let Ok(board) = board(cx).await else {
        return Ok(Metadata::new());
    };
    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
}
"""
MOD_NUMBER = "mod number;\n\n"
BOARDS_USE_OLD = "    router::page,\n"
BOARDS_USE = "    router::{href, page},\n"
TITLE_OLD = """                            card_title(
                                "Board "
                                (board.number)
                            )
"""
TITLE = """                            card_title(
                                <a
                                    href=(href!(number::page, number: board.number))
                                    class="hover:text-primary"
                                >
                                    "Board "
                                    (board.number)
                                </a>
                            )
"""
HOME_LINE_OLD = """        <p>"A page for every board is coming soon."</p>
"""
HOME_LINE = """        <p>"Every board has a page of its own, where its notes will go."</p>
"""

# Read once.
BOARD_FN_START = """async fn board(cx: &Cx) -> Result<Board> {
"""
PRINT = """    eprintln!("  reading board {}", number(cx)?);
"""
MEMOIZE = "#[memoize(as_ref)]\n"
PRINTED = """async fn board(cx: &Cx) -> Result<Board> {
    eprintln!("  reading board {}", number(cx)?);
"""

# Make it yours.
TITLE_TIER_OLD = """    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
"""
TITLE_TIER = """    Ok(Metadata::new().title(format!(
        "Board {} ({}) | Plus Out playtest",
        board.number, board.tier
    )))
"""
NOTES_LINE = """        <p>"No notes yet."</p>
"""
NEXT = """        if let Some(next) = boards::find(db(cx), board.number + 1).await? {
            <a href=(href!(page, number: next.number)) class="text-primary">
                "Next: board "
                (next.number)
            </a>
        }
"""
BOARD_USE_OLD = "    router::{error::RouterErrorExt, module_param, page},\n"
BOARD_USE = "    router::{error::RouterErrorExt, href, module_param, page},\n"

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 4 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits. The copy gets new
# timestamps: the build folder is shared with earlier runs from other
# folders, and with the old timestamps Cargo would keep a binary that looks
# for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 4")
dev = Dev()
dev.until("dev-start", READY)

# Find one board, and test it.
edit(FEATURE_FILE, ALL_END, FIND)
edit(FEATURE_FILE, FIRST_TEST_END, FIND_TEST)
formatted("find")
dev.until("dev-find", READY)
code, text = cargo_test("test-find")
assert code == 0 and "test result: ok. 2 passed" in text

# A page with a parameter, and links to it.
(WORK / "src/app/boards").mkdir()
BOARD_FILE.write_text(BOARD_PAGE.replace(METADATA, METADATA_FIRST))
snapshot("board-page", "src/app/boards/number.rs")
edit(BOARDS, "use topcoat::{\n", MOD_NUMBER, before=True)
replace(BOARDS, BOARDS_USE_OLD, BOARDS_USE)
replace(BOARDS, TITLE_OLD, TITLE)
replace(APP, HOME_LINE_OLD, HOME_LINE)
formatted("the board page")
assert "build failed" not in dev.until("dev-board", READY)
html = fetch("/boards/3")[1]
assert "<title>Board 3 | Plus Out playtest</title>" in html
assert '<a href="/boards/3" class="hover:text-primary">' in fetch("/boards")[1]
shoot("05-board", "/boards/3", "No notes yet.", 300)

# Addresses without a board: the router's bare 404, because the title fails
# in the <head>, outside the error boundary. Then the title falls back.
for path in ["/boards/9", "/boards/three"]:
    run(f"curl{path.replace('/', '-')}", "curl", "-s", "-w", "\n%{http_code}\n", f"http://127.0.0.1:3000{path}")
    assert fetch(path) == (404, "not found")
replace(BOARD_FILE, METADATA_FIRST, METADATA)
formatted("the title's fallback")
assert BOARD_FILE.read_text() == BOARD_PAGE
dev.until("dev-fallback", READY)
for path in ["/boards/9", "/boards/three"]:
    run(f"fallback{path.replace('/', '-')}", "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}\n",
        f"http://127.0.0.1:3000{path}")
    assert status(path) == 404 and "Page not found" in fetch(path)[1]
assert "<title>Board 3 | Plus Out playtest</title>" in fetch("/boards/3")[1]

# Read once: print each read, then take memoize away and count again.
edit(BOARD_FILE, BOARD_FN_START, PRINT)
assert PRINTED in BOARD_FILE.read_text()
dev.until("dev-print", READY)
assert status("/boards/3") == 200
dev.until("dev-read-once", "reading board 3")
time.sleep(1)
assert clean(dev.log.read_text()).count("reading board 3") == 1
replace(BOARD_FILE, MEMOIZE, "")
dev.until("dev-no-memoize", READY)
assert status("/boards/3") == 200
time.sleep(1)
log = clean(dev.log.read_text())
save("dev-read-twice", log[dev.seen:])
dev.seen = len(log)
assert log.count("reading board 3") == 3, "the chapter says it reads twice without memoize"
edit(BOARD_FILE, BOARD_FN_START, MEMOIZE, before=True)
replace(BOARD_FILE, PRINT, "")
assert BOARD_FILE.read_text() == BOARD_PAGE
dev.until("dev-back", READY)
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 2 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "src/main.rs", "src/app.rs",
             "src/app/boards.rs", "src/app/boards/number.rs", "src/app/about.rs", "src/components.rs",
             "src/components/button.rs", "src/components/card.rs", "src/db.rs", "src/features.rs",
             "src/features/boards.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the file back.
kept = BOARD_FILE.read_text()
replace(BOARD_FILE, TITLE_TIER_OLD, TITLE_TIER)
edit(BOARD_FILE, NOTES_LINE, NEXT)
replace(BOARD_FILE, BOARD_USE_OLD, BOARD_USE)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
html = fetch("/boards/3")[1]
assert "<title>Board 3 (TIDE) | Plus Out playtest</title>" in html and 'href="/boards/4"' in html
assert "Next: board" not in fetch("/boards/5")[1]
shoot("x-challenge-next", "/boards/3", "Next: board 4", 340)
dev.stop()
BOARD_FILE.write_text(kept)
