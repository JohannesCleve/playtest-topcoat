---
title: One page per board
chapter: 5
part: Boards and notes
description: Give every board a page of its own, found by a parameter in its path.
endsWith: A page for every board at /boards/1 to /boards/5, with the board's number in its title, and the site's own 404 page for a board that doesn't exist
minutes: 40
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/05-one-page-per-board
---

# 5. One page per board

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** The boards live in a real database now! Each one still needs a place for its notes, though. Today every board gets a page of its own.

A board's notes need a page to sit on, and that page needs an address. This chapter gives every board one: board 3 lives at `/boards/3`. First a query finds one board by its number, with a test. Then a single page answers for every board, and reads the number from its address. The cards on the boards page link to it, and a board that doesn't exist gets the site's own 404 page. This is where the chapter ends:

![The page of board 3 in Plus Out's colours. Under the header, a large heading says Board 3. Below it, the line Tier TIDE is in a dimmer blue grey, and under that the line No notes yet.](images/05-board.png)

**You will end with** a page for every board at /boards/1 to /boards/5, with the board's number in its title, and the site's own 404 page for a board that doesn't exist.

## Find one board

Start the dev server, as in every chapter:

```bash
topcoat dev
```

The board's page will ask the database for one board, by its number. In `src/features/boards.rs`, after the function `all`, add:

```rust
/// The board with this number, if there is one.
pub async fn find(db: &SqlitePool, number: i64) -> sqlx::Result<Option<Board>> {
    sqlx::query_as("SELECT number, tier FROM boards WHERE number = ?")
        .bind(number)
        .fetch_optional(db)
        .await
}
```

- `WHERE number = ?` keeps only the row whose number matches. The `?` is a **placeholder**: a gap in the query that the database fills with a value you send along with it.
- `.bind(number)` is that value. It fills the first `?`, and a second `bind` would fill a second one.
- `.fetch_optional(db)` expects at most one row. It gives `Some(board)` when the board exists and `None` when it doesn't, so a missing board is an ordinary answer and not an error.

### Why a `?`, and not `format!`?

`format!("SELECT ... WHERE number = {number}")` would make the same query, but it pastes the value into the SQL itself. When the value comes from a visitor, they decide part of your SQL. A visitor who sends `3 OR 1 = 1` in place of a number would get every board, and worse is possible. That's called **SQL injection**. With a placeholder, the database receives the query and the value apart, and it never reads the value as SQL. A number can't carry SQL anyway, but the notes in chapter 6 are text that players type, so every query in this series sends its values with `bind`.

Then test it. In the test module, after the first test, add:

```rust
    #[tokio::test]
    async fn finds_a_board_by_its_number() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let board = find(&db, 3).await.unwrap().unwrap();
        assert_eq!(board.number, 3);
        assert!(find(&db, 9).await.unwrap().is_none());
    }
```

The test checks both answers: board 3 is there, and board 9 isn't. The first `unwrap()` takes the board out of the `Result`, and the second takes it out of the `Option`. In your second terminal, run:

```bash
cargo test
```

```text
running 2 tests
test features::boards::tests::lists_the_boards_in_order ... ok
test features::boards::tests::finds_a_board_by_its_number ... ok

test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

## A page for every board

So far every page has had a path of its own, which its module gave it. A board's page is different: one page answers `/boards/1`, `/boards/2` and every other number, so the last part of its path is a **path parameter**, a part of the address that the page reads as a value. How Topcoat thinks shows one under [Routes from modules](https://johannescleve.com/guides/how-topcoat-thinks/#routes-from-modules).

The page is a module inside `boards`, so its file goes in a folder called `src/app/boards`. Make that folder, and in it a file called `number.rs`:

```rust
//! The page of one board, such as /boards/3 for board 3.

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

/// The page's title, with the board's number in it.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let board = board(cx).await?;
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
```

- `module_param!(pub number: i64 else not_found)` turns this module's part of the path into a parameter called `number`, so the page answers `/boards/{number}`. It also writes a function `number(cx)` that reads the parameter from the address as an `i64`. `else not_found` says what happens when the address holds no number: the request is answered with Not Found.
- `board(cx)` reads the board in the address. `*number(cx)?` gives the number, and `.ok_or_not_found()?` makes a missing board a Not Found error, the same error as a wrong address.
- `Metadata::from_fn(metadata)` gives the page a title that depends on the request. In chapter 2 every title was fixed, written into `with(...)`. This one is made for each request, by the function `metadata`.
- `#[memoize(as_ref)]` comes up in a moment.

The module needs its `mod` line in its parent. In `src/app/boards.rs`, add it at the very top:

```rust
mod number;
```

Save, and open http://127.0.0.1:3000/boards/3:

![The page of board 3: the heading Board 3, then Tier TIDE in a dimmer blue grey, then No notes yet.](images/05-board.png)

The browser's tab says Board 3 | Plus Out playtest. Try `/boards/1` and `/boards/5` too: one page, five boards.

## Link the cards

Now the boards page can link to each board. In `src/app/boards.rs`, add `href` to the names from `router`:

```rust
    router::{href, page},
```

And make each card's title a link:

```rust
                            card_title(
                                <a
                                    href=(href!(number::page, number: board.number))
                                    class="hover:text-primary"
                                >
                                    "Board "
                                    (board.number)
                                </a>
                            )
```

- `href!(number::page, number: board.number)` makes the address of the board's page. The page has a parameter, so `href!` needs its value, given by the parameter's name.
- `hover:text-primary` turns the title coral while the mouse is over it, the way the menu's links change in chapter 3.

The home page promised that a page for every board was coming soon. In `src/app.rs`, in the page `home`, change that line:

```rust
        <p>"Every board has a page of its own, where its notes will go."</p>
```

Save, open the boards page, and click a card's title.

## A board that isn't there

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** There are five boards. What do you think `/boards/9` does? And `/boards/three`? Ask with `curl`, and see if you guessed right!

In your second terminal, run:

```bash
curl -s -w "\n%{http_code}\n" http://127.0.0.1:3000/boards/9
```

```text
not found
404
```

`-w` prints the status code after the page. The status is right, 404, but the page isn't the site's own. It's the router's bare message, without the header, the colours or the font. `/boards/three` answers the same.

### Why isn't it the site's 404 page?

The layout's error boundary from chapter 2 wraps only the slot, where the page goes. The title is made earlier, in the `<head>`, by `topcoat::metadata::tags()`, and for board 9 the function `metadata` fails, because `board(cx)` does. That error happens outside the boundary, so the whole layout fails, and the router answers on its own.

The fix is to let the title fail quietly. Without a board, the title can stay the layout's, and the page itself reports the missing board inside the boundary, where `page_not_found` catches it. Replace the function `metadata` with this version:

```rust
/// The page's title, with the board's number in it. Without a board, the
/// layout's title stays, and the page itself reports the error.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let Ok(board) = board(cx).await else {
        return Ok(Metadata::new());
    };
    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
}
```

`let ... else` runs the `else` block when the pattern doesn't match, here when `board(cx)` gives an error. `Metadata::new()` sets nothing, so the page keeps the title of the layout. Save, and open http://127.0.0.1:3000/boards/9 in the browser. It's the site's own Page not found, in the site's own look, and its status is still 404:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3000/boards/9
```

```text
404
```

## Read the board once

Both the title and the page call `board(cx)`, so the page could ask the database for the same board twice. `#[memoize(as_ref)]` stops that. To **memoize** a function is to keep its result, so that a second call with the same arguments gets the kept result and doesn't run again. Topcoat keeps it for one request, and every new request starts afresh. `as_ref` makes the function give a reference to what's inside the `Result`, a `&Board`, rather than a reference to the whole `Result`.

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** Count the reads! Add a line that prints each one, then take the memo away, and watch the count change.

In `src/app/boards/number.rs`, make `board` print a line first:

```rust
async fn board(cx: &Cx) -> Result<Board> {
    eprintln!("  reading board {}", number(cx)?);
```

Save, and reload `/boards/3`. The terminal prints one line for the whole page:

```text
  reading board 3
```

Now delete the line `#[memoize(as_ref)]`, save, and reload. `board` now gives a `Board` rather than a `&Board`, and the code that calls it works with either, so the site still builds. But the terminal prints two lines for one page:

```text
  reading board 3
  reading board 3
```

One read is for the title, and one for the page. Put `#[memoize(as_ref)]` back, take the `eprintln!` out, and save.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and both tests pass:

```text
test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

Commit your work:

```bash
git add .
git commit -m "Give every board a page of its own"
```

## Make it yours

Two small challenges to try on your own. Chapter 6 works the same with or without them.

1. **The tier in the title.** Put the board's tier in the page's title too, such as "Board 3 (TIDE) | Plus Out playtest".
2. **The next board.** At the end of a board's page, link to the next board, such as "Next: board 4". The last board has no next one, so it shows no link.

<details>
<summary>Show the answers</summary>

1. In the function `metadata`, put the tier in the format string. With two values, `cargo fmt` lays the call out over several lines:

   ```rust
       Ok(Metadata::new().title(format!(
           "Board {} ({}) | Plus Out playtest",
           board.number, board.tier
       )))
   ```

2. Look the next board up with `find`, the function the page already uses. In the page's view, after the last paragraph, add:

   ```rust
           if let Some(next) = boards::find(db(cx), board.number + 1).await? {
               <a href=(href!(page, number: next.number)) class="text-primary">
                   "Next: board "
                   (next.number)
               </a>
           }
   ```

   `if let` works inside `view!` as it does in Rust: the link is only there when `find` gives a board. `href!(page, number: next.number)` links to this same page, with another number. Add `href` to the names from `router` in the `use` block:

   ```rust
       router::{error::RouterErrorExt, href, module_param, page},
   ```

</details>

If you added the link, take it out again before chapter 6, so that your pages match its pictures.

## Recap

- A placeholder, `?`, leaves a gap in a query, and `bind` fills it. The value never becomes SQL, which keeps out SQL injection.
- `fetch_optional` gives an `Option`, so a missing row is an ordinary answer.
- A path parameter makes one page answer many addresses. `module_param!` declares it and writes the function that reads it, and `href!` asks for its value.
- `ok_or_not_found()` makes a missing board a Not Found error, which the site's 404 page shows.
- A title made for each request comes from `Metadata::from_fn`. It's made in the `<head>`, outside the error boundary, so it mustn't fail.
- To memoize a function is to keep its result. `#[memoize]` keeps it for one request, so the title and the page share one read.

The finished code for this chapter is in [`steps/05-one-page-per-board`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/05-one-page-per-board). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** Every board has a page, and every page says No notes yet. Not for long! In the next chapter players get a form to leave a note, and the server checks it before it keeps it.
