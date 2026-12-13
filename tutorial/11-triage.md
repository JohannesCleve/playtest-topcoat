---
title: Triage
chapter: 11
part: The owner's side
description: Mark each note as fixed, planned or won't fix, and show players what happened to it.
endsWith: Toggles in the inbox that give each note a status, a procedure that only the game's maker can call, and a badge on the board that shows players what happened to their note
minutes: 45
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/11-triage
---

# 11. Triage

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** The game's maker has an inbox and a key to it. Today they answer the notes, and the players get to see the answers!

A playtest is only worth something when its notes lead somewhere. Sorting through reports to decide what happens to each one is called **triage**, and this chapter gives the maker the tools for it. First each note gets a status in the database: open, planned, fixed or won't fix. Then the statuses become a Rust type. Then the inbox gets a row of toggles on every card, backed by a procedure that only the signed-in maker may call. Last, the board's page shows each note's status as a badge, so players can see what happened. This is where the chapter ends:

![Three note cards from board 3. The first has a small grey badge that says Fixed, above three of five stars and the note The last tile didn't light up when I tapped it. The second, The undo button saved me. Five stars!, has five stars and no badge. The third has a badge that says Won't fix, above one star and the note Board 3 took me twenty tries. Too hard for the third board. Each card has its Me too: 0 button.](images/11-board.png)

**You will end with** toggles in the inbox that give each note a status, a procedure that only the game's maker can call, and a badge on the board that shows players what happened to their note.

## A status for every note

Start the dev server, as in every chapter:

```bash
topcoat dev
```

The maker needs something to fix, so open `/boards/3` and leave one more note: `The last tile didn't light up when I tapped it.`, with three stars.

In the `migrations` folder, make `0006_status.sql`:

```sql
-- What the game's maker decided about each note. Every note starts open, and
-- the database refuses any status but these four.
ALTER TABLE notes ADD COLUMN status TEXT NOT NULL DEFAULT 'open'
    CHECK (status IN ('open', 'planned', 'fixed', 'wont_fix'));
```

- `DEFAULT 'open'` gives every note the status open, the old ones as well as the new, like `me_too` in chapter 8.
- A **check constraint** is a rule that the database tests on every row it writes. `CHECK (status IN (...))` refuses a row whose status isn't one of the four.

Save, wait for the dev server, and look:

```bash
sqlite3 playtest.db "SELECT status, body FROM notes"
```

```text
open|Took me four tries, but the last tap felt great.
open|I was stuck here for ages. Is there a hint for this one?
open|The board flashing when it clears is my favourite part.
open|The last move made me laugh out loud.
open|Board 3 took me twenty tries. Too hard for the third board.
open|The undo button saved me. Five stars!
open|A gentle start. I learned the rules without reading them.
open|The last tile didn't light up when I tapped it.
```

Eight notes, and all of them open.

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** And a status that isn't one of the four? Try to give a note one, and see what the database says!

```bash
sqlite3 playtest.db "UPDATE notes SET status = 'done' WHERE id = 1"
```

```text
Error in 2nd command line argument: CHECK constraint failed: status IN ('open', 'planned', 'fixed', 'wont_fix')
```

The database refuses the update and keeps the note as it was. Whatever goes wrong in the site's code later, no note can end up with a status that nobody knows how to show.

## The statuses in Rust

In `src/features/notes.rs`, the statuses become a type, like the orders in chapter 9. Put this before `Note`, above its `///` comment:

```rust
/// What the game's maker decided about a note.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    /// Nobody has decided yet. Every note starts here.
    Open,
    /// The maker means to change the game.
    Planned,
    /// The game has changed.
    Fixed,
    /// The maker leaves the game as it is.
    WontFix,
}

impl Status {
    /// Every status, in the order the inbox shows them.
    pub const ALL: [Status; 4] = [
        Status::Open,
        Status::Planned,
        Status::Fixed,
        Status::WontFix,
    ];

    /// The status's name, as the database and the page keep it.
    pub fn name(self) -> &'static str {
        match self {
            Status::Open => "open",
            Status::Planned => "planned",
            Status::Fixed => "fixed",
            Status::WontFix => "wont_fix",
        }
    }

    /// The status's words, as people read them.
    pub fn label(self) -> &'static str {
        match self {
            Status::Open => "Open",
            Status::Planned => "Planned",
            Status::Fixed => "Fixed",
            Status::WontFix => "Won't fix",
        }
    }
}

/// Reads a status from its name.
impl FromStr for Status {
    type Err = &'static str;

    fn from_str(name: &str) -> Result<Status, &'static str> {
        Status::ALL
            .into_iter()
            .find(|status| status.name() == name)
            .ok_or("there's no such status")
    }
}

/// Reads a status from the text the database keeps.
impl TryFrom<String> for Status {
    type Error = &'static str;

    fn try_from(name: String) -> Result<Status, &'static str> {
        name.parse()
    }
}
```

- `ALL` lists every status once, in the order the inbox will show them. It's an associated constant: it belongs to the type, so you write `Status::ALL`.
- `name` is the word the database keeps, and `label` is what people read. Only `WontFix` has a name that differs from its label by more than a capital letter.
- `from_str` looks for the status whose name matches, so a new status needs only a new line in `ALL`, `name` and `label`. `ok_or` turns the `Option` that `find` gives into a `Result`.
- **TryFrom** is the trait for a conversion that can fail. `parse` already does the work, so `try_from` calls it.

The note gets the new field. Add it after `me_too`:

```rust
    pub me_too: i64,
    #[sqlx(try_from = "String")]
    pub status: Status,
}
```

The column holds text, and sqlx can't read text straight into a `Status`. `#[sqlx(try_from = "String")]` tells it to read a `String` and turn that into the field's type with `TryFrom`. A name that `from_str` doesn't know would fail the query with an error, but the check constraint makes sure there's no such name.

Both queries must read the new column. In `on_board`, change the first line of the SQL:

```rust
        "SELECT id, board, body, stars, me_too, status FROM notes \
```

And the one in `newest`:

```rust
    sqlx::query_as("SELECT id, board, body, stars, me_too, status FROM notes ORDER BY id DESC")
```

Then a function that changes a note's status. Put it before the tests:

```rust
/// Gives a note a new status, and says whether there was such a note.
pub async fn set_status(db: &SqlitePool, id: i64, status: Status) -> sqlx::Result<bool> {
    let done = sqlx::query("UPDATE notes SET status = ? WHERE id = ?")
        .bind(status.name())
        .bind(id)
        .execute(db)
        .await?;
    Ok(done.rows_affected() == 1)
}
```

`execute` gives back what the query did, and `rows_affected` says how many rows it changed. For a note that doesn't exist, that's none.

Two more tests, at the end of the test module:

```rust
    #[test]
    fn reads_a_status_by_its_name() {
        for status in Status::ALL {
            assert_eq!(status.name().parse(), Ok(status));
        }
        assert!("done".parse::<Status>().is_err());
    }

    #[tokio::test]
    async fn keeps_a_status() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        add(&db, 3, "Too hard", 2).await.unwrap();
        let note = &newest(&db).await.unwrap()[0];
        assert_eq!(note.status, Status::Open);
        assert!(set_status(&db, note.id, Status::Planned).await.unwrap());
        assert_eq!(newest(&db).await.unwrap()[0].status, Status::Planned);
        assert!(!set_status(&db, note.id + 1, Status::Fixed).await.unwrap());
    }
```

The first checks that every status's name reads back as the same status, and that a name like `done` doesn't. The second gives a new note a status, reads it back, and tries a note that isn't there.

```bash
cargo test
```

```text
running 13 tests
...
test features::notes::tests::keeps_a_status ... ok
...
test result: ok. 13 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
```

## Mark a note

The inbox gets a row of toggles on each card, like the orders on the board's page in chapter 9. Each card now needs a signal of its own for its status, so it becomes a component. In `src/app/inbox.rs`, replace the two `use` blocks with these:

```rust
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        error::{bad_request, not_found, redirect, unauthorized},
        href, page,
    },
    runtime::{Event, procedure, signal},
    view::{View, attributes, component, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},
    },
    db::db,
    features::notes::{self, Note, Status},
};
```

Replace the list in `page`, the whole `<ul>`, with a loop over the new component:

```rust
        <ul class="space-y-3">
            #[key(note.id)]
            for note in notes {
                inbox_card(note: note)
            }
        </ul>
```

The loop makes a signal in each iteration, so it needs `#[key(note.id)]`, as the board's page has since chapter 8. Put the component and its procedure at the end of the file:

```rust
/// One note in the inbox, with a toggle for each status.
#[component]
async fn inbox_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let group = format!("status-{id}");
    let current = signal(cx, || note.status.name().to_owned());
    Ok(view! {
        <li>
            card(
                card_content(
                    <p class="text-sm text-muted-foreground">
                        "Board "
                        (note.board)
                        if let Some(stars) = note.stars {
                            " · "
                            (stars)
                            " of 5 stars"
                        }
                        " · Me too: "
                        (note.me_too)
                    </p>
                    <p>(&note.body)</p>
                    toggle_group(
                        attrs: attributes! { class="mt-3" },
                        for status in Status::ALL {
                            let name = status.name();
                            toggle(
                                kind: ToggleKind::Exclusive,
                                size: ToggleSize::Sm,
                                attrs: attributes! {
                                    name=(&group)
                                    value=(name)
                                    :checked=$(current.get() == name)
                                    @change=$(async |_e: Event| {
                                        let saved = set_status(id, name.to_owned()).await;
                                        current.set(saved);
                                    })
                                },
                                (status.label())
                            )
                        }
                    )
                )
            )
        </li>
    })
}

/// Gives a note a new status, and returns the name of the status it has now.
/// Only the game's maker may.
#[procedure]
async fn set_status(cx: &Cx, id: i64, status: String) -> Result<String> {
    if !sign_in::signed_in(cx).await? {
        return Err(unauthorized().into());
    }
    let status: Status = status.parse().map_err(bad_request)?;
    if !notes::set_status(db(cx), id, status).await? {
        return Err(not_found().into());
    }
    Ok(status.name().to_owned())
}
```

- `group` is the name that the card's four toggles share. Radio buttons with the same name belong together, so each card needs a name of its own, such as `status-8`. Otherwise all the toggles in the inbox would be one group, and only one of them could be on.
- `current` holds the name of the note's status. Its toggle is on, and the others are off.
- When a toggle turns on, its `@change` calls `set_status` with the note's `id` and the status's name, and keeps the name that comes back.
- `set_status` checks `signed_in` first, the same check as the inbox page. The page's check doesn't cover the procedure, which has a path of its own. Without a session, `unauthorized()` answers 401 Unauthorized.
- The procedure parses the status, as the shard parses the order in chapter 9, because a request can carry any text. `not_found()` answers 404 for a note that doesn't exist.

Change the first line of the file too, so that it says what the page is for now:

```rust
//! The game's maker's inbox: every note from every board, the newest first,
//! with a status for each.
```

Save, sign in, and open the inbox. Every card has four toggles, with Open on. Turn the newest note, the one about the last tile, to Fixed. Mark `I was stuck here for ages. Is there a hint for this one?` as Planned, and `Board 3 took me twenty tries. Too hard for the third board.` as Won't fix. Reload, and the toggles are as you left them.

### Can a player set a status?

Try it. Open a second tab, go to `/inbox` and press Sign out there. Back in the first tab, which still shows the inbox, turn `The last move made me laugh out loud.` to Fixed. The toggle moves, because the browser moves a radio button as soon as it's pressed. But the procedure finds no session and answers 401, and the browser's console says `Procedure call failed: 401 Unauthorized`. Nothing changes in the database. Sign in again, and the note is still open.

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** The toggle said Fixed, and the database said no! What the browser shows is only a wish. The server decides what's true.

## Show the players

The players see each note's status as a badge. Topcoat UI has one:

```bash
topcoat ui add badge
cargo fmt
```

```text
+ added badge (src/components/badge.rs) from topcoat
```

As in chapter 9, `cargo fmt` puts the new module in order in `src/components.rs`. Now the board's page. In `src/app/boards/number.rs`, add the badge to the names from `components`, before `button`:

```rust
    components::{
        badge::{BadgeVariant, badge},
        button::{ButtonSize, ButtonVariant, button},
```

And `Status` to the names from `notes`:

```rust
        notes::{self, MAX_LEN, MAX_STARS, Note, Order, Status},
```

In `note_card`, put the badge first inside `card_content(`, before the stars:

```rust
                    if note.status != Status::Open {
                        badge(
                            variant: BadgeVariant::Secondary,
                            attrs: attributes! { class="mb-2" },
                            (note.status.label())
                        )
                    }
```

An open note has no badge, because nothing has happened to it yet. `BadgeVariant::Secondary` is a quiet grey, so the note stays what the eye finds first. Save, and open `/boards/3`.

Run clippy, and it has something to say about the new file:

```bash
cargo clippy
```

```text
warning: function `badge_variants` is never used
  --> src/components/badge.rs:55:8
...
warning: `playtest` (bin "playtest") generated 1 warning
```

`badge_variants` gives another element, such as a link, the look of a badge. The site doesn't use it, and Topcoat UI has already marked `BadgeVariant` `#[allow(dead_code)]` for the same reason: a site seldom uses everything a component offers. In `src/components/badge.rs`, mark the function the same way:

```rust
#[must_use]
#[allow(dead_code)]
pub fn badge_variants(variant: BadgeVariant) -> Class<(StaticClass, StaticClass)> {
```

Run `cargo clippy` again, and it finds nothing.

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** A player who reported a bug can come back and see it fixed. That's what makes people play your next test too!

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all thirteen tests pass:

```text
test result: ok. 13 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
```

Commit your work:

```bash
git add .
git commit -m "Give each note a status that players can see"
```

## Make it yours

Two small challenges to try on your own. Chapter 12 works the same with or without them.

1. **Open first.** The inbox lists the open notes first, the newest at the top, and the decided ones after them.
2. **A colour for each.** On the board, Fixed gets the primary colour, Won't fix an outline, and Planned keeps the grey.

<details>
<summary>Show the answers</summary>

1. In `newest`, in `src/features/notes.rs`, sort by whether the note is open first:

   ```rust
       sqlx::query_as(
           "SELECT id, board, body, stars, me_too, status FROM notes \
            ORDER BY status = 'open' DESC, id DESC",
       )
       .fetch_all(db)
       .await
   ```

   `status = 'open'` is 1 for an open note and 0 for the others, so `DESC` puts the open ones first.

2. In `note_card`, the badge's variant comes from the status:

   ```rust
                           badge(
                               variant: match note.status {
                                   Status::Fixed => BadgeVariant::Primary,
                                   Status::WontFix => BadgeVariant::Outline,
                                   _ => BadgeVariant::Secondary,
                               },
   ```

   `_` stands for every other status. Here that's only Planned, because Open has no badge.

</details>

If you added them, take them out again before chapter 12, so that your pages match its pictures.

## Recap

- Triage is deciding what happens to each report. The maker gives each note one of four statuses.
- A check constraint is a rule the database tests on every row it writes, so no status outside the four can get in.
- `TryFrom` is the trait for a conversion that can fail. `#[sqlx(try_from = "String")]` reads a column as a `String` and turns it into the field's type.
- A loop of components that make signals needs a key, and radio buttons that belong together share a name, one name for each card.
- A procedure has a path of its own, so it checks who's asking itself, even on a page that already checks.
- An open note has no badge on the board. Every other status shows one.

The finished code for this chapter is in [`steps/11-triage`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/11-triage). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** The site does everything it needs to, but only on your computer. Next, it moves to Postgres and goes on the internet, so real players can find it!
