---
title: Leave a note
chapter: 6
part: Boards and notes
description: A form that adds a note to a board, checked on the server before it's kept.
endsWith: A form on every board's page that leaves a note, a server that checks each note before it keeps it, and the board's notes under the form, the newest first
minutes: 50
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/06-leave-a-note
---

# 6. Leave a note

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Today the players get to talk! Every board gets a form, and every note gets checked before the site keeps it.

The board pages are ready, but they all say No notes yet. This chapter gives the notes a table of their own, and functions that check, keep and read them. Then a form on every board's page sends a note to the server, which checks it, keeps it and sends the browser back to the page. Last, you send the server notes the form would never send, and watch it turn them away. This is where the chapter ends:

![The page of board 3. Under the heading Board 3 and the line Tier TIDE, a label says Your note above a wide text box, whose grey placeholder asks What was fun, what was hard, what broke? Under the box is a coral button, Leave the note. Below it, three notes sit in raised navy cards, the newest first: The board flashing when it clears is my favourite part, then I was stuck here for ages. Is there a hint for this one?, then Took me four tries, but the last tap felt great.](images/06-board.png)

**You will end with** a form on every board's page that leaves a note, a server that checks each note before it keeps it, and the board's notes under the form, the newest first.

## A table for the notes

Start the dev server, as in every chapter:

```bash
topcoat dev
```

A note belongs to one board. In the `migrations` folder, make a second migration called `0002_notes.sql`:

```sql
-- The notes that players leave on the boards.
CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    board INTEGER NOT NULL REFERENCES boards (number),
    body TEXT NOT NULL
);
```

- `id INTEGER PRIMARY KEY` gives each note a number of its own. SQLite picks the next number when a note is added, so the site never has to.
- `board INTEGER NOT NULL REFERENCES boards (number)` is the board the note is on. `REFERENCES` makes it a **foreign key**: a column whose value must be the key of a row in another table. The database refuses a note on board 9, because there's no board 9.
- `body TEXT NOT NULL` is the note itself.

The notes get a new file, and not an edit to `0001_boards.sql`. sqlx remembers every migration it has run, with a checksum of its file. If one of them has changed since, sqlx stops with an error, because the database was made from the old version. Save, and wait for the dev server to say it's ready. The site runs the new migration as it starts. In your second terminal, look at the tables, as in chapter 4:

```bash
sqlite3 playtest.db .tables
```

```text
_sqlx_migrations     boards     notes
```

## Keep and read notes

The notes get a module of their own, next to the boards. Make `src/features/notes.rs`:

```rust
//! The notes that players leave on the boards.

use sqlx::{FromRow, SqlitePool};

/// The longest note the site keeps, in bytes.
pub const MAX_LEN: usize = 500;

/// One note on a board.
#[derive(FromRow)]
pub struct Note {
    pub body: String,
}

/// Checks a note as a player sent it, and returns the text to keep.
pub fn check(body: &str) -> Result<&str, &'static str> {
    let body = body.trim();
    if body.is_empty() {
        return Err("a note needs some text");
    }
    if body.len() > MAX_LEN {
        return Err("a note can be 500 bytes long at most");
    }
    Ok(body)
}

/// The notes on a board, the newest first.
pub async fn on_board(db: &SqlitePool, board: i64) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT body FROM notes WHERE board = ? ORDER BY id DESC")
        .bind(board)
        .fetch_all(db)
        .await
}

/// Keeps a note on a board.
pub async fn add(db: &SqlitePool, board: i64, body: &str) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body) VALUES (?, ?)")
        .bind(board)
        .bind(body)
        .execute(db)
        .await?;
    Ok(())
}
```

- `check` is the notes' **validation**: the rules a note must pass before the site keeps it. It trims the spaces from both ends, turns away a note that's empty or longer than 500 bytes, and gives back the text to keep. It needs no database and no request, so it's quick to test.
- `MAX_LEN` counts bytes, as Rust's `len` does. Most letters take one byte, and letters such as é take two.
- `on_board` reads a board's notes. `ORDER BY id DESC` sorts them by their number, from high to low, and a newer note has a higher number.
- `add` keeps a note. `execute` runs a query that gives back no rows, and the two `bind` calls fill the two placeholders in order.

`Note` holds only the body for now, because the page shows nothing else. A field that nothing reads would make Rust warn.

In `src/features.rs`, add the module under `boards`:

```rust
pub mod notes;
```

Then the tests. At the end of `src/features/notes.rs`, add:

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checks_a_note() {
        assert_eq!(check("  Too hard!  "), Ok("Too hard!"));
        assert!(check("   ").is_err());
        assert!(check(&"a".repeat(MAX_LEN)).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1)).is_err());
    }

    #[tokio::test]
    async fn lists_a_boards_notes_newest_first() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "First").await.unwrap();
        add(&db, 1, "Elsewhere").await.unwrap();
        add(&db, 3, "Second").await.unwrap();
        let notes = on_board(&db, 3).await.unwrap();
        let bodies: Vec<&str> = notes.iter().map(|note| note.body.as_str()).collect();
        assert_eq!(bodies, ["Second", "First"]);
    }

    #[tokio::test]
    async fn keeps_notes_on_real_boards_only() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert!(add(&db, 9, "Lost").await.is_err());
    }
}
```

- `checks_a_note` tries the edges: a note with spaces round it, a note of only spaces, and notes of exactly 500 and 501 bytes. `"a".repeat(MAX_LEN)` makes a string of 500 letters a.
- `lists_a_boards_notes_newest_first` puts a note on board 1 in between, to check that `on_board` keeps to its own board.
- `keeps_notes_on_real_boards_only` checks the foreign key. SQLite only checks foreign keys when it's asked to, and sqlx asks on every connection it opens.

Every test opens `sqlite::memory:`, and sqlx makes a new database for each one, so the tests never see each other's notes. Run them:

```bash
cargo test
```

```text
running 5 tests
...
test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

## A form on the board's page

The form needs two components from Topcoat UI: a label, and a text box for several lines, called a textarea. Add both:

```bash
topcoat ui add label textarea
```

```text
+ added label (src/components/label.rs) from topcoat
+ added textarea (src/components/textarea.rs) from topcoat
```

A form's fields reach the server as text, and the serde crate turns them into a Rust struct. Cargo already builds serde for Topcoat, so nothing new is downloaded. Add it to the `[dependencies]` in `Cargo.toml`, above `sqlx`:

```toml
serde = { version = "1.0.230", features = ["derive"] }
```

The feature `derive` brings `#[derive(Deserialize)]`, which writes the code that fills a struct from the form. To **deserialize** is to turn data that arrived as text, such as form fields or JSON, into a Rust value.

Now the page. In `src/app/boards/number.rs`, replace the two `use` blocks at the top with these:

```rust
use serde::Deserialize;
use topcoat::{
    Result,
    context::{Cx, memoize},
    metadata::Metadata,
    router::{
        content::Form,
        error::{RouterErrorExt, SeeOther, bad_request, see_other},
        href, module_param, page, route,
    },
    view::{View, attributes, component, element_id, view},
};

use crate::{
    components::{
        button::button,
        card::{card, card_content},
        label::label,
        textarea::textarea,
    },
    db::db,
    features::{
        boards::{self, Board},
        notes,
    },
};
```

Replace the function `page` with this version:

```rust
#[page(with(Metadata::from_fn(metadata)))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let board = board(cx).await?;
    let notes = notes::on_board(db(cx), board.number).await?;
    Ok(view! {
        <h1>
            "Board "
            (board.number)
        </h1>
        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
        note_form(number: board.number)
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                for note in &notes {
                    <li>card(card_content((&note.body)))</li>
                }
            </ul>
        }
    })
}
```

- `notes::on_board` reads the board's notes, once the board is found.
- `note_form(number: board.number)` shows the form. It's a component, which comes next.
- `if notes.is_empty()` keeps the line No notes yet for a board without notes. Otherwise every note is a card in a list.

At the end of the file, add the form and the route that receives it:

```rust
/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                }
            )
            button(attrs: attributes! { type="submit" }, "Leave the note")
        </form>
    })
}

/// The fields of the note form.
#[derive(Deserialize)]
struct NewNote {
    body: String,
}

/// Keeps a note on this page's board, then sends the browser back to the page.
#[route(POST)]
async fn add(cx: &Cx, Form(note): Form<NewNote>) -> Result<SeeOther> {
    let board = board(cx).await?;
    let body = notes::check(&note.body).map_err(bad_request)?;
    notes::add(db(cx), board.number, body).await?;
    // Back to the board, so that reloading the page doesn't send the note again.
    Ok(see_other(href!(page, number: board.number).resolve(cx)))
}
```

The form:

- `<form method="post" action=(href!(add, number: number))>` sends the form's fields to the route `add`, in a POST request. `href!` makes the address of a route just as it does for a page.
- `element_id(cx)` makes an id that no other element on the page has. The label's `for` and the textarea's `id` share it. A click on the label then puts the cursor in the box, and a screen reader reads the label out with it.
- `attributes! { ... }` collects attributes for a component, and the component puts them on its element.
- `name="body"` names the field. The browser sends it as `body=`, followed by the text, and serde fills the struct's field of the same name.
- `required=""` stops the browser from sending the form while the box is empty. It's a boolean attribute, which works by being there, and `view!` writes one from an empty string.

The route:

- A **route** answers a request with something other than a page. `#[route(POST)]` makes `add` answer POST requests. A route without a path of its own answers at its module's path, so `add` answers at `/boards/3` too. A GET there gets the page, and a POST gets the route.
- `Form(note): Form<NewNote>` reads the request's body as form fields, and deserializes them into a `NewNote`.
- `notes::check(&note.body).map_err(bad_request)?` checks the note. When `check` gives an error, `map_err` turns its message into a Bad Request error, status 400, and `?` returns it.
- `board(cx)` is the same memoized function as the page's, so a note for a board that doesn't exist gets Not Found.
- `see_other` answers with the status 303 See Other, which tells the browser to load another address. Here that's the board's page, which now lists the new note.

Save, open http://127.0.0.1:3000/boards/3, and leave two notes, such as "Took me four tries, but the last tap felt great." and "I was stuck here for ages. Is there a hint for this one?". After each one, the page comes back with the new note at the top.

### Why send the browser away?

The route could answer with the board's page itself. But then the page on screen would be the answer to a POST, and reloading it would send the note again, after the browser asks whether to send the form once more. With See Other, the browser asks for the page with a fresh GET, so a reload only reads it again. That pattern is called **Post/Redirect/Get**. Send a third note with curl, the way the browser sends one, and look at the answer:

```bash
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" --data-urlencode "body=The board flashing when it clears is my favourite part." http://127.0.0.1:3000/boards/3
```

```text
303 http://127.0.0.1:3000/boards/3
```

- `--data-urlencode` sends a POST with a form field, encoded as a browser encodes it.
- `-o /dev/null` throws the answer's body away, and `-w` prints its status and the address it sends you to.

Reload the page, and the third note is at the top:

![The page of board 3 with its form: the label Your note, an empty text box with a grey placeholder, and the coral button Leave the note. Below it, three notes in navy cards, the newest first, ending with Took me four tries, but the last tap felt great.](images/06-board.png)

<details class="deeper">
<summary>Go deeper: what the browser sends</summary>

A form with `method="post"` sends its fields in the body of the request, encoded the way an address is. The first note travels as `body=Took+me+four+tries%2C+but+the+last+tap+felt+great.`, with a `+` for each space and `%2C` for the comma. The request's `Content-Type` header says how it's encoded, `application/x-www-form-urlencoded`. `Form` reads that header, decodes the body, and hands the fields to serde.

The form doesn't need JavaScript, and neither does Post/Redirect/Get. They work in every browser, and they keep working if a page's script fails. MDN's guide to [sending form data](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Sending_and_retrieving_form_data) covers more, and How Topcoat thinks shows a whole guestbook form under [Forms and redirects](https://johannescleve.com/guides/how-topcoat-thinks/#forms-and-redirects).

</details>

## What the server checks

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** The button won't send an empty note, so an empty note can't happen. Right? Skip the browser and ask the server yourself!

The form is only one way to reach the route. Anyone can send the server a request by hand, with curl or a script, and the browser's `required` never runs. Send a note of three spaces:

```bash
curl -s -w "\n%{http_code}\n" --data-urlencode "body=   " http://127.0.0.1:3000/boards/3
```

```text
bad request: a note needs some text
400
```

And one of 501 bytes. `printf 'a%.0s' {1..501}` prints the letter a 501 times:

```bash
curl -s -w "\n%{http_code}\n" --data-urlencode "body=$(printf 'a%.0s' {1..501})" http://127.0.0.1:3000/boards/3
```

```text
bad request: a note can be 500 bytes long at most
400
```

Both stop at `check`, before the database. A note for board 9 doesn't get that far either, because `board(cx)` fails first:

```bash
curl -s -w "\n%{http_code}\n" --data-urlencode "body=Hello" http://127.0.0.1:3000/boards/9
```

```text
not found
404
```

Reload `/boards/3`: it still has its three notes. That's why the rules live on the server. The browser's rules help the players, and the server's rules protect the data, because the server is the only part that no visitor can change.

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** I typed three spaces in the box and pressed the button. The browser sent them, because spaces count as text for `required`. And I got the bare message, with no header and no colours!

A route's errors go straight to the router, outside the layout and its error boundary, so the router answers on its own. The note was still turned away, as it should be, but a player deserves better than a bare message. In chapter 7 the page learns to keep the button disabled while the note is blank, in the browser, so a player never gets that far.

### Can another site post a note?

Not from a browser. A page on another site could hold a form that posts to `/boards/3`. Topcoat looks at where every request comes from, and by default it turns away a request that changes something when a browser sends it for another site, with 403 Forbidden. curl sends none of the headers that tell where a request comes from, so its requests get through, as they would for any script.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all five tests pass:

```text
test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

Commit your work:

```bash
git add .
git commit -m "Let players leave notes on the boards"
```

## Make it yours

Two small challenges to try on your own. Chapter 7 works the same with or without them.

1. **Count the notes.** On a board's page, put the number of notes after the tier, such as "Tier TIDE, notes: 3".
2. **Counts on the cards.** On the boards page, give every card a line with the number of notes on its board, such as "Notes: 3". Count them in the database, rather than reading every note.

<details>
<summary>Show the answers</summary>

1. The page has read the notes already, so `notes.len()` counts them. In the function `page`, change the tier's paragraph:

   ```rust
           <p class="text-muted-foreground">
               "Tier "
               (&board.tier)
               ", notes: "
               (notes.len())
           </p>
   ```

2. In `src/features/notes.rs`, after the function `add`, add a query that counts:

   ```rust
   /// How many notes a board has.
   pub async fn count(db: &SqlitePool, board: i64) -> sqlx::Result<i64> {
       sqlx::query_scalar("SELECT COUNT(*) FROM notes WHERE board = ?")
           .bind(board)
           .fetch_one(db)
           .await
   }
   ```

   `COUNT(*)` counts the rows, and `query_scalar` gives the single value of a row with one column. Then in `src/app/boards.rs`, add a component at the end of the file:

   ```rust
   /// How many notes a board has, under its card's title.
   #[component]
   async fn note_count(cx: &Cx, number: i64) -> Result<impl View> {
       let count = notes::count(db(cx), number).await?;
       Ok(view! {
           card_description(
               "Notes: "
               (count)
           )
       })
   }
   ```

   Use it in the card, under the tier:

   ```rust
                               card_description((&board.tier))
                               note_count(number: board.number)
   ```

   And add `notes` and `component` to the names the file uses:

   ```rust
       features::{boards, notes},
   ```

   ```rust
       view::{View, component, view},
   ```

</details>

If you added them, take them out again before chapter 7, so that your pages match its pictures.

## Recap

- A foreign key ties every note to a board, and the database refuses a note for a board that doesn't exist.
- Validation is an ordinary function, `check`, with a test of its edges.
- A form posts its fields to a route. A route without a path answers at its module's path, beside the page.
- `Form` reads the fields, and serde deserializes them into a struct.
- `bad_request` answers 400 for a note that fails the check, and `see_other` answers 303 for one that passes. Post/Redirect/Get keeps a reload from sending a note twice.
- The browser's rules help the players, and only the server's rules protect the data, because anyone can skip the browser.

The finished code for this chapter is in [`steps/06-leave-a-note`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/06-leave-a-note). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** The boards are filling up! Next the page wakes up in the browser. Players pick stars for a note, a counter keeps up as they type, and the button waits until there's a note to send. And all of it is written in Rust.
