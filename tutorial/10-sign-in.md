---
title: Sign in
chapter: 10
part: The owner's side
description: A password, a session and pages that only the game's maker can open.
endsWith: A password that only the game's maker knows, a session that remembers them, and an inbox of every note that only they can open
minutes: 60
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/10-sign-in
---

# 10. Sign in

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Players can leave notes, sort them and agree with them. Now it's the game's maker's turn: today they get a password, and a page that's theirs alone!

So far, every page is open to anyone who finds the site. This chapter adds the first page for the game's maker only: an inbox with every note from every board, the newest first. It starts open to everyone. Then the maker gets a password, kept in the database as a hash, and a command to set it. Then sessions, so the site remembers the maker from one request to the next, and a sign-in page that starts one. Last, the inbox sends everyone else to that page, and a button signs the maker out. This is where the chapter ends:

![The inbox, with the site's header above it. Next to the heading Inbox is a Sign out button. Below are cards, one for each note, the newest first. The first card says Board 1, 4 of 5 stars, Me too: 0, above the note A gentle start. I learned the rules without reading them. The next three come from board 3: The undo button saved me. Five stars! with 5 of 5 stars, Board 3 took me twenty tries. Too hard for the third board. with 1 of 5 stars, and The last move made me laugh out loud. with 4 of 5 stars and Me too: 2. The fifth card, The board flashing when it clears is my favourite part., has no stars.](images/10-inbox.png)

**You will end with** a password that only the game's maker knows, a session that remembers them, and an inbox of every note that only they can open.

## The inbox

Start the dev server, as in every chapter:

```bash
topcoat dev
```

So that the inbox has more than one board in it, open `/boards/1` and leave `A gentle start. I learned the rules without reading them.` with four stars.

The inbox says which board each note is on, so a note needs its board's number. In `src/features/notes.rs`, add the field after `id`:

```rust
    pub id: i64,
    pub board: i64,
```

`#[derive(FromRow)]` fills every field from a column, so the query in `on_board` must read the new one too. Change its first line:

```rust
        "SELECT id, board, body, stars, me_too FROM notes \
```

And put a new query before `pattern`, the function that makes the `LIKE` pattern:

```rust
/// Every note on every board, the newest first.
pub async fn newest(db: &SqlitePool) -> sqlx::Result<Vec<Note>> {
    sqlx::query_as("SELECT id, board, body, stars, me_too FROM notes ORDER BY id DESC")
        .fetch_all(db)
        .await
}
```

Now the page. Make `src/app/inbox.rs`:

```rust
//! The game's maker's inbox: every note from every board, the newest first.

use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

use crate::{
    components::card::{card, card_content},
    db::db,
    features::notes,
};

#[page(with(Metadata::new().title("Inbox | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let notes = notes::newest(db(cx)).await?;
    Ok(view! {
        <h1>"Inbox"</h1>
        <ul class="space-y-3">
            for note in notes {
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
                            <p>(note.body)</p>
                        )
                    )
                </li>
            }
        </ul>
    })
}
```

It's a list of cards, like the board's page, without the buttons. The maker reads here, and the players act on their boards. `if let` works in `view!` as it does in Rust: the stars show only for a note that has them.

In `src/app.rs`, add the module after `boards`:

```rust
mod about;
mod boards;
mod inbox;
```

Save, and open `/inbox`. It lists all seven notes. The one from board 1 is on top, with `Board 1 · 4 of 5 stars · Me too: 0` above it, and the six from board 3 follow.

> ![Pip, calm](images/pip-calm.svg)
>
> **Pip:** Anyone can open this page for now, players included. It gets its lock before the chapter ends, once the site can tell the maker from everyone else.

## Cookies and sessions

HTTP doesn't remember anything. Each request arrives on its own, and nothing in it says who sent the one before (the guide's [The web in one page](https://johannescleve.com/guides/how-topcoat-thinks/#the-web-in-one-page) tells more). So a site that must know who's asking gives the browser something to send back.

- A **cookie** is a small piece of text that a site asks the browser to keep. The browser sends it back with every request to that site, until it expires.
- A **session** is the time from signing in to signing out, and the server's record of it. When the maker signs in, Topcoat makes a token, 32 random bytes, and puts it in a cookie. It gives your code the token's hash and the time the session ends, and your code keeps both in the database. On every later request, Topcoat hashes the token the browser sends, and your code looks for that hash.

The database never holds the token itself. Someone who reads the database finds only hashes, and a hash can't be turned back into the token that the cookie must hold.

Cookies and sessions are Topcoat features. In `Cargo.toml`, add `"cookie"` and `"session"` to Topcoat's features:

```toml
topcoat = { version = "0.12.1", default-features = false, features = ["asset", "cookie", "discover", "font-fontsource", "metadata", "router", "runtime", "serve", "session", "tailwind", "ui", "view"] }
```

Then the tables. In the `migrations` folder, make `0005_maker.sql`:

```sql
-- The game's maker's password, as a bcrypt hash. The site has one maker, so
-- the table holds one row at most.
CREATE TABLE maker (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);

-- The maker's sessions: the hash of each session's token, and when the
-- session ends, in seconds since 1970.
CREATE TABLE sessions (
    token_hash BLOB PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
```

- `CHECK (id = 1)` refuses any row whose `id` isn't 1. The table can hold one row at most, so the site can't end up with two passwords.
- `BLOB` holds bytes, here the 32 bytes of a token's hash.
- `expires_at` counts seconds since the start of 1970, which is how computers often count time. To ask whether a session has ended, the database compares two numbers.

Save, wait for the dev server, and look:

```bash
sqlite3 playtest.db ".tables"
```

```text
_sqlx_migrations     boards     maker     notes     sessions
```

## A password, hashed

The site has to check the maker's password without keeping it. It keeps a **password hash** instead: the result of a function that turns a password into text that can't be turned back. To check a password, the site hashes what was typed and compares the two.

bcrypt is a hash made for passwords. It's slow on purpose, so that someone who steals a hash needs far longer to guess the password behind it. And it mixes a **salt** into every password: random bytes, new for each hash, kept as part of it. Two people with the same password get different hashes, so one guess can't be checked against every hash at once.

Add bcrypt to the `[dependencies]` in `Cargo.toml`, above `serde`:

```toml
bcrypt = "0.19.3"
```

Cargo downloads it, and the crates it needs, at the next build. Make `src/features/maker.rs`:

```rust
//! The game's maker: the password they sign in with, and their sessions.

use sqlx::SqlitePool;

/// The shortest password the site takes, in bytes.
pub const MIN_LEN: usize = 12;

/// The longest password the site takes, in bytes. bcrypt reads no further.
pub const MAX_LEN: usize = 72;

/// Checks the length of a new password.
pub fn check(password: &str) -> Result<(), &'static str> {
    if password.len() < MIN_LEN {
        Err("a password needs at least 12 bytes")
    } else if password.len() > MAX_LEN {
        Err("bcrypt only reads the first 72 bytes of a password")
    } else {
        Ok(())
    }
}

/// Keeps a new password for the maker, as a bcrypt hash, in place of the old one.
pub async fn set_password(db: &SqlitePool, password: &str) -> sqlx::Result<()> {
    let hash = bcrypt::hash(password, bcrypt::DEFAULT_COST).expect("no randomness for the salt");
    sqlx::query(
        "INSERT INTO maker (id, password_hash) VALUES (1, ?) \
         ON CONFLICT (id) DO UPDATE SET password_hash = excluded.password_hash",
    )
    .bind(hash)
    .execute(db)
    .await?;
    Ok(())
}

/// Whether `password` is the maker's. Until a password is set, none is.
pub async fn is_password(db: &SqlitePool, password: &str) -> sqlx::Result<bool> {
    let hash: Option<String> = sqlx::query_scalar("SELECT password_hash FROM maker")
        .fetch_optional(db)
        .await?;
    Ok(hash.is_some_and(|hash| bcrypt::verify(password, &hash).unwrap_or(false)))
}
```

- `MIN_LEN` and `MAX_LEN` count bytes, like the longest note in chapter 6. `check` refuses a password under 12 bytes, which is quick to guess, and one over 72, because bcrypt would quietly ignore the rest.
- `bcrypt::hash` makes a new salt and returns one piece of text that holds the cost, the salt and the hash. `DEFAULT_COST` is 12, which makes bcrypt repeat its work 2 to the power of 12 times, 4096 times. It fails only when the computer can't give it random bytes for the salt, and then `expect` stops the program.
- `ON CONFLICT (id) DO UPDATE` turns the insert into an **upsert**: when the row with `id` 1 is already there, the database updates it instead. `excluded` is the row the insert would have added.
- `query_scalar` reads one value from each row instead of a whole struct. Until the maker has a password, there's no row, and `is_some_and` gives `false`.
- `bcrypt::verify` takes the cost and the salt from the hash, hashes the password the same way and compares. It returns an error for a hash it can't read, and `unwrap_or(false)` counts that as a wrong password.

In `src/features.rs`, add the module:

```rust
pub mod boards;
pub mod maker;
pub mod notes;
```

### The tests

Put the tests at the end of `src/features/maker.rs`:

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checks_a_password() {
        assert!(check("too short").is_err());
        assert!(check("twelve bytes").is_ok());
        assert!(check(&"a".repeat(MAX_LEN)).is_ok());
        assert!(check(&"a".repeat(MAX_LEN + 1)).is_err());
    }

    #[tokio::test]
    async fn knows_the_password() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        assert!(!is_password(&db, "board three rocks").await.unwrap());
        set_password(&db, "board three rocks").await.unwrap();
        assert!(is_password(&db, "board three rocks").await.unwrap());
        assert!(!is_password(&db, "board three rock").await.unwrap());
        set_password(&db, "a brand new password").await.unwrap();
        assert!(!is_password(&db, "board three rocks").await.unwrap());
    }
}
```

The first test tries both limits and one byte past each. The second checks that no password works before one is set, that the right one works and one that's a letter short doesn't, and that a new password replaces the old one. In your second terminal, run them:

```bash
cargo test
```

```text
running 10 tests
...
test features::maker::tests::knows_the_password ... ok
...
test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 5.76s
```

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** Look at the time on the last line! Ten small tests take seconds, because every hash takes bcrypt a while, on purpose. A build without optimizations makes it slower still.

The `dev` profile from chapter 1 builds your code without optimizations, so that builds are quick. Most of a program barely notices. bcrypt notices a lot, because it does nothing but arithmetic, over and over. A profile can treat one package differently, so add this at the end of `Cargo.toml`:

```toml
# bcrypt is slow on purpose, and many times slower without optimizations, so
# build it and its cipher optimized even while developing.
[profile.dev.package.bcrypt]
opt-level = 3

[profile.dev.package.blowfish]
opt-level = 3
```

`opt-level = 3` is what a release build uses. Blowfish is the cipher that bcrypt is built on, so it gets the same. Your own code still builds as fast as before. Run the tests again:

```bash
cargo test
```

```text
test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
```

## Set the password

Nobody can sign in yet, so the first password can't come from the website. It comes from the program itself, which gets a second job: run with `set-password`, it asks for a password in the terminal, keeps its hash and stops.

In `src/main.rs`, replace `main` with these lines:

```rust
use std::io;

use sqlx::SqlitePool;

use crate::features::maker;

#[tokio::main]
async fn main() {
    let db = db::connect("sqlite:playtest.db?mode=rwc").await.unwrap();
    if std::env::args().nth(1).as_deref() == Some("set-password") {
        ask_for_password(&db).await;
    } else {
        topcoat::start(app::router(db)).await.unwrap();
    }
}

/// Asks for the maker's new password in the terminal, and keeps it.
async fn ask_for_password(db: &SqlitePool) {
    println!("The maker's new password, from 12 to 72 bytes:");
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let password = line.trim_end_matches(['\r', '\n']);
    match maker::check(password) {
        Ok(()) => {
            maker::set_password(db, password).await.unwrap();
            println!("Saved. Sign in at /sign-in.");
        }
        Err(problem) => eprintln!("Not saved: {problem}."),
    }
}
```

- `std::env::args()` lists the words the program was started with. The first, `nth(0)`, is the program's own path, so `nth(1)` is the first word after it. Without one, the program starts the site, as it always has.
- `read_line` waits for a line from the keyboard. `trim_end_matches` takes off only the line ending that Enter adds, so a password may still end in a space.
- `maker::check` runs before anything is kept, so a short password is never saved.

In your second terminal, run the program with the new word. The `--` tells Cargo that the words after it are for your program, not for Cargo:

```bash
cargo run -- set-password
```

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** Type a short one first, like `plusout`, and press Enter. What will it say?

```text
warning: function `is_password` is never used
...
     Running `target/debug/playtest set-password`
The maker's new password, from 12 to 72 bytes:
Not saved: a password needs at least 12 bytes.
```

Cargo builds the program first, and warns that nothing uses `is_password` yet. The sign-in page will. Then the program asks, and `check` turns the short password away.

Run it again, and this time type a password of your own, from 12 to 72 bytes. Pick one you'll remember:

```text
The maker's new password, from 12 to 72 bytes:
Saved. Sign in at /sign-in.
```

Look at what the database keeps:

```bash
sqlite3 playtest.db "SELECT id, password_hash FROM maker"
```

It prints `1|` and 60 characters that start with `$2b$12$`: the bcrypt version, `2b`, and the cost, 12. Then come 22 characters of salt and 31 of hash. Your password isn't in there.

### Why does the password come from the keyboard?

A password in the command itself, such as `cargo run -- set-password hunter22hunter22`, would end up in your shell's history file, as plain text. Typed at the prompt, it goes only to the program, which keeps only its hash. The terminal does show it while you type it, so set it when nobody is looking at your screen.

## Sessions

Now the other table. In `src/features/maker.rs`, replace the `use` line at the top with these:

```rust
use std::time::{SystemTime, UNIX_EPOCH};

use sqlx::SqlitePool;
use topcoat::session::{Session, TokenHash};
```

And put these after `is_password`:

```rust
/// Keeps a session that the maker has just started.
pub async fn keep_session(db: &SqlitePool, session: &Session) -> sqlx::Result<()> {
    sqlx::query("INSERT INTO sessions (token_hash, expires_at) VALUES (?, ?)")
        .bind(&session.token_hash[..])
        .bind(seconds(session.expires_at))
        .execute(db)
        .await?;
    Ok(())
}

/// Whether a session is one of the maker's, and hasn't ended yet.
pub async fn has_session(db: &SqlitePool, hash: &TokenHash) -> sqlx::Result<bool> {
    let found: Option<i64> =
        sqlx::query_scalar("SELECT 1 FROM sessions WHERE token_hash = ? AND expires_at > ?")
            .bind(&hash[..])
            .bind(seconds(SystemTime::now()))
            .fetch_optional(db)
            .await?;
    Ok(found.is_some())
}

/// Ends a session, so that its token signs nobody in any more.
pub async fn end_session(db: &SqlitePool, hash: &TokenHash) -> sqlx::Result<()> {
    sqlx::query("DELETE FROM sessions WHERE token_hash = ?")
        .bind(&hash[..])
        .execute(db)
        .await?;
    Ok(())
}

/// A time as whole seconds since 1970, the way the database keeps it.
fn seconds(time: SystemTime) -> i64 {
    let since = time.duration_since(UNIX_EPOCH).unwrap_or_default();
    since.as_secs().try_into().unwrap_or(i64::MAX)
}
```

- `Session` is what Topcoat gives back when a session starts: `token_hash`, the token's hash, and `expires_at`, when the session ends.
- `&session.token_hash[..]` is the hash's 32 bytes as a slice, which sqlx sends to the database as a `BLOB`.
- `has_session` finds a session only while it lasts, because `expires_at > ?` compares its end with the time now. `SELECT 1` reads nothing from the row but the fact that it's there.
- `end_session` deletes the row, so the token signs nobody in even if a browser still sends it.
- `seconds` turns a time into whole seconds since 1970. For a time before 1970, `duration_since` fails, and `unwrap_or_default` makes that 0. `try_into` turns the `u64` that `as_secs` gives into the `i64` that SQLite keeps.

Add one more test. At the top of the test module, add `Duration` before `super`:

```rust
    use std::time::Duration;

    use super::*;
```

And put the test after `knows_the_password`:

```rust
    #[tokio::test]
    async fn keeps_and_ends_sessions() {
        let db = crate::db::connect("sqlite::memory:").await.unwrap();
        let hour = Duration::from_secs(60 * 60);
        let open = Session {
            token_hash: TokenHash::new([1; 32]),
            expires_at: SystemTime::now() + hour,
        };
        let ended = Session {
            token_hash: TokenHash::new([2; 32]),
            expires_at: SystemTime::now() - hour,
        };
        keep_session(&db, &open).await.unwrap();
        keep_session(&db, &ended).await.unwrap();
        assert!(has_session(&db, &open.token_hash).await.unwrap());
        assert!(!has_session(&db, &ended.token_hash).await.unwrap());
        assert!(!has_session(&db, &TokenHash::new([3; 32])).await.unwrap());
        end_session(&db, &open.token_hash).await.unwrap();
        assert!(!has_session(&db, &open.token_hash).await.unwrap());
    }
```

The test makes two sessions by hand. `TokenHash::new` builds a hash from 32 bytes of your choosing: all 1s for a session that ends in an hour, and all 2s for one that ended an hour ago. Only the first counts, a hash the database has never seen doesn't, and after `end_session` the first doesn't either.

```bash
cargo test
```

```text
test features::maker::tests::keeps_and_ends_sessions ... ok
...
test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
```

## The sign-in page

Make `src/app/sign_in.rs`:

```rust
//! The page where the game's maker signs in.

use serde::Deserialize;
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        content::Form,
        error::{SeeOther, see_other},
        href, page, query_params, route,
    },
    session,
    view::{View, attributes, element_id, view},
};

use crate::{
    app::inbox,
    components::{button::button, input::input, label::label},
    db::db,
    features::maker,
};

/// The sign-in page's query, which says when a password was wrong.
#[query_params(error = redirect("?"))]
struct SignInQuery {
    wrong: Option<bool>,
}

#[page(with(Metadata::new().title("Sign in | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let wrong = query_params::<SignInQuery>(cx)?.wrong == Some(true);
    let password = element_id(cx);
    Ok(view! {
        <h1>"Sign in"</h1>
        <p class="text-muted-foreground">
            "This part of the site is for the game's maker."
        </p>
        <form method="post" action=(href!(sign_in)) class="max-w-sm space-y-3">
            label(attrs: attributes! { for=(&password) }, "Password")
            input(
                attrs: attributes! {
                    id=(&password)
                    type="password"
                    name="password"
                    autocomplete="current-password"
                    required=""
                }
            )
            if wrong {
                <p class="text-sm text-destructive">
                    "That isn't the password. Try again."
                </p>
            }
            button(attrs: attributes! { type="submit" }, "Sign in")
        </form>
    })
}

/// The field of the sign-in form.
#[derive(Deserialize)]
struct SignIn {
    password: String,
}

/// Signs the maker in and sends them to their inbox. A wrong password goes back
/// to the sign-in page, which says so.
#[route(POST)]
async fn sign_in(cx: &Cx, Form(form): Form<SignIn>) -> Result<SeeOther> {
    if !maker::is_password(db(cx), &form.password).await? {
        return Ok(see_other(href!(page).query([("wrong", true)]).resolve(cx)));
    }
    let session = session::start(cx).await?;
    maker::keep_session(db(cx), &session).await?;
    Ok(see_other(href!(inbox::page).resolve(cx)))
}

/// Whether the request comes from the game's maker, signed in.
pub async fn signed_in(cx: &Cx) -> Result<bool> {
    let Some(hash) = session::token_hash(cx).await? else {
        return Ok(false);
    };
    Ok(maker::has_session(db(cx), &hash).await?)
}
```

- `#[query_params]` reads the address's query string, the part after `?`, into `SignInQuery`. After a wrong password, the route sends the browser to `/sign-in?wrong=true`, and the page shows a line in red. `error = redirect("?")` sends a query that doesn't fit the struct, such as `?wrong=maybe`, back to `/sign-in` without one.
- `type="password"` hides what's typed, and `autocomplete="current-password"` tells a password manager what to fill in.
- `href!(page).query([("wrong", true)])` is the page's address with `?wrong=true` added.
- `session::start(cx)` makes a token, adds the cookie to the answer and returns the `Session` for `keep_session`. It makes a new token every time, so nobody can get the maker to sign in with a token they already know.
- `signed_in` is the check that every page for the maker will use. `session::token_hash(cx)` gives the hash of the token in the request's cookie, or `None` when there's no cookie. `has_session` says whether the database knows that session, and whether it still lasts.

In `src/app.rs`, add the module after `inbox`:

```rust
mod about;
mod boards;
mod inbox;
mod sign_in;
```

Save, open `/sign-in`, type your password and press Sign in.

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** Internal server error! I left one line out on purpose, and the terminal says which.

The browser shows `internal server error`, and the dev server's terminal says why:

```text
...
attempted to access cookies, but the cookie layer is not installed; install it on the router builder with `.layer(CookieLayer::new())`
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

A layer wraps the handling of every request, like `RuntimeLayer` since chapter 7 (the guide explains it under [What does RuntimeLayer do?](https://johannescleve.com/guides/how-topcoat-thinks/#what-does-runtimelayer-do)). `CookieLayer` reads the request's cookies before a page or a route runs, and writes the ones it set into the answer. Without the layer, `session::start` has nowhere to put the cookie. That's a mistake in the code, not in the request, so Topcoat panics. The server catches the panic, answers 500 and carries on.

In `src/app.rs`, add `CookieLayer` to the names from `topcoat`, after `context`:

```rust
    context::Cx,
    cookie::CookieLayer,
```

And add the layer to the router, after the runtime's:

```rust
        .layer(RuntimeLayer::new())
        .layer(CookieLayer::new())
```

Save, go back to `/sign-in` and try again. This time the browser lands on `/inbox`. Then sign in once more, with a wrong password: the page comes back with `That isn't the password. Try again.` under the box.

<details class="deeper">
<summary>Go deeper: what the cookie says</summary>

The answer to the sign-in form carries a `set-cookie` header. After the cookie's name and the token come its settings: `HttpOnly; SameSite=Lax; Secure; Path=/; Max-Age=2592000`.

- `__Host-session` is the cookie's name. A browser keeps a cookie whose name starts with `__Host-` only when it's `Secure`, has `Path=/` and names no other domain, so no other site can set or change it.
- `HttpOnly` keeps the cookie away from JavaScript, so a script that sneaks into a page can't read it. On `/inbox`, type `document.cookie` in the browser's console: it gives an empty string.
- `SameSite=Lax` leaves the cookie off requests that another site sends, unless someone follows a link to your site.
- `Secure` sends the cookie only over HTTPS. Browsers such as Chrome make an exception for `127.0.0.1`, so it works while you develop.
- `Max-Age=2592000` is 30 days in seconds, the same time that `expires_at` holds.

MDN's [guide to cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) and its page on [`Set-Cookie`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) explain each setting in full.

</details>

### Can someone try every password?

They can send as many guesses as they like, one request each. Every guess costs the server a bcrypt hash, so it can't be fast, and a password of 12 bytes or more has far too many possibilities to try them all. A bigger site would also count wrong guesses and make a caller wait after too many. Topcoat has the answer for that, `too_many_requests`, which sends 429 Too Many Requests, but the counting is up to the site.

## Guard the inbox

The inbox still opens for anyone. In `src/app/inbox.rs`, replace the two `use` blocks with these:

```rust
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{error::redirect, href, page},
    view::{View, view},
};

use crate::{
    app::sign_in,
    components::card::{card, card_content},
    db::db,
    features::notes,
};
```

And put the check at the start of `page`, before the notes are read:

```rust
    if !sign_in::signed_in(cx).await? {
        return Err(redirect(href!(sign_in::page).resolve(cx)).into());
    }
```

- `redirect` makes an error that the router answers with 307 Temporary Redirect, and the address to go to instead. A visitor without a session lands on the sign-in page.
- `.resolve(cx)` turns the `href!` into the address as text, which `redirect` takes.

Your browser has a session, so it still sees the inbox. curl, a command that sends one request and prints the answer, has none. In your second terminal:

```bash
curl -i http://127.0.0.1:3000/inbox
```

```text
HTTP/1.1 307 Temporary Redirect
location: /sign-in
...
```

`-i` prints the answer's headers. The status says redirect, and `location` says where to. But the dev server's terminal shows a line that looks like trouble:

```text
  /inbox failed: redirect
```

That's chapter 4's error boundary, which prints every error it passes on. A redirect is an error to Rust, so that `?` and `return Err` can end the page early, but it's no failure. In `src/app.rs`, add `RedirectError` to the names from `router`:

```rust
    router::{
        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode,
        error::{NotFoundError, RedirectError},
        href, layout, module_router, not_found, page, request,
    },
```

And let a redirect through quietly, at the start of `page_not_found`:

```rust
/// The page for an address the site doesn't have. A redirect goes on to the
/// router as it is, and any other error is printed in the terminal first.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<RedirectError>().is_some() {
        return Err(error);
    }
```

`downcast_ref` asks whether the error is a `RedirectError`. When it is, it goes on to the router unprinted, and the router sends the 307. Run the curl command again: the same answer, and the terminal stays quiet.

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** The inbox has a lock now, and only the maker's session opens it. That's the heart of every sign-in on the web!

### Does the check protect everything on the page?

Everything the page renders, yes. But a shard or a procedure has a path of its own, and a request to it runs only the shard or the procedure, not the page around it. The guide covers this under [Who checks a procedure or a shard?](https://johannescleve.com/guides/how-topcoat-thinks/#who-checks-a-procedure-or-a-shard). The inbox has neither yet. When chapter 11 gives it one, that one calls `signed_in` itself.

## Sign out

Make `src/app/sign_out.rs`:

```rust
//! Where the game's maker signs out.

use topcoat::{
    Result,
    context::Cx,
    router::{
        error::{SeeOther, see_other},
        href, route,
    },
    session,
};

use crate::{db::db, features::maker};

/// Ends the maker's session, and sends them to the home page.
#[route(POST)]
pub async fn sign_out(cx: &Cx) -> Result<SeeOther> {
    if let Some(hash) = session::stop(cx).await? {
        maker::end_session(db(cx), &hash).await?;
    }
    Ok(see_other(href!(super::home).resolve(cx)))
}
```

- `session::stop(cx)` tells the browser to delete its cookie, and returns the hash of the token it had. `end_session` deletes the session too, so even a copy of the cookie signs nobody in.
- `super::home` is the home page in `src/app.rs`, the module above this one.

In `src/app.rs`, add the module after `sign_in`:

```rust
mod sign_in;
mod sign_out;
```

Now the button. In `src/app/inbox.rs`, replace the two `use` blocks once more:

```rust
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{error::redirect, href, page},
    view::{View, attributes, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
    },
    db::db,
    features::notes,
};
```

And replace the `<h1>` with a row that holds it and a form:

```rust
        <div class="flex items-center justify-between">
            <h1>"Inbox"</h1>
            <form method="post" action=(href!(sign_out::sign_out))>
                button(
                    variant: ButtonVariant::Outline,
                    attrs: attributes! { type="submit" },
                    "Sign out"
                )
            </form>
        </div>
```

Signing out changes something on the server, so it's a form that posts, like the note form, not a link. Save, open `/inbox` and press Sign out. You land on the home page, and `/inbox` sends you to the sign-in page again.

### Can another site sign the maker out?

Not from a browser. A page on another site could hold a form that posts to `/sign-out`. Topcoat turns such a request away with 403 Forbidden, as the guide explains under [Can another site send my form?](https://johannescleve.com/guides/how-topcoat-thinks/#can-another-site-send-my-form), and the same goes for the sign-in form. `SameSite=Lax` would leave the cookie off it anyway.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat, and the tests:

```bash
cargo fmt
topcoat fmt
cargo clippy
cargo test
```

The formatters change nothing, clippy finds nothing to warn about, and all eleven tests pass:

```text
test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
```

Commit your work:

```bash
git add .
git commit -m "Let the game's maker sign in to an inbox of every note"
```

## Make it yours

Two small challenges to try on your own. Chapter 11 works the same with or without them.

1. **The maker's menu.** The header has a link to the inbox, but only for the maker, when signed in.
2. **Old sessions.** Ended sessions stay in the table for good. Delete them whenever the maker signs in.

<details>
<summary>Show the answers</summary>

1. In `src/app.rs`, add a second menu after `MENU`, with the inbox in it:

   ```rust
   /// The pages in the header for the signed-in maker, with the inbox too.
   const MAKER_MENU: &[(&str, &(dyn HrefTarget + Sync))] = &[
       ("Boards", &boards::page),
       ("About", &about::page),
       ("Inbox", &inbox::page),
   ];
   ```

   Then let `menu` pick one of the two, and loop over the one it picked:

   ```rust
   async fn menu(cx: &Cx) -> Result<impl View> {
       let pages = if sign_in::signed_in(cx).await? {
           MAKER_MENU
       } else {
           MENU
       };
       Ok(view! {
           <nav class="flex gap-6">
               for (label, target) in pages {
   ```

   Both menus are constants, so `pages` borrows nothing from `menu`, and the rest of the loop stays as it is.

2. In `src/features/maker.rs`, put this before `seconds`:

   ```rust
   /// Ends every session whose time is up.
   pub async fn end_old_sessions(db: &SqlitePool) -> sqlx::Result<()> {
       sqlx::query("DELETE FROM sessions WHERE expires_at <= ?")
           .bind(seconds(SystemTime::now()))
           .execute(db)
           .await?;
       Ok(())
   }
   ```

   And call it in the route in `src/app/sign_in.rs`, after `keep_session`:

   ```rust
       maker::end_old_sessions(db(cx)).await?;
   ```

</details>

If you added them, take them out again before chapter 11, so that your pages match its pictures.

## Recap

- HTTP doesn't remember, so a site gives the browser a cookie to send back with every request. `CookieLayer` reads and writes cookies, and Topcoat panics without it.
- A session starts at sign-in. The browser keeps the token, and the database keeps only its hash and when the session ends.
- A password hash can't be turned back into the password. bcrypt is slow on purpose and mixes a salt into every hash.
- An upsert inserts a row, or updates it when it's already there.
- A program can have more than one job. Run with `set-password`, this one asks for the maker's password instead of starting the site.
- A page for the maker checks `signed_in` first, and redirects everyone else to the sign-in page.
- Signing out deletes the cookie in the browser and the session in the database.

The finished code for this chapter is in [`steps/10-sign-in`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/10-sign-in). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** The maker can read every note in one place now. Next, they answer them: fixed, planned or won't fix, and every player can see which!
