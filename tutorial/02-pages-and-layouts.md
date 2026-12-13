---
title: Pages and layouts
chapter: 2
part: First pages
description: Add the site's other pages, a layout they all share and the links between them.
endsWith: A site with three pages in one layout, a header whose links mark the page you're on, a title for every page and a page of its own for an address that doesn't exist
minutes: 45
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/02-pages-and-layouts
---

# 2. Pages and layouts

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Welcome back! Last time the site got its name and one page, and that page promised boards. This time the boards get a page, the site gets a few more, and you get a way to move between them.

This chapter grows the site from one page to three. First comes a page that lists the boards. Then the layout takes over what every page shares: a header with the site's name, and the margins around the content. A page about the playtest follows, and the header gets a link to each page, with the link to the page you're on in bold. Each page gets a title of its own, and last, an address the site doesn't have gets a page of its own, inside the same layout. This is where the chapter ends:

![The boards page in a browser, on a white background in a plain sans-serif font. At the top left is the site's name, Plus Out playtest, as a blue underlined link. At the top right are two links, Boards and About. Boards is bold and not underlined, because it's the page you're on. Below the header, a large bold heading says Boards, followed by a list of five boards, Board 1 to Board 5.](images/02-boards.png)

**You will end with** a site with three pages in one layout, a header whose links mark the page you're on, a title for every page and a page of its own for an address that doesn't exist.

## A page for the boards

In the `playtest` folder, start the dev server again:

```bash
topcoat dev
```

A site's paths come from its modules, as How Topcoat thinks shows under [Routes from modules](https://johannescleve.com/guides/how-topcoat-thinks/#routes-from-modules). The module `app` answers `/`, and a module inside it adds its own name. So a module `app::boards` answers `/boards`, and Rust looks for its code in `src/app/boards.rs`.

Make a folder called `app` in `src`, and in it a file called `boards.rs`:

```rust
use topcoat::{
    Result,
    context::Cx,
    router::page,
    view::{View, view},
};

#[page]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"Boards"</h1>
        <ul>
            for number in 1..=5 {
                <li>
                    "Board "
                    (number)
                </li>
            }
        </ul>
    })
}
```

- `#[page]` makes the function a page, as it does for `home` in `app.rs`. The module gives the page its path, so the function's name doesn't change it. `page` is a good name for the only page in a module, because other code then calls it `boards::page`.
- `pub` lets code outside the module use the page. The links later in this chapter need that.
- `for number in 1..=5` writes an `<li>` for each number from 1 to 5. Rust's `for` works inside `view!`, as How Topcoat thinks shows under [The view! macro](https://johannescleve.com/guides/how-topcoat-thinks/#the-view-macro).
- `"Board "` and `(number)` sit on lines of their own, because that's how `topcoat fmt` lays them out. The line breaks don't reach the page, where the first item reads Board 1.

The boards are written into the page for now. Chapter 4 keeps them in a database, and the page reads them from there.

Rust only compiles a module's file when something declares the module. In `src/app.rs`, add this line at the very top, above the `use` block:

```rust
mod boards;
```

Save both files. The dev server builds the site again and prints its ready line. Open http://127.0.0.1:3000/boards:

![The boards page in a browser, on a white background in a plain sans-serif font. A large bold heading says Boards, and under it is a list of five boards, Board 1 to Board 5. The heading and the list touch the left edge of the window.](images/02-boards-bare.png)

The five boards are there, but they touch the window's left edge, and the home page's text doesn't. The stylesheet gives `<main>` its width and margins, and only the page `home` writes a `<main>`. Every page could write its own, but a site has a better place for what all its pages share.

## One layout for every page

The layout `root` in `src/app.rs` already wraps every page. It writes the HTML document, and puts the page in its slot. How Topcoat thinks explains this under [Layouts](https://johannescleve.com/guides/how-topcoat-thinks/#layouts). Give the layout the `<main>`, and a header above it. In the layout, replace the line `<body>(slot)</body>` with these lines:

```rust
            <body>
                <header><a href=(href!(home))>"Plus Out playtest"</a></header>
                <main>(slot)</main>
            </body>
```

Then take the `<main>` out of the page `home`, so that it isn't there twice. The page's view becomes:

```rust
        <h1>"Plus Out playtest"</h1>
        <p>
            "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
        </p>
        <p>"A page for every board is coming soon."</p>
```

The link uses one more name from Topcoat. In the `use` block, add `href` to the router's list:

```rust
    router::{Router, Slot, href, layout, module_router, page},
```

- `<header>` holds the site's name, as a link to the home page. It sits in the layout, so every page has it.
- `href!(home)` makes the address of the page `home`. You name the page's function, and `href!` finds the page's path, here `/`. How Topcoat thinks explains it at the end of [Routes from modules](https://johannescleve.com/guides/how-topcoat-thinks/#routes-from-modules).
- `<main>(slot)</main>` puts every page inside a `<main>`, so the stylesheet's margins reach them all.

Save, and look at the boards page again. The list has the same margins as the home page's text now, and the site's name sits above it, as a link back home.

<details class="deeper">
<summary>Go deeper: a layout inside a layout</summary>

A layout wraps the pages of its own module and of every module inside it. `root` sits in `app`, so it wraps them all. A second layout, in `src/app/boards.rs`, would wrap `/boards` and every page whose path starts with it. The router nests layouts with the shortest path outside, so that layout's view would go where `root` puts its slot, inside the `<main>`. A layout like that suits a part of a site whose pages share more than the rest do, such as a list of all the boards beside each board's own page.

</details>

## An about page

The site's third page says what the playtest is for. Create `src/app/about.rs`:

```rust
use topcoat::{
    Result,
    context::Cx,
    router::page,
    view::{View, view},
};

#[page]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"About this playtest"</h1>
        <p>
            "Plus Out is a puzzle game that isn't finished yet. This site is where the people who play it tell its maker what they found."
        </p>
        <p>
            "A useful note says what you tried, what you expected and what happened instead."
        </p>
    })
}
```

Declare it at the top of `src/app.rs`, next to `boards`:

```rust
mod about;
mod boards;
```

The two pages sit side by side in `src/app`, and each module's name is its path:

```text
src/
├── main.rs
├── features.rs
├── app.rs          →  /
└── app/
    ├── about.rs    →  /about
    └── boards.rs   →  /boards
```

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** The about page writes no header and no `<main>`. Will it have them anyway? Guess first, then save and open http://127.0.0.1:3000/about.

It has both. The layout `root` sits at `/`, so it wraps every page of the site, new pages included. A new page only writes what's its own.

## Links between the pages

Now the header gets a link to each page. How Topcoat thinks builds the same kind of menu under [Components](https://johannescleve.com/guides/how-topcoat-thinks/#components), and the playtest's menu lists the playtest's pages. In `src/app.rs`, add this above the page `home`:

```rust
/// The pages in the header, each with its label.
const MENU: &[(&str, &(dyn HrefTarget + Sync))] =
    &[("Boards", &boards::page), ("About", &about::page)];

/// The header's links, with the link to the page you're on marked.
#[component]
async fn menu(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <nav>
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a href=(link) aria-current=(current.then_some("page"))>(*label)</a>
            }
        </nav>
    })
}
```

- `MENU` lists the pages in the menu, each with the text of its link. `&boards::page` and `&about::page` stand for the two pages.
- Each page has a type of its own, so the list holds them as `&dyn HrefTarget`: something `href!` can make an address from. `Sync` lets the view that reads the list move between threads.
- `menu` is a component, a piece of a page with a name. A view calls it like a function, as `menu()`.
- `href!(*target)` makes each link's address. `href!` reads a plain name as the name of a page, so the variable goes in as `*target`, the value it points to.
- `link.is_current(cx)` says whether the link leads to the page the browser asked for.
- `aria-current=(current.then_some("page"))` writes `aria-current="page"` on the link to the current page, and leaves the attribute out on the others, because `None` leaves an attribute out. Screen readers announce the current link.

Then call the menu in the layout's header, after the site's name. The header now has two parts, so it spreads over a few lines:

```rust
                <header>
                    <a href=(href!(home))>"Plus Out playtest"</a>
                    menu()
                </header>
```

The menu uses two more names: `HrefTarget` from the router and `component` from the view. The `use` block now reads:

```rust
use topcoat::{
    Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    router::{HrefTarget, Router, Slot, href, layout, module_router, page},
    view::{View, component, view},
};
```

Last, give the header some style. Add these rules at the end of `styles.css`:

```css
header {
  display: flex;
  justify-content: space-between;
  max-width: 40rem;
  margin: 0 auto;
  padding: 1rem;
}

nav {
  display: flex;
  gap: 1rem;
}

[aria-current="page"] {
  font-weight: bold;
  text-decoration: none;
}
```

- `header` puts the site's name on the left and the menu on the right, lined up with the `<main>` below.
- `[aria-current="page"]` picks the link marked as current, and makes it bold, without an underline. Styling the same mark that screen readers announce keeps what people see and what they hear in step.

Save, and click About:

![The about page in the same layout. At the top left is the link Plus Out playtest, and at the top right are the links Boards and About, with About bold and not underlined. Below the header, a large bold heading says About this playtest, followed by two paragraphs: Plus Out is a puzzle game that isn't finished yet. This site is where the people who play it tell its maker what they found. A useful note says what you tried, what you expected and what happened instead.](images/02-about.png)

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Three pages, and you can click your way between all of them! The bold link always knows where you are.

### What if I leave out `pub`?

Find out! In `src/app/about.rs`, change `pub async fn page` to `async fn page`, and save:

```text
error[E0603]: constant `page` is private
  --> src/app.rs:46:52
   |
46 |     &[("Boards", &boards::page), ("About", &about::page)];
   |                                                    ^^^^ private constant
   |
note: the constant `page` is defined here
  --> src/app/about.rs:8:1
   |
 8 | #[page]
   | ^^^^^^^
   = note: this error originates in the attribute macro `page` (in Nightly builds, run with -Z macro-backtrace for more info)
...
```

The page is private to its module now, so `MENU` in `app.rs` can't name it. The error calls `page` a constant, though, and points at `#[page]`. That's because `#[page]` turns your function into a component, and adds a constant of the same name that stands for the whole page. That constant is what `&about::page` borrows, and it's exactly as private as the function was. Put the `pub` back, and save.

## When a module goes missing

> ![Pip, oops](images/pip-oops.svg)
>
> **Pip:** A new page takes two steps, its file and its `mod` line, and I once forgot the second. Try it! Delete the line `mod about;` from `src/app.rs`, and save.

The dev server stops at an error:

```text
  build failed

error[E0433]: cannot find module or crate `about` in this scope
  --> src/app.rs:45:45
   |
45 |     &[("Boards", &boards::page), ("About", &about::page)];
   |                                             ^^^^^ use of unresolved module or unlinked crate `about`
   |
help: to make use of source file src/app/about.rs, use `mod about` in this file to declare the module
  --> src/main.rs:1:1
   |
 1 + mod about;
   |

For more information about this error, try `rustc --explain E0433`.

  previous build still running; waiting for changes...
```

Without its `mod` line, `about.rs` isn't part of the program, so `about::page` names nothing. Read the help with care, though. It has the right fix, a `mod about` line, but it points at `src/main.rs`, the crate's root, where `mod about;` would look for `src/about.rs`. Your file sits in `src/app`, so its line belongs in `src/app.rs`. Put it back, and save.

It's the menu that caught the mistake. Without a link to `about::page`, a missing `mod` line is no error at all: the file isn't compiled, and the site quietly has no about page. A link made with `href!` is checked when the site compiles, so a page you link to can't go missing without the compiler saying so.

## A title for each page

Open the three pages and look at the browser's tab. It says Plus Out playtest on every page, because the `<title>` sits in the layout. Each page should say which page it is. A page's title is part of its **metadata**: what a page says about itself to browsers, search engines and apps that show a preview of a link. In Topcoat, the layout sets metadata for the pages it wraps, and each page changes what it needs.

Metadata is one of Topcoat's features, and the minimal project leaves it out. In `Cargo.toml`, add `"metadata"` to Topcoat's features:

```toml
topcoat = { version = "0.12.1", default-features = false, features = ["asset", "discover", "metadata", "router", "serve", "view"] }
```

In the layout, replace the first three lines in the `<head>`, the two `<meta>` tags and the `<title>`, with this one:

```rust
                topcoat::metadata::tags()
```

Give the layout the site's title, by replacing `#[layout]` above `async fn root` with:

```rust
#[layout(with(Metadata::new().title("Plus Out playtest")))]
```

And add `metadata::Metadata` to the `use` block:

```rust
use topcoat::{
    Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    metadata::Metadata,
    router::{HrefTarget, Router, Slot, href, layout, module_router, page},
    view::{View, component, view},
};
```

- `with(...)` attaches a value to the layout, here the site's `Metadata`.
- `Metadata::new().title(...)` sets one field, the title, and leaves every other field unset.
- `topcoat::metadata::tags()` is a component that writes the page's metadata into the `<head>` as tags, the two `<meta>` tags you took out among them.

Now each page sets its own title. In `src/app/boards.rs`, replace `#[page]` with:

```rust
#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
```

In `src/app/about.rs`, replace it with:

```rust
#[page(with(Metadata::new().title("About | Plus Out playtest")))]
```

Both files need `Metadata` in their `use` block too:

```rust
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};
```

Save, and the tabs say Boards | Plus Out playtest and About | Plus Out playtest. The home page sets no title, so it keeps the layout's. A page's metadata combines with its layout's one field at a time: a field the page sets wins, and a field it leaves unset comes from the layout.

To see the tags themselves, open the boards page's source. In most browsers, Ctrl+U opens it on Windows and Linux, and Option+Cmd+U on a Mac. The `<head>` starts like this, shown here with each tag on a line of its own:

```text
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Boards | Plus Out playtest</title>
<meta property="og:type" content="website">
<meta property="og:title" content="Boards | Plus Out playtest">
<meta name="twitter:card" content="summary">
...
```

The first three are the tags the layout used to write by hand, with the page's own title. The other three describe the page to apps that show a preview of a link, such as chat apps and social networks.

## A page for wrong addresses

Open an address the site doesn't have, such as http://127.0.0.1:3000/boards/3. Chapter 5 gives every board a page at an address like that one, but for now there's nothing there. The browser shows two words, not found, on an empty page. That answer comes from the router itself, which gives it when no page matches. No layout runs for it, so there's no header and no way back. Give those addresses a page of their own instead.

In `src/app.rs`, add this line below the function `router`:

```rust
not_found!();
```

`not_found!()` adds a page that answers every address under its module's path that no other page answers. In `app`, that's every address the site doesn't have. Its answer is an error, a `NotFoundError`, which the layout gets to handle like an error from any other page.

Below the layout, add a function that shows the page for that error:

```rust
/// The page for an address the site doesn't have. Any other error goes on to
/// the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<NotFoundError>().is_none() {
        return Err(error);
    }
    Ok(view! {
        (StatusCode::NOT_FOUND)
        <h1>"Page not found"</h1>
        <p>"Check the address, or pick a page above."</p>
    })
}
```

In the layout, replace `<main>(slot)</main>` with:

```rust
                <main>
                    error_boundary(fallback: |error| page_not_found(cx, error), (slot))
                </main>
```

The `use` block grows by five names, `Error`, `StatusCode`, `NotFoundError`, `not_found` and `error_boundary`:

```rust
use topcoat::{
    Error, Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    metadata::Metadata,
    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page,
    },
    view::{View, component, error_boundary, view},
};
```

- `error_boundary` is a component that wraps part of a view, here the slot. When what it wraps fails, it shows what `fallback` gives instead. That makes it an **error boundary**: an error from the page stops there, and the layout around it still renders.
- `|error| page_not_found(cx, error)` hands the error to `page_not_found`, together with `cx`, because every `view!` needs a `cx` to work with.
- `error.downcast_ref::<NotFoundError>()` asks whether the error is a `NotFoundError`. When it's any other kind, `return Err(error)` passes it on to the router, which answers as it would without the boundary.
- `(StatusCode::NOT_FOUND)` in the view sets the response's status code to 404.

Save, and reload http://127.0.0.1:3000/boards/3:

![The page for an address the site doesn't have, in the same layout. At the top are the links Plus Out playtest, Boards and About, and neither Boards nor About is bold. Below the header, a large bold heading says Page not found, and a line under it says Check the address, or pick a page above.](images/02-not-found.png)

### Why set the status code?

Every response starts with a **status code**, a number that says how the request went. 200 means here's the page you asked for, and 404 means there's no such page. People never see it, but browsers, search engines and link checkers read it. The command `curl -I` shows the status of a response, and its headers, without the page:

```bash
curl -I http://127.0.0.1:3000/boards/3
```

```text
HTTP/1.1 404 Not Found
content-type: text/html; charset=utf-8
...
```

In PowerShell on Windows, type `curl.exe` instead of `curl`. Now delete the line `(StatusCode::NOT_FOUND)` and save. The page in the browser looks the same, but run `curl -I` again:

```text
HTTP/1.1 200 OK
content-type: text/html; charset=utf-8
...
```

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** Same page, different answer! Without the 404, the page tells every search engine that it's a real page of your site.

Put the line back, and save.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat:

```bash
cargo fmt
topcoat fmt
cargo clippy
```

If you typed every snippet as it's shown, both formatters leave your files as they are. `cargo clippy` ends without a warning:

```text
    Checking playtest v0.1.0 (/path/to/playtest)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.63s
```

Then commit your work:

```bash
git add .
git commit -m "Add the boards and about pages, a shared layout and links"
```

## Make it yours

Two small challenges to try on your own. Chapter 3 works the same with or without them.

1. **A page one level down.** Give the tips for a useful note a page of their own, at http://127.0.0.1:3000/about/notes, and replace the tip on the about page with a link to it.
2. **A description for every page.** Give the site a description, a sentence that search engines may show under a page's title, and give it to every page at once.

<details>
<summary>Show the answers</summary>

1. A module inside `about` adds its name to `/about`. Create `src/app/about/notes.rs`:

   ```rust
   use topcoat::{
       Result,
       context::Cx,
       metadata::Metadata,
       router::page,
       view::{View, view},
   };

   #[page(with(Metadata::new().title("Useful notes | Plus Out playtest")))]
   pub async fn page(cx: &Cx) -> Result<impl View> {
       Ok(view! {
           <h1>"How to write a useful note"</h1>
           <ul>
               <li>"Say what you tried."</li>
               <li>"Say what you expected to happen."</li>
               <li>"Say what happened instead."</li>
           </ul>
       })
   }
   ```

   Declare it at the top of `src/app/about.rs`, above the `use` block, with `mod notes;`. In the same `use` block, add `href` to the router's part:

   ```rust
       router::{href, page},
   ```

   Then replace the second paragraph of the about page with a link:

   ```rust
           <p><a href=(href!(notes::page))>"How to write a useful note"</a></p>
   ```

   `notes::page` is the page in the module `notes`, inside `about`, so `href!` gives it the path `/about/notes`. The About link in the header isn't marked on the new page, because `is_current` compares the whole path, and `/about/notes` isn't `/about`.

2. Set the description in the layout's `Metadata`, next to the title. `topcoat fmt` spreads the longer attribute over a few lines:

   ```rust
   #[layout(
       with(Metadata::new()
           .title("Plus Out playtest")
           .description("Notes from the people who play Plus Out, one board at a time."))
   )]
   ```

   No page sets a description of its own, so every page gets this one. In the about page's source, the `<head>` now has a line like this:

   ```text
   <meta name="description" content="Notes from the people who play Plus Out, one board at a time.">
   ```

</details>

## Recap

- A module inside `app` answers its own path: `app::boards`, in `src/app/boards.rs`, answers `/boards`. Its `mod` line makes it part of the program.
- The layout `root` wraps every page, so what all pages share is written once, in the layout: the document, the header and the `<main>`.
- `href!` makes a link from a page's name, and the compiler checks that the page exists. The component `menu` writes the header's links, and `aria-current` marks the page you're on.
- The layout sets the metadata every page starts with, such as the title, and a page changes the fields it needs. `topcoat::metadata::tags()` writes it into the `<head>`.
- `not_found!()` turns an address the site doesn't have into an error that reaches the layout. An error boundary there shows a page for it, with the status code 404.

The finished code for this chapter is in [`steps/02-pages-and-layouts`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/02-pages-and-layouts). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** Three pages, a menu and a 404 of its own, and all of it still looks like a starter. In the next chapter the site gets Plus Out's colours and font.
