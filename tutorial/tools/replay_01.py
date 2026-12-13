"""Replays tutorial chapter 1 from an empty folder, in the chapter's order.

Every snippet the chapter shows is applied here as an edit, every command the
chapter runs is run here, and its output is saved to OUT/NN-name.txt, with the
work folder's path written as /path/to/playtest. The dev server runs in the
background while the chapter edits the site, and shot.mjs takes the pictures
in Chrome without a window.

Cargo works offline, so nothing is downloaded. The Topcoat CLI is installed
into OUT/cli rather than the reader's ~/.cargo/bin, and its build is kept in
the repo's target/tutorial-replay/cli, so it compiles once. The site's build
is kept in target/tutorial-replay/site, linked in as the work folder's target/.
Delete that folder to time a first build.

The dev server takes port 3000, as the chapter says, so nothing else may use
that port while the replay runs.

The starter's files are kept in OUT/snapshots/starter, because the chapter
quotes them before it changes them.

With --write-step, the reader's finished project is copied to
steps/01-set-up. Without it, the reader's files must equal that folder's.

Usage: python3 -I replay_01.py REPO OUT [--write-step]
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
import urllib.request

REPO = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
WRITE_STEP = "--write-step" in sys.argv
WORK = OUT / "playtest"
STEP = REPO / "tutorial/steps/01-set-up"
TARGET = REPO / "target/tutorial-replay"  # shared with later replays
SHOT = REPO / "tutorial/tools/shot.mjs"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
(TARGET / "site").mkdir(parents=True, exist_ok=True)
APP, TOOLCHAIN = WORK / "src/app.rs", WORK / "rust-toolchain.toml"
ENV = dict(os.environ, CARGO_NET_OFFLINE="true", PATH=f"{OUT / 'cli/bin'}:{os.environ['PATH']}")
ENV.pop("PORT", None)
# OUT sits inside this repository, and topcoat new only starts a Git repository
# when the new folder isn't in one already, as a reader's isn't.
ENV["GIT_CEILING_DIRECTORIES"] = str(OUT)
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


def page(port=3000):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
        return response.read().decode()


def free(port):
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


class Dev:
    """`topcoat dev`, running in the background, with its output in a file."""

    def __init__(self, port=3000):
        assert free(port), f"port {port} is taken, so the dev server would pick another"
        self.log = OUT / f"dev-{port}.log"
        self.seen = 0
        env = dict(ENV, PORT=str(port)) if port != 3000 else ENV
        self.started = time.monotonic()
        self.process = subprocess.Popen(["topcoat", "dev"], cwd=WORK, env=env, stdout=self.log.open("w"),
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


def shoot(name, wait=None, port=3000, height=280):
    """Takes a picture of the home page, and saves the page's title and text."""
    command = ["node", SHOT, f"http://127.0.0.1:{port}/", OUT / f"{name}.png", "--height", str(height)]
    command += ["--wait", wait] if wait else []
    done = subprocess.run(command, capture_output=True, text=True, env=ENV, timeout=120)
    assert done.returncode == 0, done.stderr
    save(name, done.stdout)
    return done.stdout


PIN = """[toolchain]
channel = "1.100.1"
components = ["rustfmt", "clippy"]
"""
TITLE_OLD = '<title>"playtest"</title>'
TITLE = '<title>"Plus Out playtest"</title>'
HOME_OLD = """        <main>
            <h1>"playtest"</h1>
            <p>
                "Edit "
                <code>"src/app.rs"</code>
                " and save to see your changes."
            </p>
        </main>
"""
HOME = """        <main>
            <h1>"Plus Out playtest"</h1>
            <p>
                "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
            </p>
            <p>"A page for every board is coming soon."</p>
        </main>
"""
WITH_CX = "async fn home(cx: &Cx) -> Result<impl View> {"
WITHOUT_CX = "async fn home() -> Result<impl View> {"
BODY = "            <body>(slot)</body>\n"
FOOTER = """            <body>
                (slot)
                <footer>
                    "Version "
                    (env!("CARGO_PKG_VERSION"))
                </footer>
            </body>
"""

# Install the CLI. The reader runs `cargo install topcoat-cli --version 0.12.1`.
# The replay adds --root, so the reader's own tools stay as they are, and
# --target-dir, so the CLI compiles only on the first replay.
run("install-cli", "cargo", "install", "topcoat-cli", "--version", "0.12.1",
    "--root", OUT / "cli", "--target-dir", TARGET / "cli", cwd=OUT)
assert (OUT / "cli/bin/topcoat").exists(), "the chapter says the install gives a topcoat command"
assert (OUT / "cli/bin/cargo-topcoat").exists(), "the chapter says the install gives cargo-topcoat too"
run("topcoat-version", "topcoat", "--version", cwd=OUT)

# Make the project.
run("new", "topcoat", "new", "playtest", "--minimal", cwd=OUT)
assert (WORK / ".git").is_dir(), "the chapter says that topcoat new starts a Git repository"
files = sorted(str(p.relative_to(WORK)) for p in WORK.rglob("*") if p.is_file() and ".git" not in p.parts)
save("files", "\n".join(files) + "\n")
assert files == [".gitignore", "Cargo.toml", "README.md", "src/app.rs", "src/features.rs", "src/main.rs",
                 "styles.css"], "the chapter's folder tree lists these files"
# The starter's files, which the chapter quotes before it changes them.
(OUT / "snapshots/starter").mkdir(parents=True)
for name in ["Cargo.toml", "src/main.rs", "src/app.rs"]:
    shutil.copy(WORK / name, OUT / "snapshots/starter")
os.symlink(TARGET / "site", WORK / "target")
TOOLCHAIN.write_text(PIN)
run("cargo-version", "cargo", "--version")

# Run it. The first build's time is only true when target/tutorial-replay/site
# started out empty.
dev = Dev()
dev.until("dev-first", "ready on http://127.0.0.1:3000")
shoot("01-the-starter", wait="playtest")
assert "playtest" in page(), "the starter's page names the project"
assert 'href="/_topcoat/assets/styles-' in page(), "the chapter says the stylesheet comes from the bundle"
assert (WORK / "target/debug/assets/manifest.toml").exists(), "the chapter says where the bundle goes"
save("starter-html", page())

# Make it the playtest's page. The browser reloads by itself.
replace(APP, TITLE_OLD, TITLE)
replace(APP, HOME_OLD, HOME)
dev.until("dev-rebuild", "ready on http://127.0.0.1:3000")
shoot("01-home", wait="coming soon")
assert "<title>Plus Out playtest</title>" in page()

# Break it on purpose: a page without cx.
replace(APP, WITH_CX, WITHOUT_CX)
dev.until("dev-no-cx", "waiting for changes")
assert "coming soon" in page(), "the chapter says the old page is still served"
replace(APP, WITHOUT_CX, WITH_CX)
dev.until("dev-cx-back", "ready on http://127.0.0.1:3000")
assert "coming soon" in page()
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
             "src/main.rs", "src/app.rs", "src/features.rs"]:
    print(name, "matches the step folder:", (WORK / name).read_text() == (STEP / name).read_text())

# Make it yours, both answers, then put the file back.
kept = APP.read_text()
replace(APP, BODY, FOOTER)
passes("challenge-footer-fmt", "topcoat", "fmt", "--check")
passes("challenge-footer-clippy", "cargo", "clippy")
dev = Dev()
dev.until("challenge-footer-dev", "ready on http://127.0.0.1:3000")
assert "<footer>Version 0.1.0</footer>" in page(), "the answer says the footer shows the version"
dev.stop()
APP.write_text(kept)
dev = Dev(port=4000)
dev.until("challenge-port", "ready on http://127.0.0.1:4000")
assert "coming soon" in page(port=4000)
dev.stop()
