---
title: A database
chapter: 4
part: Boards and notes
description: Keep the boards in SQLite with sqlx, and test the code that reads them.
endsWith: A boards page that reads its five boards from a SQLite database, and a test that checks the query behind it
minutes: 50
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/04-a-database
---

# 4. A database

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** The site wears Plus Out's colours now! But its five boards are still a loop that counts to five. Today they move into a real database, where the notes can join them later.

So far the site knows its boards only because the boards page counts from 1 to 5. Notes will need somewhere to live, and a page will need to find a board's notes, so this chapter gives the site a database. First you add sqlx, a crate that talks to databases. Then a migration makes a table for the boards and fills it, the site opens the database when it starts, and the boards page reads its cards from it. Last, a test checks the query behind the page, against a database that lives only in memory. This is where the chapter ends:

![The boards page in Plus Out's colours. Under the heading Boards, five raised navy cards sit in a grid of three columns, three in the first row and two in the second. Each card has a bold title, Board 1 to Board 5, and under it the word TIDE in a dimmer blue grey.](images/04-boards.png)

**You will end with** a boards page that reads its five boards from a SQLite database, and a test that checks the query behind it.

## Add sqlx

A **database** is a program that keeps a site's data and answers questions about it. The site uses SQLite, a database that lives in a single file and runs inside your program, so there's no server to install. You talk to it in **SQL**, the language most databases speak: `SELECT number FROM boards` asks for the number of every row in the table `boards`.

The crate that sends your SQL to SQLite is sqlx. In the `playtest` folder, start the dev server, and add sqlx to the `[dependencies]` in `Cargo.toml`, above `tokio`:

```bash
topcoat dev
```

```toml
sqlx = { version = "0.9.1", default-features = false, features = ["macros", "migrate", "runtime-tokio", "sqlite"] }
```

- `sqlite` brings SQLite itself. sqlx compiles SQLite's own source code into your site, so there's nothing else to install.
- `runtime-tokio` makes sqlx wait for the database on Tokio, the async runtime that already runs your site.
- `migrate` runs migrations, which make and change the tables, and `macros` brings the two macros this chapter uses, `migrate!` and `#[derive(FromRow)]`.
- `default-features = false` leaves out what sqlx would add on its own, such as support for JSON, which the site doesn't need.

Save. Cargo adds 66 crates, and this build takes longer than usual, because it compiles SQLite's C code too:

```text
     Locking 66 packages to highest Rust 1.100.1 compatible versions
      Adding allocator-api2 v0.2.22
...
      Adding libsqlite3-sys v0.40.0
...
      Adding sqlx v0.9.1
      Adding sqlx-core v0.9.1
...
  ready on http://127.0.0.1:3000
```

## A table for the boards

A database keeps its data in tables, and a table's rows all have the same columns. The table for the boards has two columns: the board's number, and the name of its tier. Plus Out groups its boards in tiers of fifteen, and each tier has a name, as the game's [`tier.rs`](https://github.com/JohannesCleve/plus-out-bevy/blob/main/tutorial/steps/15-in-the-browser/core/src/tier.rs) shows. The first tier is called TIDE.

The table is made by a **migration**: a numbered SQL file that changes the tables one step. Make a folder called `migrations` next to `Cargo.toml`, and in it a file called `0001_boards.sql`:

```sql
-- The boards that players leave notes on, numbered as in the game.
CREATE TABLE boards (
    number INTEGER PRIMARY KEY,
    tier TEXT NOT NULL
);

-- The game's first five boards, all in its first tier.
INSERT INTO boards (number, tier)
VALUES (1, 'TIDE'), (2, 'TIDE'), (3, 'TIDE'), (4, 'TIDE'), (5, 'TIDE');
```

- `CREATE TABLE boards` makes the table, with a column for each line in the parentheses. `INTEGER` holds whole numbers, and `TEXT` holds text.
- `PRIMARY KEY` makes the number the row's identity, so no two boards can have the same number.
- `NOT NULL` means every board must have a tier. Without it, a column may be empty, which SQL calls `NULL`.
- `INSERT INTO` adds rows. These five are the boards the site starts with.
- `--` starts a comment, as `//` does in Rust.
- The number at the start of the file's name puts the migrations in order. The next one, in chapter 6, is `0002`.

### Why a migration, and not just a table?

Your database and every other copy of the site's database must end up with the same tables, including the one on the internet in chapter 12. A migration is a step that you write once, and sqlx runs each step once, in order, on every database. It keeps a note of the ones it has run, so a database that already has the table `boards` doesn't get it twice. When the notes need a table, in chapter 6, that's one more migration, and your boards stay where they are.

## Open the database

Every request must be able to reach the database. Create a file called `src/db.rs`:

```rust
//! The site's database.

use sqlx::SqlitePool;
use topcoat::context::{Cx, context};

/// Opens the database at `url`, and brings its tables up to date.
pub async fn connect(url: &str) -> sqlx::Result<SqlitePool> {
    let db = SqlitePool::connect(url).await?;
    sqlx::migrate!().run(&db).await?;
    Ok(db)
}

/// The database, which the router shares with every request.
pub fn db(cx: &Cx) -> &SqlitePool {
    context(cx)
}
```

- `SqlitePool::connect(url)` opens a **connection pool**: a set of open connections to the database that requests borrow and give back. Opening a connection takes time, so a request borrows one that's open already.
- `sqlx::migrate!()` reads the `migrations` folder while your site compiles, and puts the migrations into the program. `.run(&db)` runs the ones this database hasn't had yet.
- `sqlx::Result` is sqlx's own `Result`, with sqlx's error type, so `?` passes on any error from opening the database or running a migration.
- `db(cx)` reads the pool from the request's context, the way the guide's guestbook reads its `Guestbook` under [Shared data](https://johannescleve.com/guides/how-topcoat-thinks/#shared-data). The rest of the site only ever calls `db(cx)`.

The site should open the database before it answers its first request. In `src/main.rs`, add the module `db`, and connect in `main`:

```rust
mod app;
mod components;
mod db;
mod features;

#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    topcoat::start(app::router(db)).await.unwrap();
}
```

- `sqlite:playtest.db` is the database's address: the file `playtest.db`, in the folder the site runs in. `mode=rwc` lets the site read it, write it, and create it the first time.
- `unwrap()` stops the site with the error if the database won't open. A site without its database can't show a single board, so stopping straight away is the honest answer.

Now the router hands the pool to every request. In `src/app.rs`, give the function `router` a parameter, and pass the pool on with `.with(db)`:

```rust
/// Builds the application's router, which shares the database with every request.
pub fn router(db: SqlitePool) -> Router {
    // The pages and layouts of this module and its submodules, with paths derived
    // from the module tree.
    module_router!()
        .with(db)
        .font(FREDOKA)
        .assets(AssetBundle::load().unwrap())
        .build()
}
```

And add a `use` line for the pool's type, above `use topcoat::{`:

```rust
use sqlx::SqlitePool;
```

Save. The site starts, and finds no file called `playtest.db`, so SQLite makes one and sqlx runs the migration on it. Then the dev server builds once more:

```text
  ready on http://127.0.0.1:3000

  no changes; application up to date
```

The dev server watches the files in your folder, and `playtest.db` is a new one, so it checked whether the site needs building again. It didn't, so the running site is left alone. The file is the site's data, not its code, and it doesn't belong in Git either. Add a line to `.gitignore`, below `/target`:

`/playtest.db*`

The star also covers the files SQLite keeps next to the database while it writes, such as `playtest.db-journal`. The dev server skips whatever Git ignores, but it reads `.gitignore` only when it starts. Stop it with Ctrl+C, and start it again with `topcoat dev`.

If you have the `sqlite3` tool, which macOS includes, you can look inside the database. In your second terminal, in the `playtest` folder, run:

```bash
sqlite3 playtest.db .tables
```

```text
_sqlx_migrations     boards
```

`boards` is the table from your migration. `_sqlx_migrations` is the note sqlx keeps of the migrations it has run.

## Read the boards

The code that reads boards belongs to the boards, not to one page, so it goes in `features`, which chapter 1 set aside for the site's own logic. Make a folder called `src/features`, and in it a file called `boards.rs`:

```rust
//! The boards of Plus Out that players leave notes on.

use sqlx::{FromRow, SqlitePool};

/// One board of the game.
#[derive(FromRow)]
pub struct Board {
    /// The board's number in the game.
    pub number: i64,
    /// The name of the game's tier that holds the board.
    pub tier: String,
}

/// Every board, in the game's order.
pub async fn all(db: &SqlitePool) -> sqlx::Result<Vec<Board>> {
    sqlx::query_as("SELECT number, tier FROM boards ORDER BY number")
        .fetch_all(db)
        .await
}
```

- `Board` holds one row of the table. `#[derive(FromRow)]` writes the code that fills a `Board` from a row, column by column, by matching the columns' names to the fields' names.
- `number` is an `i64` because SQLite keeps every whole number as a 64-bit integer.
- `sqlx::query_as` sends the SQL and makes each row it gets back into the type the function returns, a `Board`. `ORDER BY number` asks for the rows in the order of their numbers, since a table has no order of its own.
- `.fetch_all(db)` borrows a connection from the pool, runs the query and collects every row in a `Vec`.

Then declare the module. In `src/features.rs`, below its comment, add:

```rust
pub mod boards;
```

Now the page. Replace `src/app/boards.rs` with this version, which reads its cards from the database:

```rust
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

use crate::{
    components::card::{card, card_description, card_header, card_title},
    db::db,
    features::boards,
};

#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let boards = boards::all(db(cx)).await?;
    Ok(view! {
        <h1>"Boards"</h1>
        <ul class="grid gap-4 sm:grid-cols-3">
            for board in &boards {
                <li>
                    card(
                        card_header(
                            card_title(
                                "Board "
                                (board.number)
                            )
                            card_description((&board.tier))
                        )
                    )
                </li>
            }
        </ul>
    })
}
```

- `boards::all(db(cx)).await?` reads the boards before the page writes any HTML. The `?` passes a database error on as the page's error, because Topcoat's `Error` can hold any error type.
- `for board in &boards` makes one card for each row, so a sixth row in the table would make a sixth card.
- `(&board.tier)` borrows the tier's name. The page only shows it, so it doesn't need to take the `String` out of the `Board`.

Save, and open http://127.0.0.1:3000/boards:

![The boards page, as at the start of this chapter: five raised navy cards, Board 1 to Board 5, three in the first row and two in the second, each with the word TIDE under its title.](images/04-boards.png)

The cards look as they did, but their numbers and tiers now come from the table.

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** I once misspelled a column, and the compiler didn't say a word. Try it! In `src/features/boards.rs`, change `tier` in the query to `teir`, and save.

The site builds without a complaint, because to Rust the query is just a string. Reload the boards page, and it says only this:

```text
internal server error
```

And the terminal says nothing at all. The page's `?` passed the database's error on, the layout's error boundary from chapter 2 passed it on to the router, because it isn't a missing page, and the router answered with status 500 and a bare message. The error itself went nowhere.

### Where did the error go?

The router doesn't print errors, so the site has to. The error boundary is the place: every page's error goes through it. In `src/app.rs`, make `page_not_found` print any error that it passes on:

```rust
/// The page for an address the site doesn't have. Any other error is printed
/// in the terminal, then goes on to the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<NotFoundError>().is_none() {
        eprintln!("  {} failed: {error}", request::uri(cx));
        return Err(error);
    }
```

And add `request` to the names from `router` in the `use` block:

```rust
    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page, request,
    },
```

- `eprintln!` prints to the terminal's error output, which the dev server shows with its own messages.
- `request::uri(cx)` is the address of the request, so the line says which page failed.
- The visitor still gets the bare 500 page. The details stay in your terminal, where they can't tell a stranger how your site works inside.

Save, and reload the page. Now the terminal tells you what went wrong:

```text
  /boards failed: error returned from database: (code: 1) no such column: teir
```

SQLite read the query, and found no column called `teir` in the table `boards`. Change it back to `tier`, and save.

## Test the query

A mistake in a query only shows when the query runs. A test can run it for you, every time you run `cargo test`, without the dev server and without a browser. At the end of `src/features/boards.rs`, add a test module:

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn lists_the_boards_in_order() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let boards = all(&db).await.unwrap();
        let numbers: Vec<i64> = boards.iter().map(|board| board.number).collect();
        assert_eq!(numbers, [1, 2, 3, 4, 5]);
    }
}
```

- `sqlite::memory:` opens an **in-memory database**: a database that lives only in the program's memory, and is gone when the test ends. `connect` runs the migrations on it, so every test starts from the same five boards, whatever your `playtest.db` holds.
- `#[tokio::test]` runs the test inside a Tokio runtime, as `#[tokio::main]` runs `main`, so the test can `.await`.
- `assert_eq!` compares the numbers that came back with the numbers the migration put in, in order.

In your second terminal, run:

```bash
cargo test
```

```text
running 1 test
test features::boards::tests::lists_the_boards_in_order ... ok

test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** A test is only worth having if it can fail. Make it! Change `ORDER BY number` to `ORDER BY number DESC`, save, and run `cargo test` again.

```text
running 1 test
test features::boards::tests::lists_the_boards_in_order ... FAILED

failures:

---- features::boards::tests::lists_the_boards_in_order stdout ----

thread 'features::boards::tests::lists_the_boards_in_order' (491433) panicked at src/features/boards.rs:30:9:
assertion `left == right` failed
  left: [5, 4, 3, 2, 1]
 right: [1, 2, 3, 4, 5]
...
test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

`DESC` asks for the highest number first. `left` is what the query gave, and `right` is what the test expected, so the failure shows both orders side by side. Take `DESC` out again, and save.

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Your first test against a real database, and it caught a real change! Every query in this series gets one.

## Tidy up

Run the tools that keep the code neat, and the test:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters leave your files as they are, and clippy finds nothing to warn about. The test passes:

```text
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

Then commit your work. Git leaves `playtest.db` out, because `.gitignore` names it:

```bash
git add .
git commit -m "Keep the boards in SQLite, with a test for the query"
```

## Make it yours

Two small challenges to try on your own. Chapter 5 works the same with or without them.

1. **How many boards.** Under the heading on the boards page, show how many boards there are, such as "5 boards to play". Count them in the database, with a new function `count` next to `all`.
2. **Test the count.** Add a test that checks that `count` finds the five boards.

<details>
<summary>Show the answers</summary>

1. In `src/features/boards.rs`, after the function `all`, add:

   ```rust
   /// How many boards there are.
   pub async fn count(db: &SqlitePool) -> sqlx::Result<i64> {
       sqlx::query_scalar("SELECT COUNT(*) FROM boards")
           .fetch_one(db)
           .await
   }
   ```

   `COUNT(*)` asks SQLite to count the rows, so the answer is one row with one column. `query_scalar` takes that single value out of it, and `fetch_one` expects exactly one row. In `src/app/boards.rs`, count the boards after reading them, and show the number under the heading:

   ```rust
       let boards = boards::all(db(cx)).await?;
       let count = boards::count(db(cx)).await?;
       Ok(view! {
           <h1>"Boards"</h1>
           <p class="text-muted-foreground">
               (count)
               " boards to play"
           </p>
   ```

2. In the test module, after the first test, add:

   ```rust
       #[tokio::test]
       async fn counts_the_boards() {
           let db = crate::db::connect("sqlite::memory:").await.unwrap();
           assert_eq!(count(&db).await.unwrap(), 5);
       }
   ```

   `cargo test` now runs two tests, and both pass.

</details>

If you added the count, take it out again before chapter 5, so that your pages match its pictures.

## Recap

- A database keeps the site's data. The site uses SQLite, which keeps it in one file, and talks to it in SQL through sqlx.
- A migration is a numbered SQL file that changes the tables one step. sqlx runs each one once, and keeps a note of what it has run.
- The site opens a connection pool when it starts, and the router shares it with every request through `.with(db)`. Pages reach it with `db(cx)`.
- `query_as` and `#[derive(FromRow)]` make rows into Rust structs.
- The router doesn't print errors, so the layout's error boundary prints any error it passes on.
- A test runs a query against an in-memory database, which starts from the migrations every time.

The finished code for this chapter is in [`steps/04-a-database`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/04-a-database). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** Five boards in a real table! But click a card, and nothing happens. In the next chapter every board gets a page of its own, at an address with its number in it.
