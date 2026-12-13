---
title: Sort and filter
chapter: 9
part: A page that reacts
description: Sort and filter a board's notes, with a shard the server renders again.
endsWith: Toggles that sort a board's notes and a box that finds a word in them, with a list that the server renders again while the rest of the page stays
minutes: 50
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/09-sort-and-filter
---

# 9. Sort and filter

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Board 3 already has six notes, and the game's maker wants the hard ones first. Today the list learns to sort itself and to find a word!

The page lists the notes newest first, and that's all it can do. This chapter adds three orders to pick from, and a box that keeps only the notes with a word in them. Each choice needs the database, so the server has to make the list again. It doesn't make the whole page again, though: the list becomes a piece of the page that the server can render on its own, and the browser swaps it in while the form above it stays as it is. This is where the chapter ends:

![The lower half of board 3's note form, then a row with three toggles, Newest, Most agreed and Fewest stars, where Fewest stars is pressed, and a search box that holds the word board. Below them two notes are left. First Board 3 took me twenty tries. Too hard for the third board., with one coral star out of five, then The board flashing when it clears is my favourite part., without stars.](images/09-board.png)

**You will end with** toggles that sort a board's notes and a box that finds a word in them, with a list that the server renders again while the rest of the page stays.

## Two more notes

Start the dev server, as in every chapter:

```bash
topcoat dev
```

Sorting needs notes that differ, so open `/boards/3` and leave two more. Give `Board 3 took me twenty tries. Too hard for the third board.` one star, and `The undo button saved me. Five stars!` five. Board 3 now has six notes. Three of them have stars, and two have players who agree with them.

## The list, in a shard

A **shard** is a component that the server can render again on its own, while the rest of the page stays. It renders with the page on the first request, like any component. When one of its arguments changes in the browser, the browser sends the new arguments to the shard's own path, and the server sends back the shard's new HTML. How Topcoat thinks shows one under [Shards](https://johannescleve.com/guides/how-topcoat-thinks/#shards).

First, move the list of notes into a shard, still newest first. In `src/app/boards/number.rs`, add `shard` to the names from `runtime`:

```rust
    runtime::{Event, procedure, shard, signal},
```

Put the shard before `note_card`:

```rust
/// The notes on a board. The server can render the list again on its own,
/// without the rest of the page.
#[shard]
async fn note_list(cx: &Cx, board: i64) -> Result<impl View> {
    let notes = notes::on_board(db(cx), board).await?;
    Ok(view! {
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                #[key(note.id)]
                for note in notes {
                    note_card(note: note)
                }
            </ul>
        }
    })
}
```

It's the list from the page, with two changes. It reads the notes itself, and the loop no longer wraps each card in an `<li>`, because the card brings its own. In the function `page`, delete the line that reads the notes, `let notes = ...`, and replace the whole `if notes.is_empty()` block with the shard:

```rust
        note_list(board: board.number)
```

A shard is called like a component, and as with a procedure, you don't pass `cx`.

Now the card's own `<li>`. In `note_card`, put this line before `card(`:

```rust
        <li id=(element_id(cx))>
```

And this one after the card's last closing parenthesis:

```rust
        </li>
```

Then let the formatter indent the card between them:

```bash
topcoat fmt
```

`element_id(cx)` gives the `<li>` an `id` that Topcoat works out from the card's identity, the one `#[key(note.id)]` gave it in chapter 8. It's the same every time the server renders the card, so the browser can tell which new card is which old one. More on that in a moment.

Save, and reload `/boards/3`. The page looks just as it did. The shard rendered with the page, and nothing has asked it to render again yet.

## Sort the notes

The orders get a row of toggles. Topcoat UI has a toggle, and an input for the box later in the chapter, so add both:

```bash
topcoat ui add toggle input
cargo fmt
```

`topcoat ui add` adds the new modules at the end of `src/components.rs`, and `cargo fmt` puts them in order.

### The orders

In `src/features/notes.rs`, the orders become a type of their own. Add `FromStr` at the top, before the names from `sqlx`:

```rust
use std::str::FromStr;

use sqlx::{FromRow, SqlitePool};
```

And put this before `Note`:

```rust
/// The orders a board's notes can be listed in.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Order {
    /// The newest note first.
    Newest,
    /// The note that the most players agree with first.
    MostAgreed,
    /// The note with the fewest stars first, and the notes without stars last.
    FewestStars,
}

impl Order {
    /// The SQL that sorts the notes in this order.
    fn sql(self) -> &'static str {
        match self {
            Order::Newest => "id DESC",
            Order::MostAgreed => "me_too DESC, id DESC",
            Order::FewestStars => "stars IS NULL, stars, id DESC",
        }
    }
}

/// Reads an order from the name the page sends for it.
impl FromStr for Order {
    type Err = &'static str;

    fn from_str(name: &str) -> Result<Order, &'static str> {
        match name {
            "newest" => Ok(Order::Newest),
            "agreed" => Ok(Order::MostAgreed),
            "fewest" => Ok(Order::FewestStars),
            _ => Err("there's no such order"),
        }
    }
}
```

- `Order` is an **enum**: a type whose value is one of a fixed list of variants, here `Newest`, `MostAgreed` or `FewestStars`. Nothing else can be an `Order`.
- `Copy` lets an `Order` be handed to a function the way a number is, without giving it away. `PartialEq` lets the tests compare two of them, and `Debug` lets a failing test print them.
- `sql` gives each order the end of its `ORDER BY`. A `match` must cover every variant, so a fourth order won't build until you give it its SQL.
- `me_too DESC, id DESC` sorts by the count first, and the newest note wins a tie.
- `stars IS NULL, stars` puts the notes without stars last. `stars IS NULL` is false for a note with stars, and false sorts before true. Without it, SQLite would put them first and Postgres last, and chapter 12 moves to Postgres.
- `FromStr` is the **trait** behind Rust's `parse`. A trait names something that several types can do, and `impl FromStr for Order` says how an `Order` does it. Now `"agreed".parse()` gives `Ok(Order::MostAgreed)`, and any other name gives the error.

Then `on_board` takes an order:

```rust
/// The notes on a board, in the given order.
pub async fn on_board(db: &SqlitePool, board: i64, order: Order) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(&sql).bind(board).fetch_all(db).await
}
```

`format!` puts the order's SQL in place of the `{}`.

### The toggles

Back in `src/app/boards/number.rs`, add the toggle to the components:

```rust
        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},
```

And `Order` to the names from `notes`:

```rust
        notes::{self, MAX_LEN, MAX_STARS, Note, Order},
```

The page keeps the order in a signal. In the function `page`, after `let board = ...`:

```rust
    let order = signal(cx, || "newest".to_owned());
```

Between the form and the shard, add the row of toggles:

```rust
        <div class="flex flex-wrap items-center gap-3">
            toggle_group(
                for (name, words) in ORDERS {
                    toggle(
                        kind: ToggleKind::Exclusive,
                        size: ToggleSize::Sm,
                        attrs: attributes! {
                            name="order"
                            value=(name)
                            :checked=$(order.get() == name)
                            @change=$(|_e: Event| order.set(name.to_owned()))
                        },
                        (words)
                    )
                }
            )
        </div>
```

And pass the order to the shard:

```rust
        note_list(board: board.number, order: $(order.get()))
```

The toggles come from a list, which goes after the function `page`:

```rust
/// The orders a player can pick, by the name the page sends and the words it shows.
const ORDERS: [(&str, &str); 3] = [
    ("newest", "Newest"),
    ("agreed", "Most agreed"),
    ("fewest", "Fewest stars"),
];
```

- `ToggleKind::Exclusive` makes the toggles radio buttons: they share the name `order`, so only one can be pressed at a time.
- `:checked=$(order.get() == name)` presses the toggle of the order in the signal. `@change` sets the signal when the player presses another one.
- `$(order.get())` passes the shard an expression, not a fixed value. When the signal changes, the expression does, and the browser asks the shard for a new list.

Last, the shard takes the order. Replace it with this one:

```rust
/// The notes on a board, in the order the player picked. The server renders the
/// list again whenever the order changes.
#[shard]
async fn note_list(cx: &Cx, board: i64, order: String) -> Result<impl View> {
    let order: Order = order.parse().map_err(bad_request)?;
    let notes = notes::on_board(db(cx), board, order).await?;
    Ok(view! {
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                #[key(note.id)]
                for note in notes {
                    note_card(note: note)
                }
            </ul>
        }
    })
}
```

The order arrives from the browser as a name, a `String`, because the browser has no `Order`. `parse` turns it into one, and a name it doesn't know becomes 400 Bad Request, as a wrong form did in chapter 6.

Save both files, and look at the terminal:

```text
error[E0277]: dynamic SQL strings should be audited for possible injections
   --> src/features/notes.rs:79:20
    |
 79 |     sqlx::query_as(&sql).bind(board).fetch_all(db).await
    |     -------------- ^^^^ dynamic SQL string
...
    = note: prefer literal SQL strings with bind parameters or `QueryBuilder` to add dynamic data to a query.
            To bypass this error, manually audit for potential injection vulnerabilities and wrap with `AssertSqlSafe()`.
```

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** sqlx thinks I'm building an injection! Fair enough, `format!` is exactly how SQL injection starts.

sqlx only takes SQL that's written in the program, as a `&'static str`. Building SQL with `format!` from a player's text is how SQL injection happens, as chapter 5 showed, so sqlx stops you and asks you to look. Here the only thing `format!` puts in is one of the three strings in `Order::sql`, all written in the program. The player's choice arrives as a name, and `parse` turns it into an `Order` or refuses it. No text from a player reaches the SQL. Having checked that, say so with `AssertSqlSafe`. Add it to the names from `sqlx`:

```rust
use sqlx::{AssertSqlSafe, FromRow, SqlitePool};
```

And wrap the SQL in it:

```rust
    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .fetch_all(db)
        .await
```

The compiler's last hint, `&*sql`, wouldn't have helped: the note before it says that only a `&'static str` will do.

Save, and reload `/boards/3`. Press Most agreed. The note with two players who agree comes first, then the one with one, and the rest follow newest first. Press Fewest stars: the one-star note comes first, and the notes from before the stars come last. The form above doesn't move, because only the shard changed.

### Why can't the order be a placeholder?

A placeholder stands for a value, such as a number or a piece of text. It can't stand for a part of the SQL itself, such as a column's name or `DESC`. So the order has to be written into the SQL, and the `match` keeps it to three strings that you wrote.

## Find a word

Now the box. SQL finds text with `LIKE` and a pattern, where `%` is a **wildcard** that stands for any text, even none. So `%board%` finds every note with `board` anywhere in it. `_` is a wildcard too, for exactly one character.

That's a problem when a player searches for `%`: the pattern `%%%` finds every note. The pattern needs to say when a `%` means a percent sign. Replace `on_board` with this, and add `pattern` after it:

```rust
/// The notes on a board that have `word` in them, in the given order. An empty
/// word finds every note.
pub async fn on_board(
    db: &SqlitePool,
    board: i64,
    order: Order,
    word: &str,
) -> sqlx::Result<Vec<Note>> {
    let sql = format!(
        "SELECT id, body, stars, me_too FROM notes \
         WHERE board = ? AND lower(body) LIKE lower(?) ESCAPE '\\' \
         ORDER BY {}",
        order.sql()
    );
    sqlx::query_as(AssertSqlSafe(sql))
        .bind(board)
        .bind(pattern(word))
        .fetch_all(db)
        .await
}

/// The LIKE pattern that finds `word` anywhere in a note. A backslash before
/// `%` and `_` makes them stand for themselves, not for any text.
fn pattern(word: &str) -> String {
    let word = word
        .replace('\\', "\\\\")
        .replace('%', "\\%")
        .replace('_', "\\_");
    format!("%{word}%")
}
```

- The pattern goes through a placeholder, like every value from a player. The `format!` still only adds the order.
- `ESCAPE '\'` makes the backslash the pattern's escape character: `\%` is a percent sign, and `\_` an underscore. In Rust's strings a backslash is written `\\`, so `'\\'` in the code is `'\'` in the SQL.
- `pattern` puts a backslash before every `%` and `_` in the word, and before every backslash too, so that a backslash the player typed stays a backslash.
- `lower` on both sides makes `board` find `Board` too. SQLite's `LIKE` would do that for plain letters on its own, but Postgres's doesn't.
- A `\` at the end of a line in a Rust string skips the line break and the spaces after it, so the SQL is one line with single spaces.

In `src/app/boards/number.rs`, add the input to the components:

```rust
        input::input,
```

Add a signal for the word, after the one for the order:

```rust
    let word = signal(cx, String::new);
```

Put the box in the row, after the toggle group and before the row's `</div>`:

```rust
            <div class="min-w-48 flex-1">
                input(
                    attrs: attributes! {
                        type="search"
                        placeholder="Find a word"
                        aria-label="Find a word"
                        @input=$(|e: Event| word.set(e.target.value))
                    }
                )
            </div>
```

Pass the word to the shard as well:

```rust
        note_list(board: board.number, order: $(order.get()), word: $(word.get()))
```

And replace the shard once more:

```rust
/// The notes on a board, in the order the player picked and with the word they
/// typed. The server renders the list again whenever either changes.
#[shard]
async fn note_list(cx: &Cx, board: i64, order: String, word: String) -> Result<impl View> {
    let order: Order = order.parse().map_err(bad_request)?;
    let notes = notes::on_board(db(cx), board, order, word.trim()).await?;
    let none = if word.trim().is_empty() {
        "No notes yet."
    } else {
        "No notes have that word."
    };
    Ok(view! {
        if notes.is_empty() {
            <p>(none)</p>
        } else {
            <ul class="space-y-3">
                #[key(note.id)]
                for note in notes {
                    note_card(note: note)
                }
            </ul>
        }
    })
}
```

`word.trim()` drops the spaces around the word, and an empty list now says why it's empty.

Save, reload, and type `board` in the box. With every letter the list changes, and at the end two notes are left: the one-star note, with Board in it, and the one about the board flashing. Type it again as `BOARD`, and the same two stay.

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** The list changed under my fingers, and the box kept my cursor the whole time!

### Why does the box keep the cursor?

Because the box isn't in the shard. The server only renders the list again, and the browser only swaps the list, so the box and the form above it stay as they are. Every letter you type changes the signal and sends a request. A new request cancels any earlier one that hasn't been answered yet, so the list always ends with the last word you typed.

<details class="deeper">
<summary>Go deeper: how the browser fits the new list in</summary>

The shard's new HTML doesn't simply replace the old. The browser walks through both and updates the elements that are already there, which keeps things such as focus and the text in a box. To match an old element to a new one, it uses the `id` when there is one, and the place and the tag when there isn't.

Without ids, sorting would keep the first card in first place and change only its text and stars. With the ids from `element_id(cx)`, each card moves with its note, and so does a Me too button that has focus. You can see it in your browser's developer tools: in the Elements tab, the `<li>` with a given `id` holds the same note whichever order you pick. The Network tab shows a POST to a path under `/_topcoat/runtime/shards/` for every change, with the arguments it sent.

</details>

## Test the orders and the search

`on_board` takes an order and a word now, so the tests that call it need both. In the tests in `src/features/notes.rs`, change the line in `lists_a_boards_notes_newest_first` that reads the notes:

```rust
        let notes = on_board(&db, 3, Order::Newest, "").await.unwrap();
```

The line in `counts_who_agrees` that finds the note's id:

```rust
        let id = on_board(&db, 3, Order::Newest, "").await.unwrap()[0].id;
```

And the line that checks the count, which becomes two:

```rust
        let notes = on_board(&db, 3, Order::Newest, "").await.unwrap();
        assert_eq!(notes[0].me_too, 2);
```

Then add two tests at the end of the test module:

```rust
    #[tokio::test]
    async fn sorts_and_finds_notes() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        add(&db, 3, "Fun", 5).await.unwrap();
        add(&db, 3, "Hard, but 100% fair", 4).await.unwrap();
        let oldest = on_board(&db, 3, Order::Newest, "").await.unwrap()[2].id;
        agree(&db, oldest).await.unwrap();
        let newest = ["Hard, but 100% fair", "Fun", "Too hard"];
        assert_eq!(bodies(&db, Order::Newest, "").await, newest);
        let agreed = ["Too hard", "Hard, but 100% fair", "Fun"];
        assert_eq!(bodies(&db, Order::MostAgreed, "").await, agreed);
        let fewest = ["Too hard", "Hard, but 100% fair", "Fun"];
        assert_eq!(bodies(&db, Order::FewestStars, "").await, fewest);
        let hard = ["Hard, but 100% fair", "Too hard"];
        assert_eq!(bodies(&db, Order::Newest, "HARD").await, hard);
        let percent = ["Hard, but 100% fair"];
        assert_eq!(bodies(&db, Order::Newest, "%").await, percent);
        assert!(bodies(&db, Order::Newest, "_").await.is_empty());
    }

    /// The bodies of the notes that `on_board` finds on board 3.
    async fn bodies(db: &SqlitePool, order: Order, word: &str) -> Vec<String> {
        let notes = on_board(db, 3, order, word).await.unwrap();
        notes.into_iter().map(|note| note.body).collect()
    }

    #[test]
    fn reads_an_order_by_its_name() {
        assert_eq!("agreed".parse(), Ok(Order::MostAgreed));
        assert!("id; DROP TABLE notes".parse::<Order>().is_err());
    }
```

The first test leaves three notes, has one player agree with the oldest, and checks every order. Then it checks the search: `HARD` finds both notes with hard in them, `%` finds only the note with a percent sign, and `_` finds none, because no note has an underscore. Without `pattern`, `%` and `_` would both find all three. `bodies` is a helper that only the tests use, so it sits in the test module. The second test makes sure that a name the shard doesn't know, even one that looks like SQL, is refused.

```bash
cargo test
```

```text
running 8 tests
...
test features::notes::tests::sorts_and_finds_notes ... ok
...
test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
```

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Three orders, a search that ignores case and can't be fooled by a percent sign, and eight tests that say so.

### Can a player ask for another board's notes?

Yes. The board's number goes to the browser with the page, and comes back with every request to the shard, so a player can send any number. A request to a shard runs only the shard, not the page around it, so nothing else checks it. Here that's fine, because every board's notes are on its public page anyway. In chapter 10 some things become private to the game's maker, and then every shard and procedure that shows them checks who's asking.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all eight tests pass:

```text
test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
```

Commit your work:

```bash
git add .
git commit -m "Sort a board's notes and find a word in them"
```

## Make it yours

Two small challenges to try on your own. Chapter 10 works the same with or without them.

1. **Most stars.** A fourth toggle, Most stars, puts the five-star notes first and the notes without stars last.
2. **How many.** Above the list, a line says how many notes it holds, such as 6 notes, or 1 note when there's only one.

<details>
<summary>Show the answers</summary>

1. Give `Order` a fourth variant, after `FewestStars`:

   ```rust
       /// The note with the most stars first, and the notes without stars last.
       MostStars,
   ```

   The compiler now asks for its SQL. Add it to the `match` in `sql`:

   ```rust
               Order::MostStars => "stars IS NULL, stars DESC, id DESC",
   ```

   Give it a name in `from_str`:

   ```rust
               "most" => Ok(Order::MostStars),
   ```

   And a toggle, with the same name, in `ORDERS`, which now holds four:

   ```rust
   const ORDERS: [(&str, &str); 4] = [
       ("newest", "Newest"),
       ("agreed", "Most agreed"),
       ("fewest", "Fewest stars"),
       ("most", "Most stars"),
   ];
   ```

2. In the shard, before the `<ul>`:

   ```rust
               <p class="text-sm text-muted-foreground">
                   (notes.len())
                   if notes.len() == 1 {
                       " note"
                   } else {
                       " notes"
                   }
               </p>
   ```

   The shard renders it again with the list, so a search updates the number too.

</details>

If you added them, take them out again before chapter 10, so that your pages match its pictures.

## Recap

- A shard is a component the server renders again on its own. It renders with the page first, and again whenever an expression passed to it changes.
- `element_id(cx)` gives an element an `id` from its component's identity, so the browser can match the old cards to the new ones.
- An enum lists every value a type can have, and a `match` must cover them all.
- `FromStr` is the trait behind `parse`. The shard parses the order the browser sends, and refuses a name it doesn't know.
- sqlx refuses SQL built at run time until you wrap it in `AssertSqlSafe`, after checking that no player's text is in it.
- In a `LIKE` pattern, `%` and `_` are wildcards. `ESCAPE` lets a pattern search for them as they are.
- Every argument of a shard comes back from the browser, so the shard checks it, just like a procedure does.

The finished code for this chapter is in [`steps/09-sort-and-filter`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/09-sort-and-filter). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** So far, anyone who finds the site can do anything on it. Next, the game's maker gets a password, and a page of their own that nobody else can open.
