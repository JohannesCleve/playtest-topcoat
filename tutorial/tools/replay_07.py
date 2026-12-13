"""Replays tutorial chapter 7 from the end of chapter 6, in the chapter's order.

The work folder starts as a copy of steps/06-leave-a-note, and the replay
leaves the three notes on board 3 that chapter 6 had the reader leave. Every
snippet the chapter shows is applied here as an edit, every command the
chapter runs is run here, and its output is saved to OUT/NN-name.txt, with the
work folder's path written as /path/to/playtest. After each stage the
formatters check the files, because every snippet the chapter shows must be
formatted as the tools would.

The page now reacts in the browser, so shot.mjs drives a real Chrome: it picks
stars, types into the note's box and sends the form, and the replay checks
what the form showed at each step.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/07-stars-and-counters, without its database file. Without it, the
reader's files must equal that folder's.

Usage: python3 -I replay_07.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/06-leave-a-note"
STEP = REPO / "tutorial/steps/07-stars-and-counters"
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


def typing(text):
    """JavaScript that types into the note's box as a player would, then reads the form."""
    return f"""(async () => {{
        const box = document.querySelector('textarea');
        box.value = {json.dumps(text)};
        box.dispatchEvent(new Event('input', {{ bubbles: true }}));
        await new Promise((done) => setTimeout(done, 200));
        return {FORM_STATE};
    }})()"""


def picking(stars):
    """JavaScript that clicks a star, then reads the form."""
    return f"""(async () => {{
        document.querySelector('[aria-label="{stars} stars"]').click();
        await new Promise((done) => setTimeout(done, 200));
        return {FORM_STATE};
    }})()"""


# What the form shows: whether its button is disabled, the stars it will send,
# whether the counter is over, and the counter's text.
FORM_STATE = """[
    document.querySelector('button[type=submit]').disabled,
    document.querySelector('input[name=stars]')?.value ?? null,
    document.querySelector('form p').hasAttribute('data-over'),
    document.querySelector('form p').innerText,
]"""

# The notes that chapter 6 left on board 3.
OLD_NOTES = [
    "Took me four tries, but the last tap felt great.",
    "I was stuck here for ages. Is there a hint for this one?",
    "The board flashing when it clears is my favourite part.",
]
NEW_NOTE = "The last move made me laugh out loud."
TYPED_NOTE = "Déjà vu! It felt like board 1, but harder."

# The runtime: the feature, its layer and its script.
FEATURES_OLD = '"metadata", "router", "serve"'
FEATURES = '"metadata", "router", "runtime", "serve"'
TOPCOAT_LINE = ('topcoat = { version = "0.12.1", default-features = false, features = ["asset", "discover", '
                '"font-fontsource", "metadata", "router", "runtime", "serve", "tailwind", "ui", "view"] }\n')
APP_USE_OLD = "    tailwind,\n    view::{View, component, error_boundary, view},\n"
APP_USE = "    runtime::RuntimeLayer,\n    tailwind,\n    view::{View, component, error_boundary, view},\n"
APP_LAYER_OLD = """        .assets(AssetBundle::load().unwrap())
        .build()
"""
APP_LAYER = """        .assets(AssetBundle::load().unwrap())
        .layer(RuntimeLayer::new())
        .build()
"""
APP_SCRIPT_OLD = """                topcoat::font::link(font: FREDOKA)
                topcoat::dev::script()
"""
APP_SCRIPT = """                topcoat::font::link(font: FREDOKA)
                topcoat::runtime::script()
                topcoat::dev::script()
"""

# The counter.
PAGE_VIEW_USE_OLD = "    view::{View, attributes, component, element_id, view},\n"
PAGE_VIEW_USE = "    runtime::{Event, signal},\n    view::{View, attributes, component, element_id, view},\n"
PAGE_NOTES_USE_OLD = "        notes,\n    },\n};\n"
PAGE_NOTES_USE = "        notes::{self, MAX_LEN},\n    },\n};\n"
FORM_OLD_START = "/// The form that adds a note to a board.\n"
FORM_OLD_END = "/// The fields of the note form.\n"
FORM = """/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    let text = signal(cx, String::new);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                    @input=$(|e: Event| text.set(e.target.value))
                }
            )
            <p
                class="text-sm text-muted-foreground data-over:text-destructive"
                :data-over=$(text.get().len() > MAX_LEN)
            >
                $(text.get().len())
                " of 500 bytes"
            </p>
            button(
                attrs: attributes! {
                    type="submit"
                    :disabled=$({
                        let text = text.get();
                        if text.len() > MAX_LEN { true } else { text.trim().is_empty() }
                    })
                },
                "Leave the note"
            )
        </form>
    })
}

"""
COUNT_LEN = "                $(text.get().len())\n"
COUNT_CHARS = "                $(text.get().chars().count())\n"

# The stars.
MIGRATION = """-- How much a player enjoyed the board, from 1 to 5 stars. Notes from before
-- the stars have none.
ALTER TABLE notes ADD COLUMN stars INTEGER;
"""
NOTES_EDITS = [
    ("""/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;
""", """/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;

/// The most stars a note can give its board.
pub const MAX_STARS: i64 = 5;
"""),
    ("""pub struct Note {
    pub body: String,
}""", """pub struct Note {
    pub body: String,
    pub stars: Option<i64>,
}"""),
    ("""/// Checks a note as a player sent it, and returns the text to keep.
pub fn check(body: &str) -> Result<&str, &'static str> {""", """/// Checks a note as a player sent it, and returns the text to keep.
pub fn check(body: &str, stars: i64) -> Result<&str, &'static str> {"""),
    ("""        return Err("a note can be 500 bytes long at most");
    }
""", """        return Err("a note can be 500 bytes long at most");
    }
    if !(1..=MAX_STARS).contains(&stars) {
        return Err("a note needs from 1 to 5 stars");
    }
"""),
    ('"SELECT body FROM notes WHERE board = ? ORDER BY id DESC"',
     '"SELECT body, stars FROM notes WHERE board = ? ORDER BY id DESC"'),
    ("""/// Keeps a note on a board.
pub async fn add(db: &SqlitePool, board: i64, body: &str) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body) VALUES (?, ?)")
        .bind(board)
        .bind(body)
""", """/// Keeps a note on a board, with its stars.
pub async fn add(db: &SqlitePool, board: i64, body: &str, stars: i64) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body, stars) VALUES (?, ?, ?)")
        .bind(board)
        .bind(body)
        .bind(stars)
"""),
    ("""        assert_eq!(check("  Too hard!  "), Ok("Too hard!"));
        assert!(check("   ").is_err());
        assert!(check(&"a".repeat(MAX_LEN)).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1)).is_err());
""", """        assert_eq!(check("  Too hard!  ", 2), Ok("Too hard!"));
        assert!(check("   ", 2).is_err());
        assert!(check(&"a".repeat(MAX_LEN), 2).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1), 2).is_err());
        assert!(check("Fun", 1).is_ok());
        assert!(check("Fun", MAX_STARS).is_ok());
        assert!(check("Fun", 0).is_err());
        assert!(check("Fun", MAX_STARS + 1).is_err());
"""),
    ("""        add(&db, 3, "First").await.unwrap();
        add(&db, 1, "Elsewhere").await.unwrap();
        add(&db, 3, "Second").await.unwrap();""", """        add(&db, 3, "First", 4).await.unwrap();
        add(&db, 1, "Elsewhere", 2).await.unwrap();
        add(&db, 3, "Second", 5).await.unwrap();"""),
    ("""        assert_eq!(bodies, ["Second", "First"]);
""", """        assert_eq!(bodies, ["Second", "First"]);
        assert_eq!(notes[0].stars, Some(5));
"""),
    ('        assert!(add(&db, 9, "Lost").await.is_err());', '        assert!(add(&db, 9, "Lost", 3).await.is_err());'),
]
PAGE_STARS_USE_OLD = "        notes::{self, MAX_LEN},\n"
PAGE_STARS_USE = "        notes::{self, MAX_LEN, MAX_STARS},\n"
CARD_OLD = "                    <li>card(card_content((&note.body)))</li>\n"
CARD = """                    <li>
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
                            )
                        )
                    </li>
"""
SIGNAL_TEXT = "    let text = signal(cx, String::new);\n"
SIGNAL_STARS = "    let stars = signal(cx, || 0_i64);\n"
FORM_START = '        <form method="post" action=(href!(add, number: number)) class="space-y-3">\n'
PICKER = """            <fieldset class="space-y-2">
                <legend class="text-sm leading-none font-medium">"Your stars"</legend>
                <div class="flex gap-1">
                    for n in 1..=MAX_STARS {
                        <button
                            type="button"
                            aria-label=(format!("{n} stars"))
                            class="text-3xl text-muted-foreground data-on:text-primary"
                            :data-on=$(stars.get() >= n)
                            :aria-pressed=$(if stars.get() == n {
                                "true"
                            } else {
                                "false"
                            })
                            @click=$(|_e| stars.set(n))
                        >
                            "★"
                        </button>
                    }
                </div>
            </fieldset>
            <input type="hidden" name="stars" :value=$(stars.get())>
"""
DISABLED_OLD = """                        let text = text.get();
                        if text.len() > MAX_LEN { true } else { text.trim().is_empty() }
"""
DISABLED = """                        let text = text.get();
                        if stars.get() == 0_i64 {
                            true
                        } else if text.len() > MAX_LEN {
                            true
                        } else {
                            text.trim().is_empty()
                        }
"""
NEW_NOTE_FIELDS_OLD = """struct NewNote {
    body: String,
}"""
NEW_NOTE_FIELDS = """struct NewNote {
    body: String,
    stars: i64,
}"""
ADD_OLD = """    let body = notes::check(&note.body).map_err(bad_request)?;
    notes::add(db(cx), board.number, body).await?;
"""
ADD = """    let body = notes::check(&note.body, note.stars).map_err(bad_request)?;
    notes::add(db(cx), board.number, body, note.stars).await?;
"""

# Make it yours.
PICKER_END = "                </div>\n            </fieldset>\n"
FIELDSET_END = "            </fieldset>\n"
STARS_WORDS = """                    <span
                        class="self-center pl-2 text-sm text-muted-foreground"
                        :hidden=$(stars.get() == 0_i64)
                    >
                        $(stars.get())
                        " of 5"
                    </span>
"""
CLEAR = """                <button
                    type="button"
                    class="text-sm text-primary"
                    :hidden=$(stars.get() == 0_i64)
                    @click=$(|_e| stars.set(0_i64))
                >
                    "Clear the stars"
                </button>
"""
# Whether the words and the clear button are hidden, and the stars the form sends.
ANSWER_STATE = """[
    document.querySelector('fieldset span').hidden,
    document.querySelector('button.text-primary').hidden,
    document.querySelector('input[name=stars]').value,
]"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 6 ends, with the three notes the reader left there. The
# copy must be a Git repository, as the reader's folder is, or the dev server
# reads this repository's .gitignore, which leaves out target/, where the copy
# sits. The copy gets new timestamps: the build folder is shared with earlier
# runs from other folders, and with the old timestamps Cargo would keep a
# binary that looks for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 6")
dev = Dev()
dev.until("dev-start", READY)
for note in OLD_NOTES:
    post("old-note", "/boards/3", f"body={note}")
    assert saved("old-note").startswith("\n303")

# The runtime: its feature, its layer and its script.
replace(CARGO, FEATURES_OLD, FEATURES)
assert TOPCOAT_LINE in CARGO.read_text()
replace(APP, APP_USE_OLD, APP_USE)
replace(APP, APP_LAYER_OLD, APP_LAYER)
replace(APP, APP_SCRIPT_OLD, APP_SCRIPT)
formatted("the runtime")
assert "build failed" not in dev.until("dev-runtime", READY)
assert "topcoat" in fetch("/boards/3")[1]

# The counter, and the button that waits for a note.
replace(BOARD_FILE, PAGE_VIEW_USE_OLD, PAGE_VIEW_USE)
replace(BOARD_FILE, PAGE_NOTES_USE_OLD, PAGE_NOTES_USE)
text = BOARD_FILE.read_text()
start, end = text.index(FORM_OLD_START), text.index(FORM_OLD_END)
BOARD_FILE.write_text(text[:start] + FORM + text[end:])
formatted("the counter")
assert "build failed" not in dev.until("dev-counter", READY)
seen = shoot("x-counter", "/boards/3", "0 of 500 bytes", 900,
             "--run", FORM_STATE,
             "--run", typing(OLD_NOTES[0]),
             "--run", typing("   "),
             "--run", typing("a" * 501))
assert seen["ran"] == [[True, None, False, "0 of 500 bytes"],
                       [False, None, False, f"{len(OLD_NOTES[0])} of 500 bytes"],
                       [True, None, False, "3 of 500 bytes"], [True, None, True, "501 of 500 bytes"]], seen["ran"]

# Count letters rather than bytes: the browser has no chars().
replace(BOARD_FILE, COUNT_LEN, COUNT_CHARS)
failed = dev.until("dev-chars", "For more information about this error")
assert "no method named `chars` found for struct `StringSurrogate`" in failed
replace(BOARD_FILE, COUNT_CHARS, COUNT_LEN)
dev.until("dev-chars-back", READY)

# The stars: a column, the notes module, then the page.
(WORK / "migrations/0003_stars.sql").write_text(MIGRATION)
dev.until("dev-migration", READY)
run("stars-column", "sqlite3", WORK / "playtest.db", "SELECT stars, body FROM notes")
assert saved("stars-column").startswith("|" + OLD_NOTES[0])
for old, new in NOTES_EDITS:
    replace(NOTES_FILE, old, new)
assert "build failed" in dev.until("dev-notes-first", "build failed")
replace(BOARD_FILE, PAGE_STARS_USE_OLD, PAGE_STARS_USE)
replace(BOARD_FILE, CARD_OLD, CARD)
edit(BOARD_FILE, SIGNAL_TEXT, SIGNAL_STARS)
edit(BOARD_FILE, FORM_START, PICKER)
replace(BOARD_FILE, DISABLED_OLD, DISABLED)
replace(BOARD_FILE, NEW_NOTE_FIELDS_OLD, NEW_NOTE_FIELDS)
replace(BOARD_FILE, ADD_OLD, ADD)
formatted("the stars")
dev.until("dev-stars", READY)
code, text = cargo_test("test-stars")
assert code == 0 and "test result: ok. 5 passed" in text

# A player picks stars and leaves a note, in a browser.
typed_bytes = len(TYPED_NOTE.encode())
seen = shoot("07-board", "/boards/3", "Your stars", 760,
             "--run", FORM_STATE,
             "--run", picking(4),
             "--run", typing(NEW_NOTE),
             "--run", "document.querySelector('button[type=submit]').click()",
             "--then", NEW_NOTE,
             "--run", picking(2),
             "--run", typing(TYPED_NOTE))
assert seen["ran"] == [[True, "0", False, "0 of 500 bytes"], [True, "4", False, "0 of 500 bytes"],
                       [False, "4", False, f"{len(NEW_NOTE)} of 500 bytes"], None,
                       [True, "2", False, "0 of 500 bytes"],
                       [False, "2", False, f"{typed_bytes} of 500 bytes"]], seen["ran"]
assert typed_bytes == len(TYPED_NOTE) + 2
html = fetch("/boards/3")[1]
assert html.index(NEW_NOTE) < html.index(OLD_NOTES[2]) and 'aria-label="4 of 5 stars"' in html
assert html.count("of 5 stars") == 1

# The server still checks what the browser sends.
post("curl-no-stars", "/boards/3", "body=Hello")
assert saved("curl-no-stars").startswith("bad request: invalid form value: missing field `stars` (at `.`)\n400")
post("curl-nine-stars", "/boards/3", "body=Hello", "stars=9")
assert saved("curl-nine-stars").startswith("bad request: a note needs from 1 to 5 stars\n400")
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
             "migrations/0003_stars.sql", "src/main.rs", "src/app.rs", "src/app/boards.rs",
             "src/app/boards/number.rs", "src/app/about.rs", "src/components.rs", "src/components/button.rs",
             "src/components/card.rs", "src/components/label.rs", "src/components/textarea.rs", "src/db.rs",
             "src/features.rs", "src/features/boards.rs", "src/features/notes.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())
assert not (STEP / "playtest.db").exists()

# Make it yours, both answers, then put the page back.
kept = BOARD_FILE.read_text()
edit(BOARD_FILE, PICKER_END, STARS_WORDS, before=True)
edit(BOARD_FILE, FIELDSET_END, CLEAR, before=True)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
seen = shoot("x-challenge-stars", "/boards/3", "Your stars", 480,
             "--run", ANSWER_STATE,
             "--run", picking(3) + ".then(() => " + ANSWER_STATE + ")",
             "--run", "document.querySelector('button.text-primary').click()",
             "--run", ANSWER_STATE)
assert seen["ran"] == [[True, True, "0"], [False, False, "3"], None, [True, True, "0"]], seen["ran"]
assert "3 of 5" not in seen["text"]
dev.stop()
BOARD_FILE.write_text(kept)
