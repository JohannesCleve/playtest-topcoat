---
title: A look of its own
chapter: 3
part: First pages
description: Give the site Plus Out's colours and font, with Tailwind and Topcoat UI.
endsWith: A site in Plus Out's navy, cream and coral, in the game's round font, with its boards on cards and a button that leads to them
minutes: 50
rust: 1.100.1
topcoat: 0.12.1
checked: 2026-12-13
step: steps/03-a-look-of-its-own
---

# 3. A look of its own

> ![Pip, happy](images/pip-happy.svg)
>
> **Pip:** Welcome back! The site has three pages, a menu and a 404 of its own, but it still looks like a starter. Today it gets dressed in Plus Out's own colours and its round font.

This chapter gives the site the game's look. First Tailwind takes over the stylesheet: it writes the CSS for the class names in your markup. Then Topcoat UI gives the site a theme, a set of named colours, and you fill it with Plus Out's navy, cream and coral. The site loads the game's font, Fredoka, and classes lay out the header and the pages. Last, two components from Topcoat UI put each board on a card and give the home page a button. This is where the chapter ends:

![The home page in Plus Out's colours: cream text on a dark navy background, in a round font. At the top left is the site's name, Plus Out playtest, in bold, and at the top right are the links Boards and About in a dimmer blue grey. A thin line runs under the header. Below it, a large heading says Plus Out playtest, followed by two paragraphs and a coral button with dark text that says See the boards.](images/03-home.png)

**You will end with** a site in Plus Out's navy, cream and coral, in the game's round font, with its boards on cards and a button that leads to them.

## Turn on Tailwind

In the `playtest` folder, start the dev server again:

```bash
topcoat dev
```

So far the site's look comes from `styles.css`, whose rules pick elements by name, such as `header` and `nav`. Tailwind works the other way round. You give each element **utility classes**, small classes that each do one thing, such as `flex` to lay out what's inside in a row, or `px-4` for some space on the left and right. Tailwind writes the CSS for every class your markup uses, and for no other.

This chapter uses three of Topcoat's features: `tailwind` runs Tailwind, `ui` brings in Topcoat UI, and `font-fontsource` loads fonts from Fontsource, a catalogue of free fonts. Add all three to Topcoat's features in `Cargo.toml`, as Topcoat's [UI guide](https://github.com/tokio-rs/topcoat/blob/v0.12.1/docs/ui.md) does:

```toml
topcoat = { version = "0.12.1", default-features = false, features = ["asset", "discover", "font-fontsource", "metadata", "router", "serve", "tailwind", "ui", "view"] }
```

Below the `[dependencies]` section, add a section of its own:

```toml
[build-dependencies]
topcoat = { version = "0.12.1", default-features = false, features = ["tailwind"] }
```

Then create a file called `build.rs` next to `Cargo.toml`, not in `src`:

```rust
fn main() {
    topcoat::tailwind::BuildConfig::new().render().unwrap();
}
```

- `build.rs` is a **build script**: a program that Cargo compiles and runs before it compiles your crate. This one runs Tailwind, which reads your files for class names and writes the stylesheet into the build's own folder.
- `[build-dependencies]` lists the crates the build script uses. The build script is a program of its own, so it has dependencies of its own, and Topcoat with only `tailwind` is all it needs.
- `BuildConfig::new()` sets Tailwind up with Topcoat's defaults, and `render()` runs it. `unwrap()` stops the build with Tailwind's error if it fails.

Now the layout links to Tailwind's stylesheet instead of `styles.css`. In the layout's `<head>`, replace the `<link>` line with:

```rust
                <link rel="stylesheet" href=(tailwind::stylesheet!())>
```

`tailwind::stylesheet!()` gives the address of the stylesheet the build script wrote, as `asset!` gave the address of `styles.css`. The layout no longer uses `asset!`, so take it out of the `use` block, and add `tailwind`:

```rust
use topcoat::{
    Error, Result,
    asset::{AssetBundle, RouterBuilderAssetExt},
    context::Cx,
    metadata::Metadata,
    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page,
    },
    tailwind,
    view::{View, component, error_boundary, view},
};
```

Save. The first build takes longer. Cargo fetches and compiles the crates that run Tailwind, and the build script downloads the Tailwind CLI, a program of its own, from Tailwind's releases on GitHub. On a Mac it's about 80 MB. Topcoat checks the download against a checksum that it ships with. The dev server's output starts with the crates Cargo adds:

```text
     Locking 41 packages to highest Rust 1.100.1 compatible versions
      Adding adler2 v2.0.1
      Adding aws-lc-rs v1.20.0
...
      Adding topcoat-tailwind v0.12.1
      Adding topcoat-ui-registry v0.12.1
...
  ready on http://127.0.0.1:3000
```

Open http://127.0.0.1:3000/boards:

![The boards page with no styles at all: black text on white in a plain sans-serif font, pressed against the top left corner. Every line is the same size. The site's name comes first, then the links Boards and About run together as BoardsAbout, then the heading Boards and the five boards, Board 1 to Board 5, without bullets.](images/03-preflight.png)

> ![Pip, surprised](images/pip-surprised.svg)
>
> **Pip:** Where did the heading go? Boards is no bigger than Board 1, and the list lost its bullets!

Nothing is broken. Tailwind's stylesheet begins with **Preflight**, its base styles, which undo what browsers do on their own: the size and weight of headings, the bullets of a list, the margins around paragraphs and the blue of a link. After Preflight, an element looks the way its classes say, and the site has no classes yet. `styles.css` is still in the folder, but no page links to it any more. The next step replaces it.

<details class="deeper">
<summary>Go deeper: how Tailwind finds your classes</summary>

Tailwind doesn't run your Rust. It reads your files as text and looks for anything shaped like a class name, which is how it finds the classes inside `view!`. It skips what `.gitignore` leaves out, such as `target`. A class that your code puts together while the site runs, such as `format!("text-{size}")`, never appears whole in a file, so Tailwind writes no CSS for it. Write every class out in full, and when it has to change, choose between whole names in your code. Topcoat's [Tailwind guide](https://docs.rs/topcoat/0.12.1/topcoat/tailwind/index.html) and Tailwind's page on [detecting classes](https://tailwindcss.com/docs/detecting-classes-in-source-files) say more.

</details>

## A theme from Topcoat UI

Topcoat UI is a set of components, with a theme for them, that Topcoat copies into your project, where they are yours to read and change. It starts with the theme. In a second terminal, in the `playtest` folder, run:

```bash
topcoat ui init
```

```text
+ initialized components.toml (components under src/components)
+ installed theme neutral (styles.css)

! Load the theme by using it as your Tailwind input in build.rs:
      topcoat::tailwind::BuildConfig::new().input("styles.css").render().unwrap();

! This theme uses the Geist font. Set it up with topcoat-font:
  - enable topcoat's font-fontsource feature
  - load it in your page's <head>:
      topcoat::font::link(font: fontsource_font!(GEIST))
```

`topcoat ui init` did two things. It made `components.toml`, where Topcoat UI keeps track of what it adds to your project, and it wrote its theme, called Neutral, to `styles.css`, over the stylesheet from chapters 1 and 2. Those rules can go, because classes take their place in this chapter.

The output also says what comes next. Do the first part now, and make the theme Tailwind's input, so that Tailwind starts from `styles.css` when it writes the stylesheet. Replace `build.rs` with this version, shown as `cargo fmt` lays it out:

```rust
fn main() {
    topcoat::tailwind::BuildConfig::new()
        .input("styles.css")
        .render()
        .unwrap();
}
```

The second part is a font called Geist, which the theme expects. The site gets Plus Out's font instead, later in this chapter. Save, and the page turns a very light grey, with dark grey text. That's Neutral.

Open `styles.css`. Below a comment that lists them, the theme defines its **design tokens**: named values, such as colours, that components use by name. The colours are in a block called `:root`:

```css
:root {
  --background: oklch(0.9875 0.003 260);
  --foreground: oklch(0.24 0.012 260);
```

Further up, a block called `@theme inline` turns each one into a colour that Tailwind's classes can use:

```css
@theme inline {
  --font-sans: "Geist", sans-serif;
  --color-background: var(--background);
  --color-foreground: var(--foreground);
```

- `--background` is a CSS custom property, a variable that the rest of the stylesheet reads with `var(--background)`.
- `--color-background` in `@theme inline` gives Tailwind classes to the token: `bg-background` for a background, `text-background` for text and `border-background` for a border. Every token gets them, so there's a `text-primary` and a `border-border` too.
- `oklch(...)` is one of the ways CSS can write a colour. The hex colours you may know, such as `#0B1530`, work just as well.
- The `@layer base` block at the end of the file gives `<body>` the background, the font and the text colour. `@apply` writes the CSS of Tailwind classes into a rule of your own.

## Plus Out's colours

Plus Out's colours are in the game's [`theme.rs`](https://github.com/JohannesCleve/plus-out-bevy/blob/main/tutorial/steps/15-in-the-browser/game/src/theme.rs), which the series [Plus Out in Bevy](https://johannescleve.com/tutorials/plus-out/) builds: navy for the background, cream for the text and coral for what matters most. In `styles.css`, replace the `:root` block, and the `.dark` block below it, with this one block:

```css
:root {
  --background: #0B1530;
  --foreground: #F7ECD6;
  --card: #16244A;
  --card-foreground: #F7ECD6;
  --popover: #16244A;
  --popover-foreground: #F7ECD6;
  --muted-foreground: #B0BCDD;
  --primary: #FF8D75;
  --primary-foreground: #0B1530;
  --destructive: #D2381F;
  --destructive-foreground: #FFF8EA;
  --border: #3D4F7F;
  --ring: #C6FF2E;
  --sidebar: #16244A;
  --sidebar-foreground: #F7ECD6;
  --sidebar-primary: #FF8D75;
  --sidebar-primary-foreground: #0B1530;
  --sidebar-accent: color-mix(in oklab, var(--sidebar-foreground) 10%, var(--sidebar));
  --sidebar-accent-foreground: #F7ECD6;
  --sidebar-border: #3D4F7F;
  --sidebar-ring: #C6FF2E;
  --shadow-xs: 0 0 #0000;
  --shadow-sm: 0 0 #0000;
}
```

- `--background` is the game's navy, `#0B1530`, and `--card` and `--popover` are its raised navy, `#16244A`, for panels that sit on top of it.
- `--foreground` is cream, `#F7ECD6`, for text, and `--muted-foreground` is the game's dim blue grey, `#B0BCDD`, for quieter text.
- `--primary` is coral, `#FF8D75`, with navy text on it. `--destructive` is the deeper coral, `#D2381F`, for actions such as deleting.
- `--border` is the game's line colour, `#3D4F7F`, and `--ring`, the outline around whatever the keyboard is on, is its lime, `#C6FF2E`.
- The `--sidebar` tokens repeat the same colours for a sidebar component, which the site doesn't use yet. The two shadows stay switched off, as Neutral had them.
- `.dark` held Neutral's colours for a dark mode, which a `dark` class on `<html>` switches on. Plus Out has one look, so the block is gone.

Save, and look at the boards page:

![The same unstyled boards page, now in Plus Out's colours: cream text on a dark navy background. Every line is still the same size, in a plain sans-serif font: Plus Out playtest, BoardsAbout, Boards, and Board 1 to Board 5.](images/03-colours.png)

> ![Pip, proud](images/pip-proud.svg)
>
> **Pip:** Navy and cream, the same numbers as in the game! It's starting to look like Plus Out.

### Why not write the colours in the classes?

Tailwind would let you. `bg-[#0B1530]` gives an element that navy as its background, with no token at all. But then the navy would sit on every element that uses it, and changing it would mean finding them all. With tokens it sits in one place, `styles.css`, which makes the theme the single source of truth for the site's colours. It pays off later in this chapter: the components you add use the tokens, so they come in Plus Out's colours without a change.

## Plus Out's font

The game draws its text in Fredoka, a round font, as [chapter 6 of Plus Out in Bevy](https://johannescleve.com/tutorials/plus-out/06-draw-the-board/) shows. Fredoka is free, and Fontsource has it. A page can't count on its visitors having Fredoka on their computers, so the site sends it along as a **web font**: a font that a page loads along with its stylesheet.

In `src/app.rs`, add the font above the function `router`:

```rust
/// Plus Out's font, served with the site's other assets.
const FREDOKA: Font = fontsource_font!(FREDOKA, weight: [400, 500, 600], host: Asset);
```

Give it to the router, before the assets:

```rust
    module_router!()
        .font(FREDOKA)
        .assets(AssetBundle::load().unwrap())
        .build()
```

Load it in the layout's `<head>`, after the stylesheet:

```rust
            <head>
                topcoat::metadata::tags()
                <link rel="stylesheet" href=(tailwind::stylesheet!())>
                topcoat::font::link(font: FREDOKA)
                topcoat::dev::script()
            </head>
```

And add the font's names to the `use` block, below `context::Cx`:

```rust
    font::{Font, RouterBuilderFontExt, fontsource::fontsource_font},
```

- `fontsource_font!(FREDOKA, ...)` describes the font as Fontsource's catalogue has it. Topcoat carries a copy of the catalogue, so the macro checks the family and its weights while the site compiles.
- `weight: [400, 500, 600]` picks three weights, each a file of its own of about 16 KB: 400 for text, 500 for the button you add later and 600 for headings. A weight you leave out is a file your visitors never download.
- `host: Asset` makes the files part of the site's assets, so the site serves them itself. Without it, your visitors' browsers would fetch them from jsDelivr, a public server for open-source files.
- `.font(FREDOKA)` lets the router serve the font's stylesheet, whose rules tell a browser where to find each file.
- `topcoat::font::link(font: FREDOKA)` is a component that writes the links to that stylesheet, and to the files themselves, into the `<head>`.

Last, tell the theme. In `styles.css`, in the `@theme inline` block, change the font from Geist to Fredoka:

```css
  --font-sans: "Fredoka", sans-serif;
```

`--font-sans` is the font of Tailwind's class `font-sans`, which the theme's base layer gives to `<body>`. Until Fredoka has loaded, the browser uses a sans-serif font of its own.

Save. The dev server downloads Fredoka's three files the first time, and the text turns round. In the boards page's source, the font's links follow the stylesheet in the `<head>`:

```text
...
<link rel="stylesheet" href="/_topcoat/assets/tailwind-b93bc5d8045663cd.css">
<link rel="preload" href="/_topcoat/assets/latin-400-normal-9cf74f703532ef61.woff2" as="font" type="font/woff2" crossorigin="true">
<link rel="preload" href="/_topcoat/assets/latin-500-normal-7d76e44a94b02894.woff2" as="font" type="font/woff2" crossorigin="true">
<link rel="preload" href="/_topcoat/assets/latin-600-normal-b62f2898de150f01.woff2" as="font" type="font/woff2" crossorigin="true">
<link rel="stylesheet" href="/_topcoat/fonts/Fredoka-0f7af39ca27531ef.css">
...
```

- The three `preload` links ask the browser for the font files straight away, before it reads the stylesheet that needs them, so the text shows in Fredoka sooner.
- Every address starts with `/_topcoat/`, so every file comes from your own site. The string of letters and digits in each name changes when the file does, so a browser can keep its copy until then.

### Why serve the font from the site?

With `host: Asset`, a visit to your site only ever talks to your site. Without it, every visitor's browser also asks jsDelivr for the files, so jsDelivr sees every visitor's address, and the site's font depends on a server that isn't yours. The cost is three small files for your site to serve.

> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** The macro checks the weights while the site compiles. Ask for one that Fredoka doesn't have! Change `[400, 500, 600]` to `[400, 500, 600, 900]`, and save.

```text
  build failed

error: `Fredoka` does not ship weight `900`; available: 300, 400, 500, 600, 700
  --> src/app.rs:19:73
   |
19 | const FREDOKA: Font = fontsource_font!(FREDOKA, weight: [400, 500, 600, 900], host: Asset);
   |                                                                         ^^^

  previous build still running; waiting for changes...
```

Fredoka comes in five weights, from 300 to 700, and 900 isn't one of them. The macro found that out in its copy of the catalogue, and lists the weights there are. So the mistake stops the build, instead of reaching a browser that would quietly draw something else. Put the weights back to `[400, 500, 600]`, and save.

## Lay out the pages

The colours and the font are Plus Out's now, but every line is still the same size. Start with the headings. In `styles.css`, the theme's `@layer base` block styles `<body>`. Give `<h1>` its look there too, so the heading of every page gets it:

```css
@layer base {
  body {
    @apply bg-background font-sans text-foreground;
  }

  h1 {
    @apply text-3xl font-semibold;
  }
}
```

`text-3xl` makes the text larger, and `font-semibold` gives it the weight 600, one of Fredoka's three files.

Now the layout. In the layout's `<body>`, give the header, the site's name and the `<main>` their classes. `topcoat fmt` puts the header's long `class` on a line of its own, and the link's text too:

```rust
                <header
                    class="mx-auto flex max-w-2xl items-center justify-between border-b border-border px-4 py-6"
                >
                    <a href=(href!(home)) class="text-xl font-semibold">
                        "Plus Out playtest"
                    </a>
                    menu()
                </header>
                <main class="mx-auto max-w-2xl space-y-4 px-4 py-10">
```

- `max-w-2xl` makes the header and the `<main>` at most 42 rem wide, 672 pixels at the usual text size, and `mx-auto` centres them, with equal margins on the left and the right.
- `flex` lays out the header's two parts in a row, `items-center` lines them up in the middle and `justify-between` pushes them to the two ends.
- `border-b border-border` draws a line under the header, in the token colour `--border`.
- `px-4 py-6` puts space inside the header: 4 steps on the left and right, and 6 above and below. One step is a quarter of a rem, 4 pixels at the usual text size.
- `space-y-4` puts 4 steps between the things inside `<main>`, the heading and paragraphs of every page, so no page needs margins of its own.

Then the menu. In the component `menu`, give the `<nav>` and its links their classes:

```rust
        <nav class="flex gap-6">
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a
                    href=(link)
                    aria-current=(current.then_some("page"))
                    class="text-muted-foreground hover:text-foreground aria-[current=page]:text-primary"
                >
                    (*label)
                </a>
            }
        </nav>
```

- `gap-6` puts 6 steps between the links.
- `text-muted-foreground` makes a link dim blue grey, and `hover:text-foreground` makes it cream while the mouse is over it. `hover:` is a prefix that applies a class only in that state.
- `aria-[current=page]:text-primary` makes a link coral when it has `aria-current="page"`, the mark from chapter 2. The square brackets hold an attribute that Tailwind has no short name for.

Save, and click through the pages. The header is a row again, with a line under it, the link to the page you're on is coral, and every page starts with a large heading.

## Cards and a button

The components are the other half of Topcoat UI. In the second terminal, add two of them:

```bash
topcoat ui add button card
```

```text
+ added button (src/components/button.rs) from topcoat
+ added card (src/components/card.rs) from topcoat
```

Each one is a file in `src/components` now, and a new file, `src/components.rs`, declares them as modules. Open `src/components/card.rs`. It's Rust, like the rest of your site: a component for each part of a card, with Tailwind classes that use the theme's tokens, such as `bg-card` and `border-border`. Topcoat UI copies the code into your project instead of adding a crate, so you can read it and change it, and `components.toml` records each file as it was when it came in.

Rust only compiles a module that something declares, as the missing `mod about;` showed in chapter 2. Nothing declares `components` yet. In `src/main.rs`, add its line:

```rust
mod app;
mod components;
mod features;
```

Now put each board on a card. In `src/app/boards.rs`, below the `use` block, bring in the card's parts:

```rust
use crate::components::card::{card, card_description, card_header, card_title};
```

Then replace the list with this one:

```rust
        <ul class="grid gap-4 sm:grid-cols-3">
            for number in 1..=5 {
                <li>
                    card(
                        card_header(
                            card_title(
                                "Board "
                                (number)
                            )
                            card_description("No notes yet")
                        )
                    )
                </li>
            }
        </ul>
```

- `card(...)`, `card_header(...)` and the rest are components, called like `menu()` in chapter 2. What's in the parentheses is their content, so the card holds a header, and the header holds a title and a description.
- `card_title` holds two pieces, the word and the number, so `topcoat fmt` gives each a line of its own, as in chapter 2's list.
- `grid gap-4` lays out the list as a grid, with 4 steps between the cards. `sm:grid-cols-3` gives it three columns in a window at least 640 pixels wide. In a narrower one, such as a phone's, the cards stay in one column.
- "No notes yet" is true of every board until chapter 6, where players leave the first notes.

Save, and open the boards page:

![The boards page in Plus Out's look. At the top left is Plus Out playtest, and at the top right are the links Boards and About, with Boards in coral because it's the page you're on. A thin line runs under the header. Below it, a large heading says Boards, and five cards follow in a grid of three columns, three in the first row and two in the second. Each card is a raised navy panel with rounded corners and a thin border, with a bold title, Board 1 to Board 5, and under it the line No notes yet in a dimmer blue grey.](images/03-boards.png)

The home page promises boards, so give it a way there. The button component writes a `<button>`, which does something on the page it's on, such as sending a form. Going to another page is a link's job. `src/components/button.rs` has an answer for that too: `button_variants` gives you a button's classes, for any element. In `src/app.rs`, below the `use` block, bring it in:

```rust
use crate::components::button::{ButtonSize, ButtonVariant, button_variants};
```

At the end of the page `home`, after the last paragraph, add a link:

```rust
        <a
            href=(href!(boards::page))
            class=(button_variants(ButtonVariant::Primary, ButtonSize::Lg))
        >
            "See the boards"
        </a>
```

- `button_variants(ButtonVariant::Primary, ButtonSize::Lg)` gives the classes of a large primary button: coral, from the token `--primary`, with navy text and rounded corners.
- `ButtonVariant` has four more looks, such as `Outline` and `Ghost`, and `ButtonSize` has `Sm`, `Md` and `Icon` too. Their classes are in `src/components/button.rs`.
- `href!(boards::page)` makes the same address as the menu's link to the boards page.

Save. The home page ends with a coral button, as in the picture at the start of this chapter. Click it, and you're on the boards page.

## Tidy up

Stop the dev server with Ctrl+C, and run the tools that keep the code neat:

```bash
cargo fmt
topcoat fmt
cargo clippy
```

If you typed every snippet as it's shown, both formatters leave your files as they are. The first `cargo clippy` checks the crates that run Tailwind, and takes longer for one more reason: clippy's build gets a folder of its own, so the build script downloads the Tailwind CLI into it once more. It ends without a warning:

```text
...
   Compiling playtest v0.1.0 (/path/to/playtest)
...
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 7.85s
```

Then commit your work. `build.rs`, `components.toml` and `src/components` go in with the rest, because Topcoat UI's guide asks you to keep the theme and `components.toml` in version control:

```bash
git add .
git commit -m "Give the site Plus Out's colours and font, with Tailwind and Topcoat UI"
```

## Make it yours

Two small challenges to try on your own. Chapter 4 works the same with or without them.

1. **A way back home.** Give the page for wrong addresses a link back to the home page that looks like a button, but a quieter one than the coral button.
2. **A footer.** Give every page a footer under the `<main>`: one line of small, dim text, with a line above it like the one under the header.

<details>
<summary>Show the answers</summary>

1. In `page_not_found`, after the paragraph, add:

   ```rust
           <a
               href=(href!(home))
               class=(button_variants(ButtonVariant::Outline, ButtonSize::Md))
           >
               "Back to the home page"
           </a>
   ```

   `ButtonVariant::Outline` draws a thin border in the colour `--border`, with no fill, and `ButtonSize::Md` is the usual size. `button_variants` is in the `use` block already, because the page `home` uses it.

2. In the layout, after `</main>`, add:

   ```rust
                   <footer
                       class="mx-auto max-w-2xl border-t border-border px-4 py-6 text-sm text-muted-foreground"
                   >
                       "Made for the people who play Plus Out."
                   </footer>
   ```

   `border-t` draws the line above the footer. `text-sm` makes the text smaller, and `text-muted-foreground` makes it dim. The footer sits in the layout, so every page has it, the page for wrong addresses included.

</details>

If you added the footer, take it out again before chapter 4, so that your pages match its pictures.

## Recap

- Tailwind writes the CSS for the utility classes in your markup. A build script runs it before your crate compiles, and `tailwind::stylesheet!()` links to what it wrote.
- Preflight undoes the browser's own styles, so an element looks the way its classes say.
- Topcoat UI's theme keeps the site's colours and font as design tokens in `styles.css`. With Plus Out's values in them, every class and component that uses them is navy, cream and coral.
- Fredoka is a web font from Fontsource. `fontsource_font!` checks it while the site compiles, and `host: Asset` serves its files from the site itself.
- Topcoat UI's components are Rust files in `src/components`, yours to read and change. The boards sit on cards, and `button_variants` gives a link a button's look.

The finished code for this chapter is in [`steps/03-a-look-of-its-own`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/03-a-look-of-its-own). If something behaves differently on your machine, compare your files with those.

> ![Pip, wink](images/pip-wink.svg)
>
> **Pip:** It looks like Plus Out at last! But its five boards are still written into the page by hand. In the next chapter they move into a database, and the page reads them from there.
