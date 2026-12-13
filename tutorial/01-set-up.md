---
title: Set up
chapter: 1
part: First pages
description: Install Topcoat's tools, make the site and see its first page in your browser.
endsWith: A Topcoat site that shows the playtest's home page at http://127.0.0.1:3000 and rebuilds itself whenever you save
minutes: 30
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/01-set-up
---

# 1. Set up

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Hi! I'm Pip, and I'm your teacher for this series. Plus Out has players now, and they have opinions! This time we build them a place to share those, and we build it in Rust.

Over this series we build a playtest site for Plus Out, the puzzle game from the series [Plus Out in Bevy](https://johannescleve.com/tutorials/plus-out/). A **playtest** is a session where people play an unfinished game and say what they found, so that its maker can fix and improve it. The site gives those people a place to say it. They pick one of the game's boards, such as board 3, and leave a note with a rating from one to five stars. Other players can press Me too on a note they agree with. The game's maker signs in, reads the notes and marks what happens to each one. This is where we're heading:

![A sketch of the finished site in a browser window. The address bar reads 127.0.0.1:3000/boards/3, and its first part, 127.0.0.1:3000, is lime. The site's name at the top left, Plus Out playtest, is lime too, because the site and its name are what this chapter builds. At the top right are two links, Boards and Sign in. Down the left side is a list of five boards, Board 1 to Board 5, with Board 3 selected. The rest of the page shows Board 3. Under its name are three buttons, Newest, Most stars and Open only, with Newest selected. Three notes follow, each with its text, a row of five stars and a Me too button. The taps you get on this board feel one too few has 2 stars, 4 Me toos and the label Planned. Love the sound when the last tile goes dark! has 5 stars and 2 Me toos. The hint ring stayed on after I pressed Undo has 3 stars, 1 Me too and the label Fixed. Under the notes is a form called Leave a note, with a text field and five empty stars. A caption under the window says that lime marks what this chapter builds.](images/01-the-site.svg)

The site has four parts:

- The boards, one for each board of the game.
- The notes on a board, each with its stars and a Me too button.
- A bar of buttons that sorts a board's notes and hides the ones that are done.
- The maker's own pages, behind a sign-in, where each note gets a label such as Planned or Fixed.

The picture is a sketch. The series grows one piece at a time, and each piece gets its details in its own chapter. We build the site with Topcoat, a web framework for Rust. This first chapter installs Topcoat's tools, makes the project and shows its first page in your browser.

**You will end with** a Topcoat site that shows the playtest's home page at http://127.0.0.1:3000 and rebuilds itself whenever you save.

## Before you start

You need four things for this series:

- Rust on your machine. Chapter 1 of Plus Out in Bevy shows how to [install Rust](https://johannescleve.com/tutorials/plus-out/01-set-up/#install-rust).
- Enough Rust to read structs, enums, traits, closures and `async fn`. The guide [Rust for Bevy](https://johannescleve.com/guides/rust-for-bevy/) covers all but the last. Its examples come from a game, but the Rust is the same.
- The ideas Topcoat is built on: requests, pages, layouts and components. The guide [How Topcoat thinks](https://johannescleve.com/guides/how-topcoat-thinks/) explains them, and the web itself, in about 35 minutes. Read it first. When a chapter uses one of its ideas, I remind you of it in a sentence and link to the place that explains it.
- A web browser.

You don't need Bevy, and you don't need to have played Plus Out.

> ![Pip, calm](images/pip-calm.svg)
>
> **Pip:** Never built a website? That's fine. I'll say what each part of the site is for when we build it.

## Install Topcoat's tools

Topcoat comes with a **CLI**, a command line interface: a program you use by typing commands in a terminal. It makes new projects, runs your site while you work on it and formats your code. Install it with `cargo`:

```bash
cargo install topcoat-cli --version 0.12.1
```

`cargo` downloads the CLI's code and every crate it uses, compiles them and puts the result in `~/.cargo/bin`, where your terminal finds it. On my laptop that took about a minute. It ends like this:

```text
  Installing topcoat-cli v0.12.1
...
    Finished `release` profile [optimized] target(s) in 51.40s
...
   Installed package `topcoat-cli v0.12.1` (executables `cargo-topcoat`, `topcoat`)
```

It installed two commands. `topcoat` is the one this series uses. `cargo-topcoat` is the same program, which lets you type `cargo topcoat` instead, if you prefer. Check that your terminal finds it:

```bash
topcoat --version
```

```text
topcoat 0.12.1
```

`--version 0.12.1` asks for the release this series is written for. Topcoat hasn't reached version 1.0, and its README warns that it may change in ways that break your code. Every chapter says which version it was checked with.

## Make the project

Go to the folder where you keep your projects, and let `topcoat` make a new one:

```bash
topcoat new playtest --minimal
cd playtest
```

```text
◆  Created playtest
│
◇  Initialized a Git repository
│
├  Next steps ──╮
│               │
│  cd playtest  │
│  topcoat dev  │
└───────────────╯
```

`topcoat new` makes a folder with a small site in it:

```text
playtest/
├── .gitignore
├── Cargo.toml
├── README.md
├── styles.css
└── src/
    ├── app.rs
    ├── features.rs
    └── main.rs
```

It also starts a Git repository in the folder, with a `.gitignore` that leaves out `target`, the folder where `cargo` keeps everything it builds.

Next, pin the Rust version, so that your compiler says exactly what mine says. Create a file called `rust-toolchain.toml` in the `playtest` folder:

```toml
[toolchain]
channel = "1.100.1"
components = ["rustfmt", "clippy"]
```

`rustup` reads this file every time you run `cargo` in this folder. `channel` names the **toolchain** to use, which is one release of Rust's tools. If Rust 1.100.1 isn't on your machine yet, `rustup` downloads it first, together with `rustfmt`, which formats code, and `clippy`, which points out mistakes. Topcoat needs Rust 1.99 or newer. Check that the pin works:

```bash
cargo --version
```

```text
cargo 1.100.1 (3acc79c0c 2026-11-05)
```

### What does `--minimal` leave out?

Without `--minimal`, `topcoat new` asks you a few questions first. Should paths come from the module tree? Which database, if any? How should pages react in the browser? Do you want Topcoat UI's ready-made components, Tailwind, icons, a font and a small todo example? `--minimal` answers them all at once. It keeps paths from the module tree, which this series uses, and says no to everything else, so the project starts with nothing but pages. This series adds each part in the chapter that needs it: Tailwind and Topcoat UI in chapter 3, a database in chapter 4 and pages that react in chapter 7.

## What's in the project

Before you run anything, have a look at what `topcoat new` wrote. Open `Cargo.toml`:

```toml
[package]
name = "playtest"
version = "0.1.0"
edition = "2024"

[dependencies]
tokio = { version = "1.51.1", features = ["macros", "rt-multi-thread"] }
topcoat = { version = "0.12.1", default-features = false, features = ["asset", "discover", "router", "serve", "view"] }

# Speed up compilation while keeping file and line numbers in error backtraces.
[profile.dev]
debug = "line-tables-only"

# Speed up compilation by skipping debug information for dependencies.
[profile.dev.package."*"]
debug = false
```

- `tokio` is the async runtime that runs your site's `async fn`s. How Topcoat thinks explains it under [Async in one page](https://johannescleve.com/guides/how-topcoat-thinks/#async-in-one-page).
- `topcoat` is the framework. Its `features` list picks the parts of Topcoat to compile. A **feature** is an optional part of a crate that you switch on in `Cargo.toml`. `default-features = false` switches off everything Topcoat would bring by default, and the list switches back on five parts: `view` writes HTML, `router` sends each request to the right page, `serve` is the web server, `asset` serves files such as the stylesheet, and `discover` lets the router find every page and layout on its own, so you never list them by hand. Later chapters add more.
- A **profile** is a set of build settings. `[profile.dev]` is the one `cargo build` and `topcoat dev` use. Its two settings leave out most of the debug information the compiler would write, so builds are faster. The comment above each one says what it does.

Open `src/main.rs`:

```rust
mod app;
mod features;

#[tokio::main]
async fn main() {
    topcoat::start(app::router()).await.unwrap();
}
```

`#[tokio::main]` starts Tokio and runs `main` on it. `topcoat::start` takes the site's router and serves it until you stop the program. It listens at the address `127.0.0.1`, port 3000, unless the environment variables `HOST` and `PORT` say otherwise.

Open `src/app.rs`. It holds the router, a layout and a page:

```rust
/// Builds the application's router.
pub fn router() -> Router {
    // The pages and layouts of this module and its submodules, with paths derived
    // from the module tree.
    module_router!()
        .assets(AssetBundle::load().unwrap())
        .build()
}
```

- `module_router!()` makes a router from the module it's in, `app`, and every module inside it. The module `app` answers the path `/`. How Topcoat thinks explains this under [Routes from modules](https://johannescleve.com/guides/how-topcoat-thinks/#routes-from-modules).
- `.assets(AssetBundle::load().unwrap())` loads the site's files, such as the stylesheet, from the folder where the build put them, so the router can serve them.

Below the router is the layout `root`. It writes the HTML document around every page:

```rust
#[layout]
async fn root(cx: &Cx, slot: Slot<'_>) -> Result<impl View> {
    Ok(view! {
        <!DOCTYPE html>
        <html lang="en">
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1">
                <title>"playtest"</title>
                <link rel="stylesheet" href=(asset!("styles.css"))>
                topcoat::dev::script()
            </head>
            <body>(slot)</body>
        </html>
    })
}
```

- `<title>` is the name the browser shows in its tab.
- `href=(asset!("styles.css"))` links the stylesheet. `asset!` checks that `styles.css` exists, and gives the address where the site serves it.
- `topcoat::dev::script()` helps while you work on the site. This chapter shows what it does once the site runs.
- `(slot)` is where the page goes.

Last comes the page `home`, which fills the slot:

```rust
#[page]
async fn home(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <main>
            <h1>"playtest"</h1>
            <p>
                "Edit "
                <code>"src/app.rs"</code>
                " and save to see your changes."
            </p>
        </main>
    })
}
```

How Topcoat thinks explains [pages](https://johannescleve.com/guides/how-topcoat-thinks/#pages) and [layouts](https://johannescleve.com/guides/how-topcoat-thinks/#layouts), and the `view!` macro that writes their HTML.

`src/features.rs` is empty but for a comment. It's where the site's own logic will live, such as the boards and their notes, apart from the pages that show them. `styles.css` is a small stylesheet, and chapter 3 replaces it.

## Run it

Start the site:

```bash
topcoat dev
```

`topcoat dev` runs a **dev server**. It builds the site, bundles its assets and serves it, then does it all again whenever you save a file. The first build downloads and compiles Topcoat, Tokio and every crate they use. On my laptop the compiling took about 15 seconds. Then the dev server says where to find the site:

```text
  topcoat dev server
...
  watching for file changes...
...
  ready on http://127.0.0.1:3000
```

Open http://127.0.0.1:3000 in your browser:

![The starter page in a browser, on a white background in a plain sans-serif font. A large bold heading says playtest. Under it, a line says Edit src/app.rs and save to see your changes, with src/app.rs in a monospaced font.](images/01-the-starter.png)

That's the page `home`, inside the layout `root`. The starter's stylesheet follows your computer's light or dark mode, so your page may be dark where mine is white.

Leave the dev server running in its terminal. You stop it with Ctrl+C. In your terminal it also prints a line that says press r to reload. Pressing `r` there builds the site again and restarts it, even when no file changed.

### Why 127.0.0.1?

`127.0.0.1` is **localhost**: your own computer, as seen from itself. A server that listens there can only be reached from the same computer, which is what you want while you work. Port 3000 picks one of the many servers a computer can run at once. Chapter 12 puts the site on the internet, where it listens on an address that other computers can reach.

## Make it the playtest's page

Now make the page your own. In `src/app.rs`, find the `<title>` line in the layout, and give the site its name:

```rust
                <title>"Plus Out playtest"</title>
```

Then replace the `<main>` element in the page `home` with this one:

```rust
        <main>
            <h1>"Plus Out playtest"</h1>
            <p>
                "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
            </p>
            <p>"A page for every board is coming soon."</p>
        </main>
```

- `<title>` sits in the layout, so every page gets the same title.
- Text in `view!` goes in quotes. A long line of text can sit on its own line inside its element, as the first `<p>` shows.

Save the file, and watch the browser. You don't reload it yourself. A few seconds later, the page changes:

![The playtest's home page in a browser, on a white background in a plain sans-serif font. A large bold heading says Plus Out playtest. Under it are two lines: Played Plus Out? Leave a note about what was fun, what was hard and what broke. A page for every board is coming soon.](images/01-home.png)

The browser's tab says Plus Out playtest too. In the terminal, the dev server printed its ready line once more:

```text
  ready on http://127.0.0.1:3000
```

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Your site has a name and a page of its own! Everything we build from here goes on that page, or on pages beside it.

### Why does the page reload by itself?

Because of one line in the layout:

```rust
                topcoat::dev::script()
```

`topcoat::dev::script()` is a component that Topcoat brings along. When the site runs under `topcoat dev`, it adds a small script to every page. The script keeps a connection open to the dev server, and when a new build is ready, it tells the browser to reload. It also shows a small floating indicator while the site rebuilds, and when a build fails. When the site runs on its own, without the dev server, the component writes nothing at all.

<details class="deeper">
<summary>Go deeper: what the dev server does when you save</summary>

The dev server watches your project's files. When one changes, it:

1. builds the site, as `cargo build` would
2. bundles its assets, as `topcoat asset bundle` would, into `target/debug/assets`
3. stops the site that was running, and starts the new build on the same port
4. tells every browser that shows the site to reload.

The bundle holds each asset under a name made from its contents, such as `styles-febf4a331db9519b.css`, and `AssetBundle::load()` reads it from that folder. How Topcoat thinks explains why under [Assets and the bundle](https://johannescleve.com/guides/how-topcoat-thinks/#assets-and-the-bundle).

When the build fails, the dev server skips the last three steps. The site that was already running keeps running, so your browser still shows the last page that built.

</details>

## When a build fails

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** The page `home` never uses its `cx`, so I once tidied it away. Try it! Change `async fn home(cx: &Cx)` to `async fn home()`, and save.

The dev server tries to build, and stops:

```text
  build failed

error: expected `cx: &Cx` as the first parameter
  --> src/app.rs:36:14
   |
36 | async fn home() -> Result<impl View> {
   |              ^^

  previous build still running; waiting for changes...
```

Every page, layout and component in Topcoat takes the request's context, `cx: &Cx`, as its first parameter, even when it doesn't use it. The `#[page]` macro checks that, and points at the empty parameter list. How Topcoat thinks explains the context under [Pages](https://johannescleve.com/guides/how-topcoat-thinks/#pages).

Look at the last line, and at your browser. The page is still there, because the dev server keeps the last good build running while you fix the error. Put the `cx: &Cx` back and save. The ready line appears again:

```text
  ready on http://127.0.0.1:3000
```

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat:

```bash
cargo fmt
topcoat fmt
cargo clippy
```

`cargo fmt` formats your Rust, but it leaves the inside of a macro such as `view!` alone. `topcoat fmt` formats that part. Both leave your files as they are now. `cargo clippy` ends without a warning:

```text
    Checking playtest v0.1.0 (/path/to/playtest)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 5.60s
```

Then commit your work:

```bash
git add .
git commit -m "Set up the playtest site"
```

## Make it yours

Two small challenges to try on your own. Chapter 2 works the same with or without them.

1. **The version at the bottom.** Show the site's version, from `Cargo.toml`, in a `<footer>` at the bottom of every page. The macro `env!("CARGO_PKG_VERSION")` gives the version as a `&str` while the code compiles.
2. **Another port.** Run the dev server on port 4000, without changing any code. `topcoat dev` reads the same environment variables as `topcoat::start`.

<details>
<summary>Show the answers</summary>

1. In the layout, replace the `<body>` line with these lines:

   ```rust
               <body>
                   (slot)
                   <footer>
                       "Version "
                       (env!("CARGO_PKG_VERSION"))
                   </footer>
               </body>
   ```

   A value in parentheses goes into the page as text. The footer sits in the layout, so every page now ends with Version 0.1.0.

2. Set `PORT` for one run of the command:

   ```bash
   PORT=4000 topcoat dev
   ```

   ```text
     ready on http://127.0.0.1:4000
   ```

   In PowerShell on Windows, run `$env:PORT = "4000"` first, then `topcoat dev`.

</details>

Chapter 2's pictures show the page without a footer. If you added one, take it out again, so that your site matches them.

## Recap

- A playtest is a session where people play an unfinished game and say what they found. This series builds a site where they say it: boards, notes with stars, a Me too button and the maker's own pages.
- Topcoat's CLI makes projects, runs them and formats them. `topcoat new --minimal` made a project with nothing but pages, and `rust-toolchain.toml` pins its toolchain.
- Topcoat's features pick the parts of it to compile, and the `dev` profile keeps builds fast.
- `main.rs` starts the site, and `app.rs` holds its router, its layout and its page.
- The dev server builds, bundles and serves the site, and rebuilds it on every save. When a build fails, the last good build keeps running.
- The site listens on localhost, `127.0.0.1`, which only your own computer can reach.

The finished code for this chapter is in [`steps/01-set-up`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/01-set-up). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** One page, and it promises boards that aren't there yet. In the next chapter the site gets more pages, a layout they all share and links between them.
