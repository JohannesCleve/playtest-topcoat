---
title: Stars and counters
chapter: 7
part: A page that reacts
description: Pick a note's stars and count its bytes as you type, with signals written in Rust.
endsWith: A note form where players pick from one to five stars, a counter that keeps up as they type, and a button that waits until the note is ready, all of it running in the browser
minutes: 55
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/07-stars-and-counters
---

# 7. Stars and counters

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Until now, every page was finished when it left the server. Today the page wakes up! It counts as you type and lights up stars as you pick them, and it's all still Rust.

Every page so far was done when the server sent it, and the browser only showed it. This chapter's form changes in the browser while a player fills it in. First Topcoat's runtime joins the site, with a feature, a layer and a script. Then a counter under the note's box keeps up with every key, and the button waits until there's a note to send. Last, a row of stars lets players say how much they enjoyed a board, a new column keeps the stars, and every note shows them. This is where the chapter ends:

![The page of board 3. Under the line Tier TIDE, a label says Your stars above five large stars, the first two coral and the other three a dim blue grey. Below them, the label Your note and a text box holding Déjà vu! It felt like board 1, but harder., with the counter 44 of 500 bytes under the box. The coral button Leave the note is lit. Below it, the newest note's card starts with four coral stars and an empty fifth, above The last move made me laugh out loud. The older notes under it have no stars.](images/07-board.png)

**You will end with** a note form where players pick from one to five stars, a counter that keeps up as they type, and a button that waits until the note is ready, all of it running in the browser.

## The runtime

Start the dev server, as in every chapter:

```bash
topcoat dev
```

Topcoat's **runtime** is the part of Topcoat that runs in the browser. You write what the page does there in Rust, next to the HTML, and Topcoat turns that code into JavaScript and sends it with the page. It takes three small changes. First the feature: in `Cargo.toml`, add `"runtime"` to Topcoat's features, between `"router"` and `"serve"`:

```toml
topcoat = { version = "0.12.1", default-features = false, features = ["asset", "discover", "font-fontsource", "metadata", "router", "runtime", "serve", "tailwind", "ui", "view"] }
```

Then the layer. In `src/app.rs`, add `RuntimeLayer` to the names from `topcoat`, above `tailwind`:

```rust
    runtime::RuntimeLayer,
    tailwind,
```

And add the layer to the router, after the assets:

```rust
        .assets(AssetBundle::load().unwrap())
        .layer(RuntimeLayer::new())
        .build()
```

Last, the script. In the layout's `<head>`, before the dev server's script:

```rust
                topcoat::font::link(font: FREDOKA)
                topcoat::runtime::script()
                topcoat::dev::script()
```

- `topcoat::runtime::script()` writes the `<script>` tag that loads the runtime in the browser. The script itself is one of the site's assets.
- `RuntimeLayer` answers the runtime when it asks the server for something. This chapter doesn't need that yet, but chapters 8 and 9 will, and `script()` panics without the layer.

Save. The pages look just the same, because nothing on them uses the runtime yet.

## A counter that keeps up

The counter goes in the note form, in `src/app/boards/number.rs`. Add two names from `topcoat`, above the `view` line:

```rust
    runtime::{Event, signal},
    view::{View, attributes, component, element_id, view},
```

The counter compares the note's length with the longest note the server keeps, so the page needs `MAX_LEN` too. Change the `notes` line in the second `use` block:

```rust
        notes::{self, MAX_LEN},
```

Then replace the function `note_form` with this version:

```rust
/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    let text = signal(cx, String::new);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                    @input=$(|e: Event| text.set(e.target.value))
                }
            )
            <p
                class="text-sm text-muted-foreground data-over:text-destructive"
                :data-over=$(text.get().len() > MAX_LEN)
            >
                $(text.get().len())
                " of 500 bytes"
            </p>
            button(
                attrs: attributes! {
                    type="submit"
                    :disabled=$({
                        let text = text.get();
                        if text.len() > MAX_LEN { true } else { text.trim().is_empty() }
                    })
                },
                "Leave the note"
            )
        </form>
    })
}
```

- `signal(cx, String::new)` makes a **signal**: a value that lives in the browser. The server picks its first value, an empty `String`, and sends it with the page. After that, the browser keeps it.
- `$(...)` is a **runtime expression**: Rust that runs in two places. The server runs it once while it builds the page, so the first HTML already says `0 of 500 bytes`. The browser runs it again, as JavaScript, every time a signal it reads changes.
- `@input=$(...)` is an **event handler**, an attribute that starts with `@`. Its value is a closure, which the browser calls when the event happens. `input` happens on every change to the text, and `e.target.value` is the text in the box now. `text.set` stores it in the signal, and everything that reads the signal updates.
- `:data-over=$(...)` is a **bind attribute**, one that starts with `:`. The browser sets it again whenever its expression's value changes. `data-over` is there while the note is too long, and the Tailwind class `data-over:text-destructive` turns the counter the deeper coral while it is.
- `:disabled=$(...)` keeps the button disabled while the note is blank or too long. The `if` stands in for `||`, which Topcoat 0.12.1's expressions don't have.
- `attributes!` takes event handlers and bind attributes too, and the components put them on their elements like any other attribute.

Save, open http://127.0.0.1:3000/boards/3, and type. The counter keeps up with every key, and the button lights up once there's text. Type three spaces, and it goes dark again, because `trim` takes them away. That closes the gap Pip fell into in chapter 6, so a player never sees the router's bare message.

Now type `Déjà vu!`. That's 8 characters, but the counter says 10 bytes, because é and à take two bytes each. The server's `check` counts bytes too, so the counter and the server always agree about what's too long. How Topcoat thinks explains how the browser counts the same way Rust does, under [Why does the counter say bytes?](https://johannescleve.com/guides/how-topcoat-thinks/#why-does-the-counter-say-bytes)

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** But players count letters, not bytes! Rust counts letters with `chars().count()`. What happens if the counter does that?

Try it. Change the counter's expression:

```rust
                $(text.get().chars().count())
```

Save, and the dev server stops at it:

```text
  build failed
error[E0599]: no method named `chars` found for struct `StringSurrogate` in the current scope
  --> src/app/boards/number.rs:97:30
...
   |                              ^^^^^ method not found in `StringSurrogate`
```

Rust may follow it with an internal compiler error about incremental compilation. That one is about the compiler's own cache, not your code, and it goes away with the next good build.

A runtime expression must also work as JavaScript, so the browser can't run just any Rust. Inside `$(...)`, a `String` is a `StringSurrogate`, Topcoat's stand-in with only the methods it knows how to run in the browser, such as `len`, `trim` and `is_empty`. `chars` isn't one of them in Topcoat 0.12.1, and the compiler catches that before the page ever reaches a browser.

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** I thought the browser would know all of Rust! It only knows what Topcoat has taught it, and Topcoat's docs call the runtime highly experimental. At least the compiler tells me straight away.

Put `len()` back, and save:

```rust
                $(text.get().len())
```

## A column for the stars

A note's stars go in the database. In the `migrations` folder, make `0003_stars.sql`:

```sql
-- How much a player enjoyed the board, from 1 to 5 stars. Notes from before
-- the stars have none.
ALTER TABLE notes ADD COLUMN stars INTEGER;
```

`ALTER TABLE` changes a table that exists, and `ADD COLUMN` gives it a new column. The column has no `NOT NULL`, because the notes you left in chapter 6 have no stars, and they keep the value `NULL`, which means nothing. Save, wait for the dev server, and look:

```bash
sqlite3 playtest.db "SELECT stars, body FROM notes"
```

```text
|Took me four tries, but the last tap felt great.
|I was stuck here for ages. Is there a hint for this one?
|The board flashing when it clears is my favourite part.
```

`sqlite3` puts a `|` between the columns, and a `NULL` prints as nothing.

## Stars in the notes module

In `src/features/notes.rs`, add a second constant, after `MAX_LEN`:

```rust
/// The most stars a note can give its board.
pub const MAX_STARS: i64 = 5;
```

A note gets its stars, as an `Option`, because the old notes have none:

```rust
pub struct Note {
    pub body: String,
    pub stars: Option<i64>,
}
```

`check` checks the stars too. Change its first line, and add the new rule after the rule for long notes:

```rust
pub fn check(body: &str, stars: i64) -> Result<&str, &'static str> {
```

```rust
    if !(1..=MAX_STARS).contains(&stars) {
        return Err("a note needs from 1 to 5 stars");
    }
```

`1..=MAX_STARS` is the range from 1 to 5, both included, and `contains` says whether the stars are in it.

`on_board` reads the stars, and `add` keeps them:

```rust
    sqlx::query_as("SELECT body, stars FROM notes WHERE board = ? ORDER BY id DESC")
```

```rust
/// Keeps a note on a board, with its stars.
pub async fn add(db: &SqlitePool, board: i64, body: &str, stars: i64) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO notes (board, body, stars) VALUES (?, ?, ?)")
        .bind(board)
        .bind(body)
        .bind(stars)
```

The tests call `check` and `add`, so they change too. In `checks_a_note`, every note gets stars, and four new lines try the edges of the stars:

```rust
        assert_eq!(check("  Too hard!  ", 2), Ok("Too hard!"));
        assert!(check("   ", 2).is_err());
        assert!(check(&"a".repeat(MAX_LEN), 2).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1), 2).is_err());
        assert!(check("Fun", 1).is_ok());
        assert!(check("Fun", MAX_STARS).is_ok());
        assert!(check("Fun", 0).is_err());
        assert!(check("Fun", MAX_STARS + 1).is_err());
```

In `lists_a_boards_notes_newest_first`, the notes get stars, and the test checks that they come back:

```rust
        add(&db, 3, "First", 4).await.unwrap();
        add(&db, 1, "Elsewhere", 2).await.unwrap();
        add(&db, 3, "Second", 5).await.unwrap();
```

```rust
        assert_eq!(bodies, ["Second", "First"]);
        assert_eq!(notes[0].stars, Some(5));
```

And the note on board 9 gets stars as well:

```rust
        assert!(add(&db, 9, "Lost", 3).await.is_err());
```

Save. The dev server now says the build failed, because the route still calls `check` and `add` the old way:

```text
  build failed
error[E0061]: this function takes 2 arguments but 1 argument was supplied
```

## Stars on the page

Back in `src/app/boards/number.rs`, the route comes first. Add the stars to the form's fields:

```rust
struct NewNote {
    body: String,
    stars: i64,
}
```

And pass them to `check` and `add`:

```rust
    let body = notes::check(&note.body, note.stars).map_err(bad_request)?;
    notes::add(db(cx), board.number, body, note.stars).await?;
```

The page needs `MAX_STARS`:

```rust
        notes::{self, MAX_LEN, MAX_STARS},
```

In `note_form`, a second signal holds the stars, under the first:

```rust
    let stars = signal(cx, || 0_i64);
```

Right after the `<form ...>` line, add the stars and a hidden field that carries them:

```rust
            <fieldset class="space-y-2">
                <legend class="text-sm leading-none font-medium">"Your stars"</legend>
                <div class="flex gap-1">
                    for n in 1..=MAX_STARS {
                        <button
                            type="button"
                            aria-label=(format!("{n} stars"))
                            class="text-3xl text-muted-foreground data-on:text-primary"
                            :data-on=$(stars.get() >= n)
                            :aria-pressed=$(if stars.get() == n {
                                "true"
                            } else {
                                "false"
                            })
                            @click=$(|_e| stars.set(n))
                        >
                            "★"
                        </button>
                    }
                </div>
            </fieldset>
            <input type="hidden" name="stars" :value=$(stars.get())>
```

And make the button wait for the stars too, in its `:disabled` expression:

```rust
                        let text = text.get();
                        if stars.get() == 0_i64 {
                            true
                        } else if text.len() > MAX_LEN {
                            true
                        } else {
                            text.trim().is_empty()
                        }
```

- The signal `stars` starts at 0, which means no star yet. Its value travels to the browser, so Rust needs its exact type, and `0_i64` gives it.
- `for n in 1..=MAX_STARS` runs on the server, and makes five buttons. Each button's expressions use its own `n`, and the server sends that value along with the page.
- `@click=$(|_e| stars.set(n))` picks a number of stars. `_e` is the event, which this handler doesn't need.
- `:data-on=$(stars.get() >= n)` lights every star up to the one that's picked, and `data-on:text-primary` turns them coral.
- `:aria-pressed` tells a screen reader which star is picked. `aria-pressed` takes the words `"true"` and `"false"`, rather than being there or not, so the expression gives a string.
- `type="button"` keeps a star from sending the form. Without it, a button in a form is a submit button.
- A `<fieldset>` groups the stars, and its `<legend>` names them, the way a label names one field.
- `<input type="hidden" name="stars" ...>` is a form field that nobody sees. Its bind attribute keeps its value in step with the signal, so the form sends the stars along with the note.
- In `stars.get() == 0_i64`, a bare `0` would be a `usize` inside a runtime expression, and a `usize` can't be compared with the signal's `i64`. So the 0 says its type here too.

Last, every note shows its stars. In the function `page`, replace the line with the note's card:

```rust
                    <li>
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
                            )
                        )
                    </li>
```

- `if let Some(stars) = note.stars` leaves the stars out for the old notes, which have none.
- The loop writes a filled star for every star the note gave, and an empty one for the rest. This loop runs on the server only, because it's not inside `$(...)`.
- `role="img"` and `aria-label` make the five stars one picture for a screen reader, which reads "4 of 5 stars" rather than five symbols.

Save, and reload `/boards/3`. Pick four stars, write a note, and leave it. It comes back at the top, with its stars:

![The page of board 3 with two stars picked and a note typed, Déjà vu! It felt like board 1, but harder., which the counter makes 44 of 500 bytes. Under the form, the newest note shows four coral stars and an empty one above The last move made me laugh out loud, and the older notes below it show no stars.](images/07-board.png)

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Look at them light up! Five buttons, two signals, and not one line of JavaScript.

### Can players send any stars they like?

They can try. The hidden field is a form field like any other, and anyone can send a request with any value in it, or none at all. The server turns both away:

```bash
curl -s -w "\n%{http_code}\n" --data-urlencode "body=Hello" http://127.0.0.1:3000/boards/3
```

```text
bad request: invalid form value: missing field `stars` (at `.`)
400
```

```bash
curl -s -w "\n%{http_code}\n" --data-urlencode "body=Hello" --data-urlencode "stars=9" http://127.0.0.1:3000/boards/3
```

```text
bad request: a note needs from 1 to 5 stars
400
```

The first is `Form` at work: `NewNote` has a field `stars`, and the request had none. The second is your `check`. The browser's rules are for the players, and the server's rules are for the data, just as in chapter 6.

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
git commit -m "Let players pick stars, and count bytes as they type"
```

## Make it yours

Two small challenges to try on your own. Chapter 8 works the same with or without them.

1. **Say how many.** Next to the stars, show how many are picked, such as "3 of 5", and nothing before a star is picked.
2. **Start over.** Under the stars, add a button that clears them. It shows only while a star is picked.

<details>
<summary>Show the answers</summary>

1. In `note_form`, after the loop's closing brace and before the `</div>` of the stars, add:

   ```rust
                       <span
                           class="self-center pl-2 text-sm text-muted-foreground"
                           :hidden=$(stars.get() == 0_i64)
                       >
                           $(stars.get())
                           " of 5"
                       </span>
   ```

   `hidden` is a boolean attribute, like `disabled`. Bound to an expression, it's there while no star is picked, and the browser hides the span.

2. Before `</fieldset>`, add:

   ```rust
                   <button
                       type="button"
                       class="text-sm text-primary"
                       :hidden=$(stars.get() == 0_i64)
                       @click=$(|_e| stars.set(0_i64))
                   >
                       "Clear the stars"
                   </button>
   ```

   Setting the signal back to 0 turns every star off, empties the hidden field and disables the button again, because they all read the same signal.

</details>

If you added them, take them out again before chapter 8, so that your pages match its pictures.

## Recap

- Topcoat's runtime takes a feature, a layer and a script, and then pages can react in the browser.
- A signal holds a value in the browser. The server gives it its first value.
- A runtime expression, `$(...)`, runs on the server for the first HTML, and in the browser whenever a signal it reads changes.
- An event handler, `@event=$(...)`, changes signals. A bind attribute, `:name=$(...)`, follows them.
- Inside `$(...)`, only what Topcoat can run in the browser compiles. The compiler says so when something isn't, such as `chars`.
- `ALTER TABLE ... ADD COLUMN` adds a column to a table that has rows, and the old rows get `NULL`.
- A hidden field carries a signal's value with the form. The server checks it like any other field.

The finished code for this chapter is in [`steps/07-stars-and-counters`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/07-stars-and-counters). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** The form reacts, but the notes just sit there. Next, every note gets a Me too button, and a click asks the server to count one more player who agrees, without loading the page again.
