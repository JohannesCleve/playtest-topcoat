---
title: Ship it
chapter: 12
part: Online
description: Move to Postgres, and put the site on the internet with Laravel Cloud.
endsWith: The site on Postgres, a release build that brings its own assets, and the site on the internet with Laravel Cloud
minutes: 60
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/12-ship-it
---

# 12. Ship it

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Players leave notes, and the game's maker sorts them into fixed, planned and won't fix. Only one thing is missing: the site runs on your computer, and the players aren't on your computer. Today it moves out!

The site keeps its notes in a file, `playtest.db`, in the project's folder. A host such as Laravel Cloud starts each new version of the site in a fresh copy and throws the old copy away, files and all, so a file the site writes would be gone with every new version. And when a busy site runs in two copies at once, each would have a file of its own. So the notes move to a database that runs as a program of its own: Postgres. First Postgres runs on your computer, and the site's migrations, queries and tests learn to speak to it. Then a release build, which brings the site's stylesheet, fonts and script along in a folder of their own. Last, Laravel Cloud builds the site from GitHub and puts it on the internet. This is where the chapter ends, with the release build on your computer:

![The page of board 3, served by the release build on port 8080. The header has the site's name, Plus Out playtest, and links to Boards and About. Below it are the heading Board 3, the line Tier TIDE, five empty stars, the note box with 0 of 500 bytes under it and the Leave the note button. Then the switch with Newest, Most agreed and Fewest stars, beside a Find a word box. One note follows, with five stars, the text Board 3 is my favourite so far. The last tap is so satisfying., and a Me too: 0 button](images/12-release.png)

**You will end with** the site on Postgres, a release build that brings its own assets, and the site on the internet with Laravel Cloud.

## Postgres on your computer

A **database server** is a program that keeps the data and answers queries from other programs, over the network. SQLite lives inside the site's own program. Postgres runs on its own, and the site connects to it with an address. Most hosts offer Postgres, Laravel Cloud included.

Install it. On macOS, with Homebrew:

```bash
brew install postgresql@18
brew services start postgresql@18
```

On Linux and Windows, [postgresql.org](https://www.postgresql.org/download/) has the packages and installers. Homebrew's Postgres knows you by your login name. On Linux, the packages make a user called `postgres` instead, and `sudo -u postgres createuser --superuser $USER` makes one with your name. On Windows, the installer makes the user `postgres` with a password you choose. Run `createdb -U postgres playtest` below, and write the address in the next step as `postgres://postgres:yourpassword@localhost/playtest`.

If the dev server is running, stop it with Ctrl+C. This chapter changes too much at once for it to keep up. Then make the site's database:

```bash
createdb playtest
```

It prints nothing when it works. Your notes so far were tests, so the new database starts empty, and the old file can go:

```bash
rm playtest.db*
```

## The database's address

Until now, `main` named the database file in its code. On a host, the database is somewhere else, with a password in its address, and the host gives the program that address in an **environment variable**: a name and a value that a program gets from whoever starts it. Topcoat already reads two, `HOST` and `PORT`, for the address it listens on.

On your computer, a file called `.env` holds the variables instead. Make it in the project's folder, next to `Cargo.toml`:

```sh
DATABASE_URL=postgres://localhost/playtest
```

The address says: Postgres, on this computer, the database called `playtest`. With no user in it, Postgres takes your login name.

A `.env` file stays on its computer, because on a host it would hold a password. In `.gitignore`, replace the line `/playtest.db*`, which has nothing left to ignore, with `/.env`.

Now the crates. In `Cargo.toml`, add dotenvy, and swap SQLite for Postgres in sqlx's features:

```toml
bcrypt = "0.19.3"
dotenvy = "0.15.7"
serde = { version = "1.0.230", features = ["derive"] }
sqlx = { version = "0.9.1", default-features = false, features = ["macros", "migrate", "postgres", "runtime-tokio", "tls-rustls"] }
```

- `dotenvy` reads `.env` files. sqlx uses it itself, so it's in `Cargo.lock` already.
- `postgres` takes the place of `sqlite`.
- `tls-rustls` lets sqlx encrypt its connection with **TLS**, the encryption behind HTTPS. On your computer the connection never leaves it, but Laravel Cloud's database is out on the internet, and what travels to it should be encrypted. rustls is a TLS library written in Rust, and it brings Mozilla's list of the certificate authorities that Firefox trusts. Your own Postgres doesn't do TLS, and sqlx carries on without it, because its default is to prefer TLS, not to demand it.

## Migrations for Postgres

SQLite is relaxed about types. Postgres is strict, and so is sqlx when it reads Postgres's values into Rust. An `INTEGER` in Postgres has 4 bytes, so it reads into an `i32`, and the site's numbers are `i64`s. The migrations need Postgres's words.

In `migrations/0001_boards.sql`, the board's number becomes a `BIGINT`:

```sql
CREATE TABLE boards (
    number BIGINT PRIMARY KEY,
    tier TEXT NOT NULL
);
```

`migrations/0002_notes.sql` changes in three lines:

```sql
-- The notes that players leave on the boards. The database numbers them.
CREATE TABLE notes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    board BIGINT NOT NULL REFERENCES boards (number),
    body TEXT NOT NULL
);
```

In `migrations/0003_stars.sql`:

```sql
ALTER TABLE notes ADD COLUMN stars BIGINT;
```

In `migrations/0004_me_too.sql`:

```sql
ALTER TABLE notes ADD COLUMN me_too BIGINT NOT NULL DEFAULT 0;
```

And in `migrations/0005_maker.sql`, the two tables become:

```sql
CREATE TABLE maker (
    id BIGINT PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);

-- The maker's sessions: the hash of each session's token, and when the
-- session ends, in seconds since 1970.
CREATE TABLE sessions (
    token_hash BYTEA PRIMARY KEY,
    expires_at BIGINT NOT NULL
);
```

- `BIGINT` has 8 bytes, the same as an `i64`.
- `GENERATED ALWAYS AS IDENTITY` has Postgres number the notes, 1, 2, 3 and on. In SQLite, `INTEGER PRIMARY KEY` did that by itself.
- `BYTEA` holds bytes, as `BLOB` did.
- `0006_status.sql` works in Postgres as it is.

### Is it all right to change old migrations?

Only because the database is new. sqlx keeps a checksum of every migration it has run, in the `_sqlx_migrations` table, and stops with an error when the file of one it ran has changed since. A database that has run these files would refuse them now. Postgres hasn't run any of them yet, so it runs the new versions from the start.

## PgPool and numbered placeholders

The pool of connections changes type. In `src/db.rs`, `src/main.rs`, `src/app.rs` and the three files in `src/features`, replace every `SqlitePool` with `PgPool`. Your editor's find and replace does it in one go.

In `main`, the address comes from the environment now. Replace the line `let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();` with these:

```rust
    let url = dotenvy::var("DATABASE_URL")
        .expect("DATABASE_URL is set neither in the environment nor in .env");
    let db = db::connect(&url).await.unwrap();
```

`dotenvy::var` reads a variable from the environment, or from `.env` when the environment doesn't have it. On your computer the address comes from `.env`, and on a host from the host. Without either, the site can't start, and `expect` says why.

SQLite writes every placeholder as `?`. Postgres numbers them, `$1`, `$2` and on, in the order of the binds. In `src/features/boards.rs`:

```rust
    sqlx::query_as("SELECT number, tier FROM boards WHERE number = $1")
```

In `src/features/notes.rs`, four queries change. The one in `on_board`:

```rust
         WHERE board = $1 AND lower(body) LIKE lower($2) ESCAPE '\\' \
```

And the ones in `add`, `agree` and `set_status`:

```rust
    sqlx::query("INSERT INTO notes (board, body, stars) VALUES ($1, $2, $3)")
```

```rust
    sqlx::query_scalar("UPDATE notes SET me_too = me_too + 1 WHERE id = $1 RETURNING me_too")
```

```rust
    let done = sqlx::query("UPDATE notes SET status = $1 WHERE id = $2")
```

In `src/features/maker.rs`, four more:

```rust
        "INSERT INTO maker (id, password_hash) VALUES (1, $1) \
```

```rust
    sqlx::query("INSERT INTO sessions (token_hash, expires_at) VALUES ($1, $2)")
```

```rust
        sqlx::query_scalar("SELECT 1 FROM sessions WHERE token_hash = $1 AND expires_at > $2")
```

```rust
    sqlx::query("DELETE FROM sessions WHERE token_hash = $1")
```

The rest of the SQL works in both. Chapter 9 wrote two queries with Postgres in mind already: `lower()` on both sides of `LIKE`, and `stars IS NULL` first in the sort.

## Tests on Postgres

The tests opened `sqlite::memory:`, a database that lives in memory and disappears with the test. Postgres has no such thing, but sqlx has the next best, a **test database** for each test: `#[sqlx::test]` makes a new database before the test, runs the migrations in it and hands the test a pool. When the test passes, the database goes again. The tests run side by side, so each one needing a database of its own matters: two tests that add notes to the same table would see each other's notes.

In `src/features/maker.rs`, the first test that uses the database starts like this:

```rust
    #[tokio::test]
    async fn knows_the_password() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
```

Make it start like this, with the pool as an argument:

```rust
    #[sqlx::test]
    async fn knows_the_password(db: PgPool) {
```

Do the same with every test that opens `sqlite::memory:`: one more in `maker.rs`, two in `boards.rs` and five in `notes.rs`. `#[sqlx::test]` reads `DATABASE_URL` from `.env` too, and makes its databases next to `playtest` on the same server. [Its documentation](https://docs.rs/sqlx/0.9.1/sqlx/attr.test.html) has the details.

Start the dev server again:

```bash
topcoat dev
```

It runs the migrations in the new database as it starts, as `db::connect` always has. Ask Postgres for the boards. `psql` is Postgres's own command line, as `sqlite3` was SQLite's:

```bash
psql playtest -c "SELECT number, tier FROM boards"
```

```text
 number | tier
--------+------
      1 | TIDE
      2 | TIDE
      3 | TIDE
      4 | TIDE
      5 | TIDE
(5 rows)
```

Now the tests, in your second terminal:

```bash
cargo test
```

```text
---- features::maker::tests::keeps_and_ends_sessions stdout ----

thread 'features::maker::tests::keeps_and_ends_sessions' (958395) panicked at src/features/maker.rs:119:58:
called `Result::unwrap()` on an `Err` value: ColumnDecode { index: "0", source: "mismatched types; Rust type `i64` (as SQL type `INT8`) is not compatible with SQL type `INT4`" }
...
test result: FAILED. 12 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 2.06s
```

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** One test fails, and the site would fail with it: nobody could sign in! Every column is a `BIGINT` now. So where does a 4-byte number come from?

From `has_session`. `SELECT 1` reads no column. It gives the number 1, and Postgres makes a plain number an `INTEGER`, `INT4`. The Rust side asks for an `Option<i64>`, an `INT8`. SQLite would have handed over the 1 either way. Postgres's types caught a mismatch that was there all along.

The question `has_session` asks is yes or no, so let Postgres answer with a `bool`. Replace its body with this:

```rust
    sqlx::query_scalar(
        "SELECT EXISTS (SELECT 1 FROM sessions WHERE token_hash = $1 AND expires_at > $2)",
    )
    .bind(&hash[..])
    .bind(seconds(SystemTime::now()))
    .fetch_one(db)
    .await
```

`EXISTS (...)` is true when the query inside finds a row, and false when it doesn't. It always gives one row, so `fetch_one` takes the place of `fetch_optional`, and the `bool` it reads is the answer itself.

```bash
cargo test
```

```text
test result: ok. 13 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 2.07s
```

## The first note in Postgres

The new database has no password in it yet, so set one, as in chapter 10:

```bash
cargo run -- set-password
```

```text
The maker's new password, from 12 to 72 bytes:
Saved. Sign in at /sign-in.
```

Open `/boards/3` and leave the first note that Postgres keeps: `Board 3 is my favourite so far. The last tap is so satisfying.`, with five stars. Then look:

```bash
psql playtest -c "SELECT id, board, stars, status FROM notes"
```

```text
 id | board | stars | status
----+-------+-------+--------
  1 |     3 |     5 | open
(1 row)
```

Postgres numbered it 1, as the identity column promised.

## A build for the internet

So far every build has been a debug build, quick to make and slow to run. A **release build** is the other way round: `--release` asks the compiler to optimize, which takes longer and makes a faster program. A site on the internet runs as a release build.

The program isn't all of the site, though. Its stylesheet, its fonts and the runtime's script are **assets**, files the browser fetches beside the page. `topcoat dev` gathers them into an asset bundle in a folder called `assets`, next to the program in `target`, and `AssetBundle::load()` looks there. A host keeps the program and leaves `target` behind. So a release build needs its bundle somewhere else, and `topcoat asset bundle` can put it anywhere.

Stop the dev server with Ctrl+C. In `src/app.rs`, replace `.assets(AssetBundle::load().unwrap())` in `router` with a call to a function of your own:

```rust
        .assets(assets())
```

Put the function before `not_found!();`:

```rust
/// The site's assets: the bundle beside the program, where `topcoat dev` puts it,
/// or else the `assets` folder that a release build is bundled into.
fn assets() -> AssetBundle {
    AssetBundle::load()
        .or_else(|_| AssetBundle::load_dir("assets"))
        .expect("no asset bundle beside the program or in ./assets")
}
```

- `AssetBundle::load()` still comes first, so `topcoat dev` works as before.
- `or_else` runs only when `load()` fails, and `load_dir("assets")` reads the `assets` folder in the folder the program runs in.

The bundle is made from the program, so it doesn't belong in Git either. Add `/assets` to `.gitignore`, after `/.env`. Then build:

```bash
topcoat asset bundle --release --out assets
```

```text
bundled assets into assets
```

It builds the release program first, which takes a few minutes the first time. Then it reads which assets the program asks for and writes them, with a list of them called the manifest:

```bash
ls assets
```

```text
...
manifest.toml
...
```

Each file's name holds a hash of what's in it, as in `tailwind-f98f2d3f11525986.css`. A new stylesheet gets a new name, so a browser never keeps an old one by mistake. The manifest says which file holds which asset, and the stylesheet holds the classes this build's pages use, so a program and its bundle belong together. Topcoat's documentation says to deploy them from the same build.

Now run the release program, the way a host runs it:

```bash
HOST=:: PORT=8080 target/release/playtest
```

- `HOST=:: PORT=8080` sets two environment variables for this one command. Topcoat reads them in `topcoat::start`.
- `::` stands for every address the computer has, IPv6 and, on most systems, IPv4 too. Laravel Cloud checks a new version over IPv6 before it sends it visitors, so the site must listen there.

In PowerShell on Windows, run `$env:HOST = "::"` and `$env:PORT = "8080"` first, then `target\release\playtest.exe`.

It prints nothing, and waits for requests. Open `http://localhost:8080/boards/3`: the same site, styled and with its font, and the note from Postgres. Stop it with Ctrl+C.

<details class="deeper">
<summary>Go deeper: what --release changes</summary>

Cargo builds with a profile, a set of settings for the compiler. Every build so far said `dev` profile in its last line, and `--release` picks the `release` profile. Three differences matter most:

- The optimization level goes from 0 to 3. The compiler spends longer on the code, and the program runs faster.
- Debug information is left out, so the program is smaller, and a debugger has less to show.
- Overflow checks are off. In a debug build, an `i64` that grows past its largest value stops the program with a panic. In a release build, it wraps round to the smallest value instead.

You can change any of them in `Cargo.toml`. [Cargo's reference on profiles](https://doc.rust-lang.org/cargo/reference/profiles.html) lists every setting and its default.

</details>

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** A program, a folder of assets and a database address. That's everything the site needs, and you could run it on any computer!

## On Laravel Cloud

Laravel Cloud runs sites for you: it builds them from GitHub, runs them, gives them an address with HTTPS and runs their database. It started with Laravel, a PHP framework, and runs Rust programs too. You need a GitHub account and a Laravel Cloud account. Laravel Cloud costs money: its Starter plan is $5 a month, which includes $5 of usage that the site and its database draw on, and the first month is free. Check [its pricing page](https://laravel.com/cloud/docs/pricing) before you sign up. On the Starter plan, the site and its database scale to zero: while nobody visits, they sleep and use none of the $5, and the first visit wakes them again.

The steps follow Laravel Cloud's own guide for Rust. Its dashboard changes now and then, so when a button here doesn't match, [the guide](https://laravel.com/cloud/docs/deploy-guides/rust) has the current one.

1. Push the project to GitHub. Commit your work first:

   ```bash
   git add .
   git commit -m "Move to Postgres and build for release"
   ```

   Then make a new repository on GitHub, with nothing in it, and push to it with the commands GitHub shows. `Cargo.lock` goes along, so Laravel Cloud builds with the same crate versions as you. `.env` and `assets` stay behind.

2. Make the application. In Laravel Cloud's dashboard, choose + New application, then Continue with GitHub, and let it see your repository. Pick the repository, give the application a name and pick a region near your players, then choose Create application. Laravel Cloud finds `Cargo.toml`, knows the site is Rust, and finds the program to run, `playtest`.

3. Change the build command. In the environment's settings, the Deployments section has the build command, `cargo build --release`. That builds the program but not its assets. Replace it with:

   ```bash
   cargo install topcoat-cli --version 0.12.1 --locked --root /tmp/topcoat && /tmp/topcoat/bin/topcoat asset bundle --release --out assets
   ```

   It installs the Topcoat CLI, the same version as yours, then makes the release build and its bundle, as you did. Laravel Cloud copies the program to `/var/www/bin` and runs it from the project's folder, where `assets` is. The CLI goes to `/tmp`, outside the project, because Tailwind reads every file in the project that `.gitignore` doesn't leave out, as in chapter 3. In the CLI it would find the class names of all of Topcoat UI, and the stylesheet would be three times as big. Building the CLI takes a few minutes on every deploy, and a build may take 15 minutes at most.

4. Set `HOST`. In the environment's settings, add the environment variable `HOST`, with the value `::`. Laravel Cloud sets `PORT` itself, to 3000 unless you change it.

5. Add the database. On the environment's canvas, choose Add database, and make a new Laravel Serverless Postgres database in the same region as the site. Laravel Cloud gives the site its address as `DATABASE_URL`, the name `main` already reads.

6. Deploy. Press Deploy. When it's done, the environment has an address that ends in `.laravel.cloud`, with HTTPS. The site runs its migrations as it starts, so the boards are there on the first visit. From now on, every push to the environment's branch deploys the site again.

7. Set the maker's password. The new database has no password either. In the environment's Commands tab, choose Open console, and run the program with its second job:

   ```bash
   playtest set-password
   ```

   Type the password, and sign in at `/sign-in` on the new address.

Send the address to your players. The playtest is open!

### Why does every deploy start the site from nothing?

So that every copy of the site is the same. Laravel Cloud builds the site once per deploy, from what's in Git, and starts as many copies of that build as the visitors need, or none while nobody comes. Whatever one copy writes next to the program is lost when it stops, and the other copies never see it. That's why the notes live in Postgres, and why the assets come from the build and never from a copy's own files.

## Tidy up

Run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all thirteen tests pass, now on Postgres:

```text
test result: ok. 13 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 2.04s
```

If anything changed, commit it and push. Laravel Cloud deploys it.

## Make it yours

Two small challenges to try on your own. They are the last ones, so the site works the same with or without them.

1. **Are you up?** A page at `/up` that answers `ok` while the site can reach its database. Hosts and monitoring services can check it.
2. **Still to do.** The inbox's heading says how many notes are still open, such as `Inbox · 1 open`.

<details>
<summary>Show the answers</summary>

1. Make `src/app/up.rs`:

   ```rust
   //! The address that says whether the site is up.

   use topcoat::{Result, context::Cx, router::route};

   use crate::db::db;

   /// Answers `ok` while the site can reach its database, and 500 when it can't.
   #[route(GET)]
   pub async fn up(cx: &Cx) -> Result<&'static str> {
       sqlx::query("SELECT 1").execute(db(cx)).await?;
       Ok("ok")
   }
   ```

   And add `mod up;` in `src/app.rs`, after `mod sign_out;`. A route may answer with plain text, and `execute` sends `SELECT 1` without reading its answer, so the `INT4` doesn't matter here. `curl -i http://127.0.0.1:3000/up` shows `HTTP/1.1 200 OK` and `ok`.

2. In `src/features/notes.rs`, put this before `set_status`:

   ```rust
   /// How many notes are still open.
   pub async fn count_open(db: &PgPool) -> sqlx::Result<i64> {
       sqlx::query_scalar("SELECT count(*) FROM notes WHERE status = 'open'")
           .fetch_one(db)
           .await
   }
   ```

   In Postgres, `count(*)` gives a `BIGINT`, so it reads into an `i64`. In the inbox's `page`, count after reading the notes:

   ```rust
       let notes = notes::newest(db(cx)).await?;
       let open = notes::count_open(db(cx)).await?;
   ```

   And replace the heading, `<h1>"Inbox"</h1>`, with one that holds the count:

   ```rust
               <h1>
                   "Inbox · "
                   (open)
                   " open"
               </h1>
   ```

</details>

## Recap

- A host starts each version of a site in a fresh copy, so the data lives in a database server, such as Postgres, that the site connects to by its address.
- An environment variable is a value a program gets from whoever starts it. A host gives the site `DATABASE_URL`, and on your computer `.env` holds it.
- TLS encrypts the connection to the database, as HTTPS does for pages.
- Postgres is strict about types: `BIGINT` for an `i64`, and its placeholders are numbered, `$1`, `$2` and on.
- `#[sqlx::test]` gives every test a test database of its own, with the migrations run.
- A release build is optimized. Its assets go in a bundle of their own, from the same build, which `topcoat asset bundle --release --out assets` makes.
- On a host, the site listens on `::` and the port the host names, and runs its migrations as it starts.

The finished code for this chapter is in [`steps/12-ship-it`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/12-ship-it). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** That's the whole site, from `topcoat new` to an address on the internet! What's missing now, only your players can tell you. So read their notes, fix what they found, and push. You know how!
