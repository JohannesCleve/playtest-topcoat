# How the tutorial is written

This guide is for anyone who writes or changes a chapter, person or agent. It covers the voice, the shape of a chapter and the rules that keep every command, output and picture true. [README.md](README.md) says what each file is for, and [tools/README.md](tools/README.md) says how to check a chapter.

When this guide and a chapter disagree, the newest chapter shows the intent. Fix the guide.

## The reader

The reader can read Rust: structs, enums, traits, closures and `async fn`. They have read the guide [How Topcoat thinks](https://johannescleve.com/guides/how-topcoat-thinks/), so they know what requests, pages, layouts and components are. They may never have built a website. By the end of the series they should be able to build a small site of their own, with pages, a database, forms, parts that react in the browser and a sign-in, and put it online. Each chapter teaches what its code needs, and no more.

An idea the guide covers gets one sentence of reminder and a link to its section, not a full explanation. Save the explaining for what is new: how a real site is put together, and the parts of Topcoat it leans on.

Keep the reader moving. Something visible happens every few minutes: the page changes, a test passes, an error appears on purpose. No stretch of the chapter is only words.

## Pip

Pip is the series' teacher, a plain rounded gold star with a face. He has no props and no pocket. He is "he". His personality shows in his moods and in what he says.

He speaks only in a blockquote that starts with his picture. The picture's file name is his mood:

```markdown
> ![Pip, curious](images/pip-curious.svg)
>
> **Pip:** Find out! Change `async fn home(cx: &Cx)` to `async fn home()`, and save.
```

- A Pip line is one to three short sentences, spoken to "you". He is warm and a little excited, and he may use an exclamation mark.
- He reacts, asks the reader to try something, owns up to a mistake he once made, or teases what comes next. He never carries a step the prose needs. A reader who skips every blockquote can still follow the chapter.
- The prose around him is his voice too, but calm and exact. Jokes stay in the blockquotes.
- A chapter has four to seven asides. Put prose between any two.

His eight moods, each a picture in `images/`:

| Mood | Use it for |
| --- | --- |
| happy | the opening of every chapter, and moments of delight |
| curious | asking the reader to try or predict something |
| thinking | a picture for an idea that's hard to see |
| surprised | a result that looks like magic, or a striking number |
| proud | a milestone the reader just reached |
| oops | breaking something on purpose, or a mistake Pip made |
| calm | reassurance |
| wink | the teaser that ends a chapter |

The eight pictures are copies from the Plus Out in Bevy repository, where they are cut from one sheet in `tutorial/tools/pip/`. To add a mood, draw it on that sheet first, then copy the new picture here.

## Voice and sentences

- Write to "you", in the present tense. "We" fits work done together ("over this series we build"), and "let's" belongs to Pip.
- Write short sentences with one idea each. A longer sentence is fine when it carries a fact with its reason.
- Use no em or en dashes. Use a full stop or a comma instead. Use no semicolons in prose.
- Contractions are welcome: "don't", "it's", "you'll".
- Be concrete. Name the file, the line and the number: "three notes under the board's name", not "some notes".
- Never call a step simple, easy or obvious.
- Spell the British way, with -ize: colour, centre, licence (the noun), favourite, grey, maths, neighbour, but optimize and organize. Code, crate names and tool output keep their own spelling, such as `color-scheme` and `[unoptimized + debuginfo]`.
- A `##` heading names a task or a thing, in a few words: "Make the project", "Run it", "When a build fails". A `###` heading is a question the reader would ask: "Why 127.0.0.1?", "What does `--minimal` leave out?".

`tools/check_prose.py` finds dashes, American spellings and -ise forms. `tools/check.sh` runs it on every chapter.

## The shape of a chapter

Every chapter follows this order. Start a new chapter from a copy of the newest one.

1. The front matter. [README.md](README.md) lists its fields.
2. The title, as `# 1. Set up`.
3. Pip, happy. In two or three sentences he recalls the last chapter and says what this one brings.
4. One paragraph on what the chapter builds, in the stages the reader will see. When the result can be seen, end it with "This is where the chapter ends:" and the final picture.
5. **You will end with** and the same words as `endsWith` in the front matter.
6. The task sections, each a `##`. Each one:
   - says which file to open and where the new code goes: "In `src/app.rs`, find the `<title>` line in the layout"
   - shows the code, a whole file when it's new and only the new lines when it grows, indented as they sit in the file
   - explains it in bullets that each start with the code they're about, one bullet per new idea
   - runs it and shows what happens, as output in a `text` block or as a picture, and says what to notice. A warning that a later step clears is shown and named.
7. The reader's questions, each a `###` right after the step it's about. The answer takes a few sentences, and the best answer is an experiment.
8. At least one experiment that breaks the code on purpose. Pip, oops or curious, says what to change. The chapter shows the real output, explains it and says how to put it back. Pick breakages that teach the reader to read an error they will meet on their own.
9. A Go deeper box, where more depth would slow the main path. It sits right after the step it deepens.
10. `## Tidy up`: `cargo fmt`, `topcoat fmt`, `cargo clippy`, the summary lines of `cargo test` once the project has tests, and a commit.
11. `## Make it yours`. It opens with "Two small challenges to try on your own. Chapter 2 works the same with or without them.", with the next chapter's number. The challenges are numbered, each with a bold title. The answers sit in `<details>` with the summary "Show the answers". When the next chapter's pictures depend on the code, a line after the answers tells the reader to take the changes out again, where a reader who never opens the answers sees it too.
12. `## Recap`: one bullet per idea, in the words the chapter made bold.
13. The step link: "The finished code for this chapter is in [`steps/NN-name`](https://github.com/JohannesCleve/playtest-topcoat/tree/main/tutorial/steps/NN-name). If something behaves differently on your machine, compare your files with those."
14. Pip, wink: what is still missing, and what the next chapter makes of it.

A chapter takes a reader 25 to 60 minutes. Put your estimate in `minutes`, and keep it honest rather than trimming it to fit.

## Terms and depth

- A new term is bold where it's explained. It gets one short explanation, enough for the code in front of the reader.
- Every bold term has an entry in `glossary.yml` under its chapter, with its `kind` and what it `means`. The site's build fails when a chapter doesn't write one of its glossary terms in bold. A bold word missing from the glossary fails nothing, so add each one yourself.
- Teach each big idea once, in the chapter that first needs it. After that, point back to it: "like the layout in chapter 2". An idea the guide How Topcoat thinks covers gets a one-sentence reminder and a link to its section instead.
- When the site's code is an example of a general idea, name the idea once, such as a single source of truth or progressive enhancement. It gives the reader a word to search for.
- A line the reader must type but can't yet connect to anything gets a `###` question or a Go deeper box, not one sentence.
- Optional depth sits in `<details class="deeper">`, with a summary that starts "Go deeper:". The chapter makes sense to a reader who never opens one. Link out to official sources, such as the Rust book, Topcoat's docs or MDN.
- The answer to a small puzzle sits in `<details>`, so the reader can think first.

## Code and output

- Every command and every output is real. It comes from the chapter's replay, which applies the chapter's code in order and runs its commands. Nothing is typed by hand.
- A `bash` block is what to type. A `text` block is output. A `rust`, `toml` or `css` block is code, and so is an `html` block, a page, an `sh` block, a shell script file, and an `sql` block, a migration.
- A `text` block may leave lines out, and a line of three dots marks the gap. Every line it shows comes from a run. The replays write the work folder as `/path/to/playtest`, so no output shows a real home folder.
- What the dev server prints goes to the terminal as it happens. A replay saves the part a chapter shows, from one step to the next.
- A test may be shown without its module's indentation. Any other block is shown as it sits in the file.
- Every snippet passes `cargo fmt --check` and `topcoat fmt --check`. Each step folder is a complete project that builds and passes its tests, and the replay writes it.
- Check every fact about Topcoat, Rust or Cargo against the version the front matter names. Read the crate sources in `~/.cargo/registry/src/*/topcoat-<version>/`, `topcoat-*-<version>/` and `topcoat-cli-<version>/`, and their docs and tests. Never write Topcoat code from memory, because its API changes between releases.
- Links out of a chapter are full URLs. The site refuses a relative link.

## Pictures

- A picture of the site is a browser screenshot, taken during the replay by `tools/shot.mjs` in Chrome without a window. It is 800 pixels wide, saved as PNG at twice that size, in the light colour scheme, so it stays sharp on a high-density screen.
- A diagram is an SVG, drawn by the chapter's `tools/make_diagrams_NN.py`. All diagrams share one look:
  - a navy background `#0B1530`, raised panels `#16244A` and lines `#3D4F7F`
  - cream text `#F7ECD6` and dim captions `#9AA8CC`, in Fredoka at weight 600 (`Fredoka, ui-rounded, system-ui, sans-serif`)
  - lime `#C6FF2E` for what's new, or for what the reader's own code defines, and coral `#FF8D75` for a label or a warning
  - at most 684 wide, with rounded corners
  - a `<title>`, and a `<desc>` that describes the whole picture in words.
- Every picture has alt text that says what it shows, with counts that are right: "Three notes follow, each with its text, a row of five stars and a Me too button". Count again after every change to the picture.
- A picture's file name starts with its chapter's number, such as `01-the-site.svg`.

## Writing a chapter

1. Wait for the go-ahead. The first reader reads and tests each chapter before the next one is written, and a go-ahead names one chapter.
2. Read the previous chapter and its step folder. There is no finished site to copy from. The series and the site grow together.
3. Write the chapter and its replay together. Every chapter has a replay, chapter 1 included. Move the chapter's entry out of `coming` in `series.yml`, and add its terms to `glossary.yml`.
4. Run the replay with `--write-step`, then `tools/check.sh NN` until it passes. Build the site, which checks links and the glossary.
5. Read the chapter once more as the reader, and compare every picture with its alt text.
6. Commit. A push needs the owner's yes, and so does a redeploy of the site.
