"""Replays tutorial chapter 8 from the end of chapter 7, in the chapter's order.

The work folder starts as a copy of steps/07-stars-and-counters, with the
notes on board 3 that the reader has at the end of chapter 7: three from
before the stars, and one with four stars. Every snippet the chapter shows is
applied here as an edit, every command the chapter runs is run here, and its
output is saved to OUT/NN-name.txt, with the work folder's path written as
/path/to/playtest. After each stage the formatters check the files, because
every snippet the chapter shows must be formatted as the tools would.

shot.mjs drives a real Chrome: it clicks the Me too buttons, and a second
picture, from a fresh load, shows that the counts were kept.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to steps/08-me-too,
without its database file. Without it, the reader's files must equal that
folder's.

Usage: python3 -I replay_08.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/07-stars-and-counters"
STEP = REPO / "tutorial/steps/08-me-too"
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


def clicking(*notes):
    """JavaScript that clicks the Me too button of each note, by its place in the list, then reads them all."""
    return f"""(async () => {{
        for (const n of {json.dumps(list(notes))}) {{
            document.querySelectorAll('ul button')[n].click();
            await new Promise((done) => setTimeout(done, 400));
        }}
        return {BUTTONS};
    }})()"""


# Each Me too button's text, and whether it's disabled.
BUTTONS = "[...document.querySelectorAll('ul button')].map((b) => [b.innerText, b.disabled])"
# Scrolls the page to its notes, so that the picture shows them.
TO_NOTES = "window.scrollTo(0, document.querySelector('ul').getBoundingClientRect().top + window.scrollY - 24)"

# The notes on board 3 at the end of chapter 7: three from chapter 6, from
# before the stars, and one with four stars.
OLD_NOTES = [
    "Took me four tries, but the last tap felt great.",
    "I was stuck here for ages. Is there a hint for this one?",
    "The board flashing when it clears is my favourite part.",
]
STARRED_NOTE = "The last move made me laugh out loud."

# A column for the count.
MIGRATION = """-- How many players agree with a note. Every note starts with none.
ALTER TABLE notes ADD COLUMN me_too INTEGER NOT NULL DEFAULT 0;
"""
NOTES_EDITS = [
    ("""pub struct Note {
    pub body: String,
    pub stars: Option<i64>,
}""", """pub struct Note {
    pub id: i64,
    pub body: String,
    pub stars: Option<i64>,
    pub me_too: i64,
}"""),
    ('"SELECT body, stars FROM notes WHERE board = ? ORDER BY id DESC"',
     '"SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY id DESC"'),
]
AGREE_ANCHOR = "#[cfg(test)]\n"
AGREE = """/// Counts one more player who agrees with a note, and returns how many agree
/// now, or nothing if there's no such note.
pub async fn agree(db: &SqlitePool, id: i64) -> sqlx::Result<Option<i64>> {
    sqlx::query_scalar("UPDATE notes SET me_too = me_too + 1 WHERE id = ? RETURNING me_too")
        .bind(id)
        .fetch_optional(db)
        .await
}

"""
AGREE_TEST_ANCHOR = """        assert!(add(&db, 9, "Lost", 3).await.is_err());
    }
"""
AGREE_TEST = """
    #[tokio::test]
    async fn counts_who_agrees() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        let id = on_board(&db, 3).await.unwrap()[0].id;
        assert_eq!(agree(&db, id).await.unwrap(), Some(1));
        assert_eq!(agree(&db, id).await.unwrap(), Some(2));
        assert_eq!(on_board(&db, 3).await.unwrap()[0].me_too, 2);
        assert_eq!(agree(&db, id + 1).await.unwrap(), None);
    }
"""

# The router discovers procedures, and the font with them.
ROUTER_USE_OLD = """        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page, request,
"""
ROUTER_USE = """        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode, error::NotFoundError, href,
        layout, module_router, not_found, page, request,
"""
WITH_DB = "        .with(db)\n"
DISCOVER = "        .discover()\n"
FONT_LINE = "        .font(FREDOKA)\n"
FONT_USE_OLD = "    font::{Font, RouterBuilderFontExt, fontsource::fontsource_font},\n"
FONT_USE = "    font::{Font, fontsource::fontsource_font},\n"
ROUTER_FN = """    module_router!()
        .with(db)
        .discover()
        .assets(AssetBundle::load().unwrap())
        .layer(RuntimeLayer::new())
        .build()
"""

# The page: a card per note, with its button and the procedure it calls.
PAGE_EDITS = [
    ("    runtime::{Event, signal},\n", "    runtime::{Event, procedure, signal},\n"),
    ("        button::button,\n", "        button::{ButtonSize, ButtonVariant, button},\n"),
    ("        notes::{self, MAX_LEN, MAX_STARS},\n", "        notes::{self, MAX_LEN, MAX_STARS, Note},\n"),
]
LOOP_START = "                for note in &notes {\n"
LIST_END = "            </ul>\n"
LOOP = """                for note in notes {
                    <li>note_card(note: note)</li>
                }
"""
KEYED_LOOP = """                #[key(note.id)]
                for note in notes {
"""
FORM_DOC = "/// The form that adds a note to a board.\n"
NOTE_CARD = """/// One note, with its stars and a button for players who agree.
#[component]
async fn note_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let count = signal(cx, || note.me_too);
    Ok(view! {
        card(
            card_content(
                if let Some(stars) = note.stars {
                    <p
                        class="text-primary"
                        role="img"
                        aria-label=(format!("{stars} of 5 stars"))
                    >
                        for n in 1..=MAX_STARS {
                            if n <= stars {
                                "★"
                            } else {
                                "☆"
                            }
                        }
                    </p>
                }
                <p>(&note.body)</p>
                button(
                    variant: ButtonVariant::Outline,
                    size: ButtonSize::Sm,
                    attrs: attributes! {
                        type="button"
                        class="mt-3"
                        @click=$(async |_e: Event| {
                            let total = me_too(id).await;
                            count.set(total);
                        })
                    },
                    "Me too: "
                    $(count.get())
                )
            )
        )
    })
}

/// Counts one more player who agrees with a note, and returns how many agree now.
#[procedure]
async fn me_too(cx: &Cx, id: i64) -> Result<i64> {
    Ok(notes::agree(db(cx), id).await?.ok_or_not_found()?)
}

"""

# Make it yours.
COUNT_SIGNAL = "    let count = signal(cx, || note.me_too);\n"
AGREED_SIGNAL = "    let agreed = signal(cx, || false);\n"
CLICK_START = "                        @click=$(async |_e: Event| {\n"
AGREED_SET = "                            agreed.set(true);\n"
CLICK_ATTR = "                        class=\"mt-3\"\n"
DISABLED_ATTR = "                        :disabled=$(agreed.get())\n"
LABEL_OLD = """                    "Me too: "
                    $(count.get())
"""
LABEL = """                    "Me too"
                    <span :hidden=$(count.get() == 0_i64)>$(count.get())</span>
"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 7 ends, with the reader's notes on board 3. The copy
# must be a Git repository, as the reader's folder is, or the dev server reads
# this repository's .gitignore, which leaves out target/, where the copy sits.
# The copy gets new timestamps: the build folder is shared with earlier runs
# from other folders, and with the old timestamps Cargo would keep a binary
# that looks for its assets in one of those. The notes from before the stars
# can't be sent any more, so they go straight into the database.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 7")
dev = Dev()
dev.until("dev-start", READY)
values = ", ".join(f"(3, '{note}')" for note in OLD_NOTES)
assert run("setup-old-notes", "sqlite3", WORK / "playtest.db", f"INSERT INTO notes (board, body) VALUES {values}") == 0
post("starred-note", "/boards/3", f"body={STARRED_NOTE}", "stars=4")
assert saved("starred-note").startswith("\n303")

# A column for the count.
(WORK / "migrations/0004_me_too.sql").write_text(MIGRATION)
dev.until("dev-migration", READY)
run("me-too-column", "sqlite3", WORK / "playtest.db", "SELECT me_too, body FROM notes")
assert saved("me-too-column").startswith("0|" + OLD_NOTES[0])

# Count one more, in the notes module, with a test.
for old, new in NOTES_EDITS:
    replace(NOTES_FILE, old, new)
edit(NOTES_FILE, AGREE_ANCHOR, AGREE, before=True)
edit(NOTES_FILE, AGREE_TEST_ANCHOR, AGREE_TEST)
formatted("the notes")
dev.until("dev-notes", READY)
code, text = cargo_test("test-agree")
assert code == 0 and "test result: ok. 6 passed" in text

# The router discovers procedures. With the font registered as well, the
# site stops as it starts; without it, it runs.
replace(APP, ROUTER_USE_OLD, ROUTER_USE)
edit(APP, WITH_DB, DISCOVER)
formatted("discover with the font")
twice = dev.until("dev-font-twice", "application exited")
assert "duplicate route registered for `GET /_topcoat/fonts/Fredoka-" in twice
replace(APP, FONT_LINE, "")
replace(APP, FONT_USE_OLD, FONT_USE)
assert ROUTER_FN in APP.read_text()
formatted("discover")
dev.until("dev-discover", READY)
assert "Fredoka" in fetch("/boards/3")[1]

# A card per note, with a button, first without a key on the loop.
for old, new in PAGE_EDITS:
    replace(BOARD_FILE, old, new)
text = BOARD_FILE.read_text()
start, end = text.index(LOOP_START), text.index(LIST_END)
BOARD_FILE.write_text(text[:start] + LOOP + text[end:])
edit(BOARD_FILE, FORM_DOC, NOTE_CARD, before=True)
formatted("the cards")
dev.until("dev-cards", READY)
status, body = fetch("/boards/3")
assert status == 500 and body == "internal server error", (status, body)
panic = dev.until("dev-no-key", "its own identity")
assert "ambiguous identity: `for` loop at src/app/boards/number.rs:" in panic

# The key gives each card its own identity.
replace(BOARD_FILE, LOOP_START.replace("&notes", "notes"), KEYED_LOOP)
formatted("the key")
dev.until("dev-key", READY)
seen = shoot("x-clicks", "/boards/3", "Me too", 560,
             "--run", BUTTONS,
             "--run", clicking(0, 0, 2))
assert seen["ran"] == [[["Me too: 0", False]] * 4,
                       [["Me too: 2", False], ["Me too: 0", False], ["Me too: 1", False], ["Me too: 0", False]]], seen["ran"]
seen = shoot("08-board", "/boards/3", "Me too: 2", 560, "--run", BUTTONS, "--run", TO_NOTES)
assert seen["ran"][0] == [["Me too: 2", False], ["Me too: 0", False], ["Me too: 1", False], ["Me too: 0", False]]
run("counts", "sqlite3", WORK / "playtest.db", "SELECT me_too, body FROM notes")
assert f"2|{STARRED_NOTE}" in saved("counts") and f"1|{OLD_NOTES[1]}" in saved("counts")
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")
code, text = cargo_test("tidy-test")
assert code == 0 and "test result: ok. 6 passed" in text

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git", "playtest.db*"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "migrations/0001_boards.sql", "migrations/0002_notes.sql",
             "migrations/0003_stars.sql", "migrations/0004_me_too.sql", "src/main.rs", "src/app.rs",
             "src/app/boards.rs", "src/app/boards/number.rs", "src/app/about.rs", "src/components.rs",
             "src/components/button.rs", "src/components/card.rs", "src/components/label.rs",
             "src/components/textarea.rs", "src/db.rs", "src/features.rs", "src/features/boards.rs",
             "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the page back.
kept = BOARD_FILE.read_text()
edit(BOARD_FILE, COUNT_SIGNAL, AGREED_SIGNAL)
edit(BOARD_FILE, CLICK_ATTR, DISABLED_ATTR)
edit(BOARD_FILE, CLICK_START, AGREED_SET)
replace(BOARD_FILE, LABEL_OLD, LABEL)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
seen = shoot("x-challenge-once", "/boards/3", "Me too", 560,
             "--run", BUTTONS,
             "--run", clicking(1, 1),
             "--run", TO_NOTES)
assert seen["ran"][:2] == [[["Me too\n2", False], ["Me too", False], ["Me too\n1", False], ["Me too", False]],
                           [["Me too\n2", False], ["Me too\n1", True], ["Me too\n1", False], ["Me too", False]]], seen["ran"]
dev.stop()
BOARD_FILE.write_text(kept)
