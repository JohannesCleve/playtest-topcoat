"""Replays tutorial chapter 2 from the end of chapter 1, in the chapter's order.

The work folder starts as a copy of steps/01-set-up. Every snippet the chapter
shows is applied here as an edit, every command the chapter runs is run here,
and its output is saved to OUT/NN-name.txt, with the work folder's path written
as /path/to/playtest. After each stage the formatters check the files, because
every snippet the chapter shows must be formatted as the tools would.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The dev server takes port
3000, so nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/02-pages-and-layouts. Without it, the reader's files must equal that
folder's.

Usage: python3 -I replay_02.py REPO OUT [--write-step]
"""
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
START = REPO / "tutorial/steps/01-set-up"
STEP = REPO / "tutorial/steps/02-pages-and-layouts"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, CSS = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "styles.css"
BOARDS, ABOUT = WORK / "src/app/boards.rs", WORK / "src/app/about.rs"
ENV = dict(os.environ, CARGO_NET_OFFLINE="true", PATH=f"{OUT / 'cli/bin'}:{os.environ['PATH']}")
ENV.pop("PORT", None)
READY = "ready on http://127.0.0.1:3000"
FAILED = "waiting for changes"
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


def fetch(path):
    """The status and the HTML of a page."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:3000{path}", timeout=5) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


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
        save(name, output[self.seen:] + f"\n[replay: {took:.1f} s since the dev server started]\n")
        self.seen = len(output)

    def stop(self):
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


# A page for the boards.
BOARDS_FIRST = """use topcoat::{
    Result,
    context::Cx,
    router::page,
    view::{View, view},
};

#[page]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"Boards"</h1>
        <ul>
            for number in 1..=5 {
                <li>
                    "Board "
                    (number)
                </li>
            }
        </ul>
    })
}
"""
MOD_BOARDS = """mod boards;

"""

# An about page.
ABOUT_FIRST = """use topcoat::{
    Result,
    context::Cx,
    router::page,
    view::{View, view},
};

#[page]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"About this playtest"</h1>
        <p>
            "Plus Out is a puzzle game that isn't finished yet. This site is where the people who play it tell its maker what they found."
        </p>
        <p>
            "A useful note says what you tried, what you expected and what happened instead."
        </p>
    })
}
"""
MOD_ABOUT = "mod about;\n"

# One layout for every page.
BODY_OLD = "            <body>(slot)</body>\n"
BODY = """            <body>
                <header><a href=(href!(home))>"Plus Out playtest"</a></header>
                <main>(slot)</main>
            </body>
"""
HOME_OLD = """        <main>
            <h1>"Plus Out playtest"</h1>
            <p>
                "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
            </p>
            <p>"A page for every board is coming soon."</p>
        </main>
"""
HOME = """        <h1>"Plus Out playtest"</h1>
        <p>
            "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
        </p>
        <p>"A page for every board is coming soon."</p>
"""
ROUTER_USE_OLD = "    router::{Router, Slot, layout, module_router, page},\n"
ROUTER_USE_HREF = "    router::{Router, Slot, href, layout, module_router, page},\n"

# Links between the pages.
ROUTER_USE_MENU = "    router::{HrefTarget, Router, Slot, href, layout, module_router, page},\n"
VIEW_USE_OLD = "    view::{View, view},\n"
VIEW_USE_MENU = "    view::{View, component, view},\n"
HEADER_OLD = """                <header><a href=(href!(home))>"Plus Out playtest"</a></header>
"""
HEADER = """                <header>
                    <a href=(href!(home))>"Plus Out playtest"</a>
                    menu()
                </header>
"""
MENU = """/// The pages in the header, each with its label.
const MENU: &[(&str, &(dyn HrefTarget + Sync))] =
    &[("Boards", &boards::page), ("About", &about::page)];

/// The header's links, with the link to the page you're on marked.
#[component]
async fn menu(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <nav>
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a href=(link) aria-current=(current.then_some("page"))>(*label)</a>
            }
        </nav>
    })
}

"""
HOME_PAGE = "#[page]\nasync fn home"
STYLES = """
header {
  display: flex;
  justify-content: space-between;
  max-width: 40rem;
  margin: 0 auto;
  padding: 1rem;
}

nav {
  display: flex;
  gap: 1rem;
}

[aria-current="page"] {
  font-weight: bold;
  text-decoration: none;
}
"""
USE_MENU = """use topcoat::{
    Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    router::{HrefTarget, Router, Slot, href, layout, module_router, page},
    view::{View, component, view},
};
"""
PUB_PAGE = "pub async fn page(cx: &Cx)"
PRIVATE_PAGE = "async fn page(cx: &Cx)"

# A title for each page.
FEATURES_OLD = 'features = ["asset", "discover", "router", "serve", "view"]'
FEATURES = 'features = ["asset", "discover", "metadata", "router", "serve", "view"]'
HEAD_OLD = """                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1">
                <title>"Plus Out playtest"</title>
"""
HEAD = """                topcoat::metadata::tags()
"""
CONTEXT_USE = "    context::Cx,\n"
METADATA_USE = "    metadata::Metadata,\n"
LAYOUT_OLD = "#[layout]\n"
LAYOUT = '#[layout(with(Metadata::new().title("Plus Out playtest")))]\n'
PAGE_OLD = "#[page]\n"
USE_TITLES = """use topcoat::{
    Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    metadata::Metadata,
    router::{HrefTarget, Router, Slot, href, layout, module_router, page},
    view::{View, component, view},
};
"""
BOARDS_TITLE = '#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]\n'
ABOUT_TITLE = '#[page(with(Metadata::new().title("About | Plus Out playtest")))]\n'

# A page for wrong addresses.
ROUTER_END = """        .build()
}
"""
NOT_FOUND = """
not_found!();
"""
TOP_USE_OLD = "use topcoat::{\n    Result,\n"
TOP_USE = "use topcoat::{\n    Error, Result,\n"
ROUTER_USE_404 = """    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page,
    },
"""
VIEW_USE_404 = "    view::{View, component, error_boundary, view},\n"
MAIN_OLD = "                <main>(slot)</main>\n"
MAIN = """                <main>
                    error_boundary(fallback: |error| page_not_found(cx, error), (slot))
                </main>
"""
MENU_DOC = "/// The pages in the header, each with its label.\n"
PAGE_NOT_FOUND = """/// The page for an address the site doesn't have. Any other error goes on to
/// the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<NotFoundError>().is_none() {
        return Err(error);
    }
    Ok(view! {
        (StatusCode::NOT_FOUND)
        <h1>"Page not found"</h1>
        <p>"Check the address, or pick a page above."</p>
    })
}

"""
STATUS_LINE = "        (StatusCode::NOT_FOUND)\n"

# Make it yours.
NOTES = """use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

#[page(with(Metadata::new().title("Useful notes | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"How to write a useful note"</h1>
        <ul>
            <li>"Say what you tried."</li>
            <li>"Say what you expected to happen."</li>
            <li>"Say what happened instead."</li>
        </ul>
    })
}
"""
MOD_NOTES = """mod notes;

"""
ABOUT_ROUTER_USE_OLD = "    router::page,\n"
ABOUT_ROUTER_USE = "    router::{href, page},\n"
TIP_OLD = """        <p>
            "A useful note says what you tried, what you expected and what happened instead."
        </p>
"""
TIP = """        <p><a href=(href!(notes::page))>"How to write a useful note"</a></p>
"""
DESCRIPTION = """#[layout(
    with(Metadata::new()
        .title("Plus Out playtest")
        .description("Notes from the people who play Plus Out, one board at a time."))
)]
"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 1 ends. The reader's folder is a Git repository, and
# the copy needs to be one too: the dev server reads .gitignore files upward
# until it meets one, and this repository's own ignores target/, where the
# copy sits.
# The copy gets new timestamps. The build folder is shared with earlier runs
# from other folders, and with the old timestamps Cargo would keep a binary
# that looks for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 1")
dev = Dev()
dev.until("dev-start", READY)

# A page for the boards.
BOARDS.parent.mkdir()
BOARDS.write_text(BOARDS_FIRST)
edit(APP, "use topcoat::{", MOD_BOARDS, before=True)
formatted("the boards page")
dev.until("dev-boards", READY)
status, html = fetch("/boards")
assert status == 200 and "<li>Board 5</li>" in html, "the chapter says /boards lists five boards"
assert "<main>" not in html, "the chapter says the boards page has no <main> yet"
shoot("02-boards-bare", "/boards", "Board 5", 300)

# One layout for every page.
replace(APP, ROUTER_USE_OLD, ROUTER_USE_HREF)
replace(APP, BODY_OLD, BODY)
replace(APP, HOME_OLD, HOME)
formatted("the layout")
dev.until("dev-layout", READY)
for path in ["/", "/boards"]:
    html = fetch(path)[1]
    assert html.count("<main>") == 1 and '<header><a href="/">Plus Out playtest</a></header>' in html, path

# An about page.
ABOUT.write_text(ABOUT_FIRST)
edit(APP, "mod boards;\n", MOD_ABOUT, before=True)
formatted("the about page")
dev.until("dev-about", READY)
status, html = fetch("/about")
assert status == 200 and "<main><h1>About this playtest</h1>" in html, "the chapter says it gets the layout"

# Links between the pages.
replace(APP, ROUTER_USE_HREF, ROUTER_USE_MENU)
replace(APP, VIEW_USE_OLD, VIEW_USE_MENU)
replace(APP, HEADER_OLD, HEADER)
edit(APP, HOME_PAGE, MENU, before=True)
CSS.write_text(CSS.read_text() + STYLES)
formatted("the menu")
assert USE_MENU in APP.read_text(), "the chapter shows the use block as it is now"
dev.until("dev-menu", READY)
html = fetch("/about")[1]
assert '<a href="/about" aria-current="page">About</a>' in html, "the chapter says the about link is marked"
assert '<a href="/boards">Boards</a>' in html, "the chapter says the other link is not"
assert "aria-current" not in fetch("/")[1], "the chapter says no link is marked on the home page"
shoot("02-about", "/about", "useful note", 340)

# Break it on purpose: a page whose mod line is gone.
replace(APP, MOD_ABOUT, "")
dev.until("dev-no-mod", FAILED)
assert "aria-current" in fetch("/about")[1], "the chapter says the last good build keeps running"
edit(APP, "mod boards;\n", MOD_ABOUT, before=True)
dev.until("dev-mod-back", READY)

# What if I leave out pub?
replace(ABOUT, PUB_PAGE, PRIVATE_PAGE)
dev.until("dev-no-pub", FAILED)
replace(ABOUT, PRIVATE_PAGE, PUB_PAGE)
dev.until("dev-pub-back", READY)

# A title for each page.
replace(CARGO, FEATURES_OLD, FEATURES)
replace(APP, HEAD_OLD, HEAD)
edit(APP, CONTEXT_USE, METADATA_USE)
replace(APP, LAYOUT_OLD, LAYOUT)
for path, title in [(BOARDS, BOARDS_TITLE), (ABOUT, ABOUT_TITLE)]:
    edit(path, CONTEXT_USE, METADATA_USE)
    replace(path, PAGE_OLD, title)
formatted("the titles")
assert USE_TITLES in APP.read_text(), "the chapter shows the use block as it is now"
dev.until("dev-titles", READY)
save("boards-head", head("/boards"))
for path, title in [("/", "Plus Out playtest"), ("/boards", "Boards | Plus Out playtest"),
                    ("/about", "About | Plus Out playtest")]:
    assert f"<title>{title}</title>" in fetch(path)[1], f"the chapter says {path} has the title {title}"

# A page for wrong addresses. First, what the router answers on its own.
status, html = fetch("/boards/3")
assert (status, html) == (404, "not found"), "the chapter says the router answers two words"
replace(APP, TOP_USE_OLD, TOP_USE)
replace(APP, ROUTER_USE_MENU, ROUTER_USE_404)
replace(APP, VIEW_USE_MENU, VIEW_USE_404)
edit(APP, ROUTER_END, NOT_FOUND)
replace(APP, MAIN_OLD, MAIN)
edit(APP, MENU_DOC, PAGE_NOT_FOUND, before=True)
formatted("the 404 page")
dev.until("dev-not-found", READY)
for path in ["/boards/3", "/nope", "/about/stars"]:
    status, html = fetch(path)
    assert status == 404 and "<h1>Page not found</h1>" in html and "<header>" in html, path
shoot("02-not-found", "/boards/3", "Page not found", 300)
run("curl-not-found", "curl", "-I", "http://127.0.0.1:3000/boards/3")
assert "HTTP/1.1 404 Not Found" in (OUT / f"{runs:02d}-curl-not-found.txt").read_text()

# Without the status code the page looks the same, but says 200 OK.
replace(APP, STATUS_LINE, "")
dev.until("dev-no-status", READY)
run("curl-no-status", "curl", "-I", "http://127.0.0.1:3000/boards/3")
assert "HTTP/1.1 200 OK" in (OUT / f"{runs:02d}-curl-no-status.txt").read_text()
edit(APP, '        <h1>"Page not found"</h1>\n', STATUS_LINE, before=True)
dev.until("dev-status-back", READY)
assert fetch("/boards/3")[0] == 404

# The chapter's first picture, the finished boards page.
shoot("02-boards", "/boards", "Board 5", 400)
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "rust-toolchain.toml", "styles.css",
             "src/main.rs", "src/app.rs", "src/app/boards.rs", "src/app/about.rs", "src/features.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())

# Make it yours, both answers, then put the files back.
kept = {path: path.read_text() for path in [APP, ABOUT]}
(WORK / "src/app/about").mkdir()
(WORK / "src/app/about/notes.rs").write_text(NOTES)
edit(ABOUT, "use topcoat::{", MOD_NOTES, before=True)
replace(ABOUT, ABOUT_ROUTER_USE_OLD, ABOUT_ROUTER_USE)
replace(ABOUT, TIP_OLD, TIP)
replace(APP, LAYOUT, DESCRIPTION)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
status, html = fetch("/about/notes")
assert status == 200 and "<title>Useful notes | Plus Out playtest</title>" in html
assert "aria-current" not in html, "the answer says no link is marked on /about/notes"
assert '<a href="/about/notes">How to write a useful note</a>' in fetch("/about")[1]
save("challenge-about-head", head("/about"))
assert '<meta name="description" content="Notes from the people who play Plus Out, one board at a time.">' \
    in fetch("/about")[1], "the answer says every page has the description"
dev.stop()
shutil.rmtree(WORK / "src/app/about")
for path, text in kept.items():
    path.write_text(text)
