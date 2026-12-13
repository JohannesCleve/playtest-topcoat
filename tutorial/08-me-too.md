---
title: Me too
chapter: 8
part: A page that reacts
description: A button that asks the server to count one more player who agrees.
endsWith: A Me too button on every note, which counts one more player who agrees without loading the page again, and keeps the count in the database
minutes: 45
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/08-me-too
---

# 8. Me too

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** When three players get stuck on the same board, the game's maker should know it's three and not one. Today every note gets a Me too button!

In chapter 7 the browser worked things out on its own. A Me too count is different: it lives in the database, so only the server can add one to it. This chapter gives every note a count and a button. A click calls a function on the server, which adds one and sends back the new count, and only the number on the button changes, without loading the page again. On the way, the router learns to find functions like that, and the page learns why every note needs a key. This is where the chapter ends:

![The notes of board 3, each in a navy card with an outlined button under its text. The newest note, with four coral stars and The last move made me laugh out loud, has the button Me too: 2. The next, The board flashing when it clears is my favourite part, says Me too: 0. Then I was stuck here for ages. Is there a hint for this one? says Me too: 1, and Took me four tries, but the last tap felt great. says Me too: 0.](images/08-board.png)

**You will end with** a Me too button on every note, which counts one more player who agrees without loading the page again, and keeps the count in the database.

## A column for the count

Start the dev server, as in every chapter:

```bash
topcoat dev
```

In the `migrations` folder, make `0004_me_too.sql`:

```sql
-- How many players agree with a note. Every note starts with none.
ALTER TABLE notes ADD COLUMN me_too INTEGER NOT NULL DEFAULT 0;
```

`DEFAULT 0` gives every note a count of 0, the old notes as well as every new one. With a value for every row, the column can be `NOT NULL`, unlike the stars in chapter 7. Save, wait for the dev server, and look:

```bash
sqlite3 playtest.db "SELECT me_too, body FROM notes"
```

```text
0|Took me four tries, but the last tap felt great.
0|I was stuck here for ages. Is there a hint for this one?
0|The board flashing when it clears is my favourite part.
0|The last move made me laugh out loud.
```

## Count one more

In `src/features/notes.rs`, a note gets its count. It gets its `id` back too: chapter 6 left it out because nothing read it, and the button needs it now, to say which note it agrees with.

```rust
pub struct Note {
    pub id: i64,
    pub body: String,
    pub stars: Option<i64>,
    pub me_too: i64,
}
```

`on_board` reads both:

```rust
    sqlx::query_as("SELECT id, body, stars, me_too FROM notes WHERE board = ? ORDER BY id DESC")
```

And a new function adds one. Put it after `add`, before the tests:

```rust
/// Counts one more player who agrees with a note, and returns how many agree
/// now, or nothing if there's no such note.
pub async fn agree(db: &SqlitePool, id: i64) -> sqlx::Result<Option<i64>> {
    sqlx::query_scalar("UPDATE notes SET me_too = me_too + 1 WHERE id = ? RETURNING me_too")
        .bind(id)
        .fetch_optional(db)
        .await
}
```

- `UPDATE notes SET me_too = me_too + 1` adds one to the count, and `WHERE id = ?` keeps it to one note. The database does the adding itself, so two players who click at the same moment both count.
- `RETURNING me_too` makes the `UPDATE` give back the new count, so the page doesn't need a second query to read it.
- `fetch_optional` gives `None` when no row matched, which means there's no note with that id.

Then a test, at the end of the test module:

```rust
    #[tokio::test]
    async fn counts_who_agrees() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        let id = on_board(&db, 3).await.unwrap()[0].id;
        assert_eq!(agree(&db, id).await.unwrap(), Some(1));
        assert_eq!(agree(&db, id).await.unwrap(), Some(2));
        assert_eq!(on_board(&db, 3).await.unwrap()[0].me_too, 2);
        assert_eq!(agree(&db, id + 1).await.unwrap(), None);
    }
```

It counts twice, checks that the count was kept, and asks for a note that isn't there. Run the tests:

```bash
cargo test
```

```text
running 6 tests
...
test features::notes::tests::counts_who_agrees ... ok

test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
```

## Procedures, and how the router finds them

The button will call `agree` through a **procedure**: a server function that the browser can call from a runtime expression. The browser sends the arguments, the server runs the function, and the result comes back to the browser. How Topcoat thinks shows one under [Procedures](https://johannescleve.com/guides/how-topcoat-thinks/#procedures).

A procedure has a path of its own, under `/_topcoat/`, and the router must know about it. `module_router!()` only registers the pages, layouts and routes of the module tree. The rest comes from **discovery**: `.discover()` collects everything in the program that's marked for it, such as procedures, shards and fonts. In `src/app.rs`, add `RouterBuilderDiscoverExt` to the names from `router`:

```rust
        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode, error::NotFoundError, href,
        layout, module_router, not_found, page, request,
```

Then replace `.font(FREDOKA)` with `.discover()`, so the router reads:

```rust
    module_router!()
        .with(db)
        .discover()
        .assets(AssetBundle::load().unwrap())
        .layer(RuntimeLayer::new())
        .build()
```

`.font` is gone, so `RouterBuilderFontExt` is too:

```rust
    font::{Font, fontsource::fontsource_font},
```

Save. The site looks the same, Fredoka included.

### Why does `.font(FREDOKA)` go?

Because `.discover()` finds the font too: `fontsource_font!` marks it for discovery. With both lines, the router gets the font's stylesheet twice, and the site stops as it starts:

```text
thread 'main' (671812) panicked at src/app.rs:35:10:
duplicate route registered for `GET /_topcoat/fonts/Fredoka-0f7af39ca27531ef.css`
...
  application exited (exit status: 101)
```

A path can only have one handler, so the router refuses to guess which one you meant.

## A card for every note

Each note needs a count of its own in the browser, so each note gets a component of its own, with its own signal. In `src/app/boards/number.rs`, add `procedure` to the names from `runtime`:

```rust
    runtime::{Event, procedure, signal},
```

The button's variant and size come with the button:

```rust
        button::{ButtonSize, ButtonVariant, button},
```

And `Note`, from the notes module:

```rust
        notes::{self, MAX_LEN, MAX_STARS, Note},
```

Before the form's component, add the card's component and the procedure it calls:

```rust
/// One note, with its stars and a button for players who agree.
#[component]
async fn note_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let count = signal(cx, || note.me_too);
    Ok(view! {
        card(
            card_content(
                if let Some(stars) = note.stars {
                    <p
                        class="text-primary"
                        role="img"
                        aria-label=(format!("{stars} of 5 stars"))
                    >
                        for n in 1..=MAX_STARS {
                            if n <= stars {
                                "★"
                            } else {
                                "☆"
                            }
                        }
                    </p>
                }
                <p>(&note.body)</p>
                button(
                    variant: ButtonVariant::Outline,
                    size: ButtonSize::Sm,
                    attrs: attributes! {
                        type="button"
                        class="mt-3"
                        @click=$(async |_e: Event| {
                            let total = me_too(id).await;
                            count.set(total);
                        })
                    },
                    "Me too: "
                    $(count.get())
                )
            )
        )
    })
}

/// Counts one more player who agrees with a note, and returns how many agree now.
#[procedure]
async fn me_too(cx: &Cx, id: i64) -> Result<i64> {
    Ok(notes::agree(db(cx), id).await?.ok_or_not_found()?)
}
```

The card:

- The stars and the body are the ones from chapter 7, moved into the component.
- `signal(cx, || note.me_too)` starts each card's count at the note's count in the database.
- `let id = note.id` copies the id out of the note, so the click handler can use it. Its value goes to the browser with the page, as `n` did for the stars.
- `@click=$(async |_e: Event| ...)` is an `async` closure. `me_too(id).await` calls the procedure and waits for its answer. You don't pass `cx`, because Topcoat supplies it on the server. Here Rust can't work out the type of `_e` on its own, so it's written out as `Event`, which chapter 7 imported.
- `count.set(total)` puts the server's answer in the signal, and only the number on the button changes.
- `ButtonVariant::Outline` and `ButtonSize::Sm` make a small button with a thin border, quieter than the form's coral one.

The procedure:

- `#[procedure]` turns an async function into a procedure. Its first argument is `cx`, as for a page, and the others travel from the browser. Its result travels back, so its types must be ones that runtime expressions understand, such as `i64`.
- `ok_or_not_found()` turns a missing note into Not Found, as `board(cx)` does for a missing board.

Last, the page uses the card. In the function `page`, replace the loop over the notes with this one:

```rust
                for note in notes {
                    <li>note_card(note: note)</li>
                }
```

`for note in notes` hands each note to its card, which keeps it, rather than lending it.

Save, and reload `/boards/3`.

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** "internal server error"! The page was fine a minute ago. What's the terminal saying?

```text
thread 'tokio-rt-worker' (673177) panicked at src/app/boards/number.rs:80:17:
ambiguous identity: `for` loop at src/app/boards/number.rs:54:8 repeats without a key attribute; add `#[key(...)]` to give each iteration its own identity
```

The panic points at two places: the `signal` call in `note_card`, and the page's `view!`, where the loop is. Every signal has an **identity**, which the runtime uses to tell it apart from the others on the page. Topcoat builds it from where the signal is made: in which component, inside which loop. Four cards from one loop would give four signals the same identity, so Topcoat stops rather than mix up their counts. A **key** tells the iterations apart. Put one on the loop:

```rust
                #[key(note.id)]
                for note in notes {
```

`#[key(note.id)]` names each iteration after its note's id, which no other note has. Save, and the page is back, with a Me too button under every note.

### Why didn't the stars need a key?

The loop over the five stars makes buttons, but no signals. Its expressions read the one `stars` signal, which `note_form` makes outside the loop. A loop only needs a key when something inside it needs an identity, such as a signal. How Topcoat thinks shows keys at work under [Shards](https://johannescleve.com/guides/how-topcoat-thinks/#shards), where a list changes order and every card keeps its own signal.

## Agree with a note

Click Me too on the newest note twice, and once on "I was stuck here for ages". Each click adds one, and nothing else on the page moves. Now reload. The counts stay, because they're in the database:

![The notes of board 3 after a reload: Me too: 2 under the newest note, Me too: 0 under the next, Me too: 1 under I was stuck here for ages. Is there a hint for this one?, and Me too: 0 under the oldest.](images/08-board.png)

The database agrees:

```bash
sqlite3 playtest.db "SELECT me_too, body FROM notes"
```

```text
0|Took me four tries, but the last tap felt great.
1|I was stuck here for ages. Is there a hint for this one?
0|The board flashing when it clears is my favourite part.
2|The last move made me laugh out loud.
```

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** A function on the server, called from a click in the browser, and I never wrote a fetch or a JSON parser. The count just comes back!

> ![Pip, thinking](images/pip-thinking.svg)
>
> **Pip:** I just clicked Me too three times on my own note. Three players agree with me, and all three are me.

### Can a player count twice?

Yes. Two clicks are two players to the server, even when they're both you. The server can't tell who clicks without knowing who the players are, and this site doesn't ask. For a playtest among friends that's fine. A public site would remember who agreed, with an account or a cookie. One of the challenges below at least stops a second click on the same page.

A player could also call the procedure without the page at all. A procedure is a POST request to its own path, under `/_topcoat/runtime/procedures/`, and anyone can send one with any id in it. That's why `me_too` checks the id, and Topcoat's docs say the same: validate a procedure's arguments inside the procedure, because callers can send their own requests.

<details class="deeper">
<summary>Go deeper: when a click does nothing</summary>

If a procedure fails, the browser's expression fails with it, and the page doesn't change. The server's error doesn't reach the browser: it only sees that the call failed. So when a click does nothing, open your browser's developer tools and look at the console. Without `.discover()`, for example, the procedure has no path, and the console says the procedure call failed with 404 Not Found. The Network tab shows the POST itself, with the arguments it sent and the answer it got.

</details>

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all six tests pass:

```text
test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
```

Commit your work:

```bash
git add .
git commit -m "Let players agree with a note"
```

## Make it yours

Two small challenges to try on your own. Chapter 9 works the same with or without them.

1. **One click each.** After a click, the button stays disabled until the page is loaded again.
2. **Nobody yet.** While nobody agrees, the button says only Me too. From the first click on, it shows the count next to it.

<details>
<summary>Show the answers</summary>

1. Give each card a second signal, under the first:

   ```rust
       let agreed = signal(cx, || false);
   ```

   Disable the button with it, after its class:

   ```rust
                           :disabled=$(agreed.get())
   ```

   And set it first thing in the click handler:

   ```rust
                               agreed.set(true);
   ```

   The signal lives in the browser, so a reload starts it at `false` again. It stops a slip of the finger, not a player who means to count twice.

2. Put the count in a span of its own, hidden while it's 0:

   ```rust
                       "Me too"
                       <span :hidden=$(count.get() == 0_i64)>$(count.get())</span>
   ```

   The button lays out its children in a row with a gap, so the count sits a little apart from the words, such as Me too 2.

</details>

If you added them, take them out again before chapter 9, so that your pages match its pictures.

## Recap

- `DEFAULT 0` gives every row a value, so a new column can be `NOT NULL`.
- `UPDATE ... SET me_too = me_too + 1 ... RETURNING me_too` adds one in the database and gives back the new count in the same query.
- A procedure is a server function the browser calls from a runtime expression, with `.await`. Its arguments and result travel between Rust and JavaScript.
- `.discover()` registers procedures, shards and fonts. A path registered twice stops the site as it starts.
- A signal made in a loop needs a key on the loop, such as `#[key(note.id)]`, to give each iteration its own identity.
- Anyone can call a procedure, so it checks its arguments like a route checks a form.

The finished code for this chapter is in [`steps/08-me-too`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/08-me-too). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** Board 3 has four notes, and some boards will have forty. Next, players sort and filter a board's notes, and the server sends back just the list, new, while the rest of the page stays put.
