"""Replays tutorial chapter 3 from the end of chapter 2, in the chapter's order.

The work folder starts as a copy of steps/02-pages-and-layouts. Every snippet
the chapter shows is applied here as an edit, every command the chapter runs is
run here, and its output is saved to OUT/NN-name.txt, with the work folder's
path written as /path/to/playtest. After each stage the formatters check the
files, because every snippet the chapter shows must be formatted as the tools
would.

Cargo works offline. The CLI is installed into OUT/cli from the build that
replay_01.py keeps in target/tutorial-replay/cli, and the site's build is kept
in target/tutorial-replay/site, as in chapter 1. The first run downloads what
the reader's first build downloads, the Tailwind CLI and Fredoka's font files,
into that build, and later runs reuse them. The dev server takes port 3000, so
nothing else may use that port while the replay runs.

With --write-step, the reader's finished project is copied to
steps/03-a-look-of-its-own. Without it, the reader's files must equal that
folder's.

Usage: python3 -I replay_03.py REPO OUT [--write-step]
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
START = REPO / "tutorial/steps/02-pages-and-layouts"
STEP = REPO / "tutorial/steps/03-a-look-of-its-own"
TARGET = REPO / "target/tutorial-replay"  # shared with the other replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, CARGO, CSS = WORK / "src/app.rs", WORK / "Cargo.toml", WORK / "styles.css"
BUILD, MAIN, BOARDS = WORK / "build.rs", WORK / "src/main.rs", WORK / "src/app/boards.rs"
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


def stylesheet(path):
    """The Tailwind stylesheet that a page links to."""
    name = re.search(r'href="(/_topcoat/assets/tailwind-[0-9a-f]+\.css)"', fetch(path)[1]).group(1)
    return fetch(name)[1]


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


# Turn on Tailwind.
FEATURES_OLD = 'features = ["asset", "discover", "metadata", "router", "serve", "view"] }\n'
FEATURES = ('features = ["asset", "discover", "font-fontsource", "metadata", "router", "serve", "tailwind",'
            ' "ui", "view"] }\n')
BUILD_DEPENDENCIES = """
[build-dependencies]
topcoat = { version = "0.12.1", default-features = false, features = ["tailwind"] }
"""
BUILD_FIRST = """fn main() {
    topcoat::tailwind::BuildConfig::new().render().unwrap();
}
"""
USE_OLD = """    asset::{AssetBundle, RouterBuilderAssetExt, asset},
"""
USE_ASSET = """    asset::{AssetBundle, RouterBuilderAssetExt},
"""
VIEW_USE = "    view::{View, component, error_boundary, view},\n"
TAILWIND_USE = "    tailwind,\n"
USE_TAILWIND = """use topcoat::{
    Error, Result,
    asset::{AssetBundle, RouterBuilderAssetExt},
    context::Cx,
    metadata::Metadata,
    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page,
    },
    tailwind,
    view::{View, component, error_boundary, view},
};
"""
LINK_OLD = """                <link rel="stylesheet" href=(asset!("styles.css"))>
"""
LINK = """                <link rel="stylesheet" href=(tailwind::stylesheet!())>
"""

# A theme from Topcoat UI.
BUILD_THEME = """fn main() {
    topcoat::tailwind::BuildConfig::new()
        .input("styles.css")
        .render()
        .unwrap();
}
"""

# Plus Out's colours.
ROOT = """:root {
  --background: #0B1530;
  --foreground: #F7ECD6;
  --card: #16244A;
  --card-foreground: #F7ECD6;
  --popover: #16244A;
  --popover-foreground: #F7ECD6;
  --muted-foreground: #B0BCDD;
  --primary: #FF8D75;
  --primary-foreground: #0B1530;
  --destructive: #D2381F;
  --destructive-foreground: #FFF8EA;
  --border: #3D4F7F;
  --ring: #C6FF2E;
  --sidebar: #16244A;
  --sidebar-foreground: #F7ECD6;
  --sidebar-primary: #FF8D75;
  --sidebar-primary-foreground: #0B1530;
  --sidebar-accent: color-mix(in oklab, var(--sidebar-foreground) 10%, var(--sidebar));
  --sidebar-accent-foreground: #F7ECD6;
  --sidebar-border: #3D4F7F;
  --sidebar-ring: #C6FF2E;
  --shadow-xs: 0 0 #0000;
  --shadow-sm: 0 0 #0000;
}
"""

# Plus Out's font.
FONT_USE = "    font::{Font, RouterBuilderFontExt, fontsource::fontsource_font},\n"
CONTEXT_USE = "    context::Cx,\n"
FONT = """/// Plus Out's font, served with the site's other assets.
const FREDOKA: Font = fontsource_font!(FREDOKA, weight: [400, 500, 600], host: Asset);

"""
ROUTER_DOC = "/// Builds the application's router.\n"
ASSETS_LINE = "        .assets(AssetBundle::load().unwrap())\n"
FONT_ROUTE = "        .font(FREDOKA)\n"
FONT_LINK = "                topcoat::font::link(font: FREDOKA)\n"
DEV_SCRIPT = "                topcoat::dev::script()\n"
HEAD = """            <head>
                topcoat::metadata::tags()
                <link rel="stylesheet" href=(tailwind::stylesheet!())>
                topcoat::font::link(font: FREDOKA)
                topcoat::dev::script()
            </head>
"""
ROUTER = """    module_router!()
        .font(FREDOKA)
        .assets(AssetBundle::load().unwrap())
        .build()
"""
FONT_SANS_OLD = '  --font-sans: "Geist", sans-serif;\n'
FONT_SANS = '  --font-sans: "Fredoka", sans-serif;\n'
WEIGHTS = "weight: [400, 500, 600]"
WEIGHTS_TOO_MANY = "weight: [400, 500, 600, 900]"

# Lay out the pages.
BASE_BODY = """  body {
    @apply bg-background font-sans text-foreground;
  }
"""
BASE_H1 = """
  h1 {
    @apply text-3xl font-semibold;
  }
"""
BASE = """@layer base {
  body {
    @apply bg-background font-sans text-foreground;
  }

  h1 {
    @apply text-3xl font-semibold;
  }
}
"""
BODY_OLD = """                <header>
                    <a href=(href!(home))>"Plus Out playtest"</a>
                    menu()
                </header>
                <main>
"""
BODY = """                <header
                    class="mx-auto flex max-w-2xl items-center justify-between border-b border-border px-4 py-6"
                >
                    <a href=(href!(home)) class="text-xl font-semibold">
                        "Plus Out playtest"
                    </a>
                    menu()
                </header>
                <main class="mx-auto max-w-2xl space-y-4 px-4 py-10">
"""
NAV_OLD = """        <nav>
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a href=(link) aria-current=(current.then_some("page"))>(*label)</a>
            }
        </nav>
"""
NAV = """        <nav class="flex gap-6">
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a
                    href=(link)
                    aria-current=(current.then_some("page"))
                    class="text-muted-foreground hover:text-foreground aria-[current=page]:text-primary"
                >
                    (*label)
                </a>
            }
        </nav>
"""

# Cards and a button.
MOD_COMPONENTS = "mod components;\n"
MAIN_TOP = """mod app;
mod components;
mod features;
"""
BOARDS_USE_END = "    view::{View, view},\n};\n"
CARD_USE = """
use crate::components::card::{card, card_description, card_header, card_title};
"""
LIST_OLD = """        <ul>
            for number in 1..=5 {
                <li>
                    "Board "
                    (number)
                </li>
            }
        </ul>
"""
LIST = """        <ul class="grid gap-4 sm:grid-cols-3">
            for number in 1..=5 {
                <li>
                    card(
                        card_header(
                            card_title(
                                "Board "
                                (number)
                            )
                            card_description("No notes yet")
                        )
                    )
                </li>
            }
        </ul>
"""
FONT_DOC = "/// Plus Out's font, served with the site's other assets.\n"
BUTTON_USE = """use crate::components::button::{ButtonSize, ButtonVariant, button_variants};

"""
HOME_END = """        <p>"A page for every board is coming soon."</p>
"""
BUTTON = """        <a
            href=(href!(boards::page))
            class=(button_variants(ButtonVariant::Primary, ButtonSize::Lg))
        >
            "See the boards"
        </a>
"""

# Make it yours.
NOT_FOUND_END = """        <p>"Check the address, or pick a page above."</p>
"""
WAY_HOME = """        <a
            href=(href!(home))
            class=(button_variants(ButtonVariant::Outline, ButtonSize::Md))
        >
            "Back to the home page"
        </a>
"""
MAIN_END = """                </main>
"""
FOOTER = """                <footer
                    class="mx-auto max-w-2xl border-t border-border px-4 py-6 text-sm text-muted-foreground"
                >
                    "Made for the people who play Plus Out."
                </footer>
"""

# Install the CLI, from the build replay_01.py keeps.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists()

# Start where chapter 2 ends. The copy must be a Git repository, as the
# reader's folder is, or the dev server reads this repository's .gitignore,
# which leaves out target/, where the copy sits.
# The copy gets new timestamps. The build folder is shared with earlier runs
# from other folders, and with the old timestamps Cargo would keep a binary
# that looks for its assets in one of those.
shutil.copytree(START, WORK, copy_function=shutil.copy)
subprocess.run(["git", "init", "-q"], cwd=WORK, check=True)
os.symlink(TARGET / "site", WORK / "target")
formatted("chapter 2")
dev = Dev()
dev.until("dev-start", READY)

# Turn on Tailwind: all three features at once, the build script, and the
# stylesheet Tailwind writes in place of styles.css.
replace(CARGO, FEATURES_OLD, FEATURES)
edit(CARGO, FEATURES, BUILD_DEPENDENCIES)
BUILD.write_text(BUILD_FIRST)
replace(APP, USE_OLD, USE_ASSET)
edit(APP, VIEW_USE, TAILWIND_USE, before=True)
replace(APP, LINK_OLD, LINK)
formatted("Tailwind")
assert USE_TAILWIND in APP.read_text(), "the chapter shows the use block as it is now"
assert "build failed" not in dev.until("dev-tailwind", READY)
html = fetch("/boards")[1]
assert '<link rel="stylesheet" href="/_topcoat/assets/tailwind-' in html, "the chapter says the page links Tailwind"
assert "styles-" not in html, "the chapter says styles.css is no longer linked"
shoot("03-preflight", "/boards", "Board 5", 300)

# A theme from Topcoat UI.
assert run("ui-init", "topcoat", "ui", "init") == 0
assert (WORK / "components.toml").exists() and CSS.read_text().startswith("/* Neutral, the built-in Topcoat theme.")
snapshot("theme", "styles.css")
dev.until("dev-ui-init", READY)
BUILD.write_text(BUILD_THEME)
formatted("the theme")
dev.until("dev-theme", READY)
assert "--background:oklch(" in stylesheet("/boards").replace(" ", ""), "the chapter says the theme is in"

# Plus Out's colours: one :root block in place of the theme's :root and .dark.
css = CSS.read_text()
assert css.count(":root {") == 1 and css.count(".dark {") == 1
css = css[:css.index(":root {")] + ROOT + "\n" + css[css.index("@layer base {"):]
CSS.write_text(css)
dev.until("dev-colours", READY)
assert "--background:#0b1530" in stylesheet("/boards").replace(" ", "").lower()
shoot("03-colours", "/boards", "Board 5", 300)

# Plus Out's font.
edit(APP, CONTEXT_USE, FONT_USE)
edit(APP, ROUTER_DOC, FONT, before=True)
edit(APP, ASSETS_LINE, FONT_ROUTE, before=True)
edit(APP, DEV_SCRIPT, FONT_LINK, before=True)
replace(CSS, FONT_SANS_OLD, FONT_SANS)
formatted("the font")
assert HEAD in APP.read_text() and ROUTER in APP.read_text()
dev.until("dev-font", READY)
save("font-head", head("/boards"))
fonts = re.findall(r'href="(/_topcoat/[^"]+\.(?:woff2|css))"', fetch("/boards")[1])
assert len([font for font in fonts if font.endswith(".woff2")]) == 3, "the chapter says three font files"
for font in fonts:
    assert fetch(font)[0] == 200, font
assert 'font-family:"Fredoka"' in fetch([font for font in fonts if "/fonts/" in font][0])[1].replace(" ", "")

# Break it on purpose: a weight that Fredoka doesn't have.
replace(APP, WEIGHTS, WEIGHTS_TOO_MANY)
dev.until("dev-weight", FAILED)
replace(APP, WEIGHTS_TOO_MANY, WEIGHTS)
dev.until("dev-weight-back", READY)

# Lay out the pages.
edit(CSS, BASE_BODY, BASE_H1)
replace(APP, BODY_OLD, BODY)
replace(APP, NAV_OLD, NAV)
formatted("the layout")
assert BASE in CSS.read_text()
dev.until("dev-layout", READY)
sheet = stylesheet("/about")
for rule in [".max-w-2xl", ".space-y-4", ".border-b", ".aria-\\[current\\=page\\]\\:text-primary"]:
    assert rule in sheet, f"the stylesheet has no {rule}"
assert '<a href="/about" aria-current="page" class=' in fetch("/about")[1]

# Cards and a button.
assert run("ui-add", "topcoat", "ui", "add", "button", "card") == 0
assert (WORK / "src/components.rs").read_text() == "pub mod button;\npub mod card;\n"
assert "mod components;" not in MAIN.read_text(), "the chapter says ui add leaves main.rs to you"
edit(MAIN, "mod app;\n", MOD_COMPONENTS)
assert MAIN.read_text().startswith(MAIN_TOP)
edit(BOARDS, BOARDS_USE_END, CARD_USE)
replace(BOARDS, LIST_OLD, LIST)
edit(APP, FONT_DOC, BUTTON_USE, before=True)
edit(APP, HOME_END, BUTTON)
formatted("the cards and the button")
dev.until("dev-components", READY)
html = fetch("/boards")[1]
assert html.count('<h3 class="text-base leading-none font-semibold">Board ') == 5
shoot("03-boards", "/boards", "No notes yet", 420)
assert 'href="/boards" class="inline-flex' in fetch("/")[1]
shoot("03-home", "/", "See the boards", 420)
assert fetch("/boards/3")[0] == 404
dev.stop()

# Tidy up.
passes("cargo-fmt", "cargo", "fmt", "--check")
passes("topcoat-fmt", "topcoat", "fmt", "--check")
passes("clippy", "cargo", "clippy")

if WRITE_STEP:
    shutil.rmtree(STEP, ignore_errors=True)
    shutil.copytree(WORK, STEP, ignore=shutil.ignore_patterns("target", ".git"), symlinks=True)
    print("wrote", STEP)
for name in [".gitignore", "Cargo.toml", "Cargo.lock", "README.md", "build.rs", "components.toml",
             "rust-toolchain.toml", "styles.css", "src/main.rs", "src/app.rs", "src/app/boards.rs",
             "src/app/about.rs", "src/components.rs", "src/components/button.rs", "src/components/card.rs",
             "src/features.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())

# Make it yours, both answers, then put the files back.
kept = APP.read_text()
edit(APP, NOT_FOUND_END, WAY_HOME)
edit(APP, MAIN_END, FOOTER)
formatted("the answers")
passes("challenge-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-dev", READY)
status, html = fetch("/boards/3")
assert status == 404 and 'href="/" class="inline-flex' in html and "Back to the home page" in html
assert "Made for the people who play Plus Out." in fetch("/about")[1]
assert ".border-t" in stylesheet("/about")
shoot("x-challenge-not-found", "/boards/3", "Back to the home page", 480)
dev.stop()
APP.write_text(kept)
