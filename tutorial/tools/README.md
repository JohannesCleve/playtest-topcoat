# Tools that check the tutorial

These scripts make sure every command, output, step folder and picture in a chapter comes from a real run. Run them from the repository's root. They need:

- Python 3 and Node, with nothing installed from npm or PyPI
- Google Chrome, for the pictures, at `/Applications/Google Chrome.app` or wherever `CHROME` points
- the Rust toolchain that the step folders' `rust-toolchain.toml` names
- the crates of `topcoat-cli` and of every step folder in Cargo's cache, because everything runs with Cargo offline
- port 3000 free, and port 4000 for chapter 1, because the replays run the dev server there
- `curl`, which chapter 2 runs
- a connection to the internet the first time chapter 3 is replayed. Its build script downloads the Tailwind CLI, once for the site and once more for `cargo clippy`, and the dev server downloads Fredoka's font files. Later runs find them in `target/tutorial-replay/site`.

## Check chapters

```bash
tutorial/tools/check.sh
```

`check.sh` checks every chapter. Give it chapter numbers, such as `tutorial/tools/check.sh 03`, to check only those. For each chapter it:

1. checks the prose with `check_prose.py`
2. redraws the chapter's diagrams and compares them with `tutorial/images/`
3. replays the chapter, and fails when the reader's files differ from the step folder
4. checks the chapter's code blocks and outputs with `check_chapter.py`
5. compares the replay's pictures with `tutorial/images/`. A difference is only reported, because another Chrome or another set of fonts draws other pixels.

Every chapter has a replay, chapter 1 included. A chapter without one fails.

Outputs go to `target/tutorial-out/NN/`. The site's build for the replays is kept in `target/tutorial-replay/site`, and the Topcoat CLI's in `target/tutorial-replay/cli`, so each compiles only once. On an M1 Pro, the first replay of chapter 1 compiled the CLI in about a minute and the site in about 15 seconds. Delete `target/tutorial-replay/site` to time a reader's first build of the site.

## What each file does

- `replay_NN.py REPO OUT [--write-step]` replays chapter NN. Chapter 1's replay installs the CLI into `OUT/cli` and makes the project at `OUT/playtest` with `topcoat new`. Every later replay installs the CLI the same way, from the build chapter 1 keeps, then copies the previous chapter's step folder there and runs `git init` in it. The copy gets new timestamps, because the build folder is shared with earlier runs from other folders, and Cargo would otherwise keep a binary that looks for its assets in one of those. The copy must be a Git repository of its own, as the reader's folder is: the dev server reads `.gitignore` files upward until it meets a repository, and this repository's `.gitignore` leaves out `target/`, where the copy sits. It applies every snippet of the chapter in order, and runs every command the chapter runs. Each command's output goes to `OUT/NN-name.txt`, with the work folder written as `/path/to/playtest`. A replay may also keep the source files of a stage in `OUT/snapshots/<stage>/`, such as the starter's files before chapter 1 changes them. With `--write-step` it writes the finished project to the chapter's step folder. Without it, it prints a line `<file> matches the step folder: True` or `False` for each file it compares, and `check.sh` fails on any `False`.
- `check_chapter.py CHAPTER REPLAY OUT STEP [--allow FIRST_LINE ...]` checks that every `rust`, `toml`, `css`, `html`, `sh` and `sql` block of a chapter appears in one of the replay's strings, the step folder or a snapshot, that every line of a `text` block appears in an output, and that every `json` block holds the same data as one line of an output, however it's laid out. It treats build times and log times as equal. `--allow` skips blocks no replay can produce, such as a folder tree, by their first line. `check.sh` lists each chapter's allowed blocks.
- `check_prose.py CHAPTER ...` finds em and en dashes, American spellings and -ise forms in the prose, outside code and links.
- `shot.mjs URL OUT.png [--wait TEXT] [--height PIXELS] [--run JS | --then TEXT]...` takes a picture of a page. It starts Chrome without a window and with a profile of its own, opens the page 800 pixels wide in the light colour scheme, reloads it until its text holds `TEXT`, waits for its web fonts, and saves it at twice its size. Before the picture, each `--run` evaluates JavaScript in the page, such as a click on a star or typing into a box, and each `--then` waits until the page holds a text, such as after a form sends the browser to another page. It prints the page's title and text as JSON, with the value of each `--run` under `ran`, so a replay can check what the picture shows and what the page did.
- `make_diagrams_NN.py OUT_DIR` draws chapter NN's diagrams as SVG. The palette and fonts are in [STYLE.md](../STYLE.md). Two runs give the same bytes, so `check.sh` can compare them with `tutorial/images/`.

Pip's eight pictures, `tutorial/images/pip-<mood>.svg`, are copies from the Plus Out in Bevy repository, where they are cut from one sheet. A new mood is drawn there first, then copied here.

## Write the replay for a new chapter

Copy the newest replay and keep its helpers:

- `edit(path, anchor, new)` puts new code after an anchor that occurs exactly once, or before it with `before=True`. `replace(path, old, new)` swaps text that occurs exactly once. Both stop the replay when the text isn't there, so a snippet that no longer fits fails loudly.
- `run(name, *command)` runs a command in the work folder and saves its output.
- `passes(name, *command)` does the same, and stops the replay when the command fails or prints a warning. Use it where the chapter says a command ends well.
- `Dev(port)` starts `topcoat dev` in the background. `dev.until(name, text)` waits until the dev server prints `text`, such as `ready on http://127.0.0.1:3000` after a build or `waiting for changes` after a failed one, and saves what it printed since the last save. `dev.stop()` stops it as Ctrl+C would.
- `fetch(path)` returns a page's status and HTML, so the replay can check what the chapter says about it. `head(path)` returns the tags of a page's `<head>`, one to a line, as a chapter shows them.
- `formatted(stage)` stops the replay when `cargo fmt --check` or `topcoat fmt --check` would change a file. Call it after each stage, so that every snippet is shown as the formatters leave it, not only the last one.
- `shoot(name, path, wait, height)` takes a picture of a page with `shot.mjs` and saves `OUT/name.png`, with the page's title and text in `OUT/NN-name.txt`. Name a picture the chapter shows `NN-name`, and one that is only for you to look at `x-name`. From chapter 7 on, `shoot` also takes `--run` and `--then` actions, and returns what the page showed, with the value of each `--run`.

Then write the chapter's steps as edits, in the chapter's order:

1. Keep each snippet as a string in the replay, written exactly as the chapter shows it, so `check_chapter.py` finds it.
2. Run what the chapter runs, right where the chapter runs it. Use the saved outputs in the chapter.
3. Replay each break-it-on-purpose experiment and each Make it yours answer too, and put the files back afterwards.
4. Name every picture `NN-name.png`, so `check.sh` compares it with `tutorial/images/`. Copy a new picture into `tutorial/images/` by hand.
5. Add the chapter's allowed blocks to `allowed()` in `check.sh`, if it has any.

Run the replay with `--write-step` once the chapter is done, and then `check.sh NN`. Run it twice to be sure the pictures don't change between runs.
