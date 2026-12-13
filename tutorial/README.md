# A playtest site in Topcoat, the tutorial

The chapters of the tutorial series, written in Markdown. The site at johannescleve.com reads them straight from this folder.

## What is here

- Each chapter is one file, numbered, such as `01-set-up.md`.
- `steps/` holds the reader's project as it stands at the end of each chapter, in a folder named like the chapter, such as `steps/01-set-up/`. Every step folder is a complete project that builds and passes its tests on its own.
- `series.yml` is what the site says about the series as a whole: its title, a one-line summary, its tags, and the chapters still to come.
- `glossary.yml` lists every term the series explains, with the chapter that explains it.
- `images/` holds the pictures. `pip-<mood>.svg` are Pip's eight moods. A picture that belongs to one chapter starts with that chapter's number, such as `01-the-site.svg`.
- [STYLE.md](STYLE.md) says how a chapter is written: Pip's voice, the shape of a chapter, terms, code and pictures.
- [tools/](tools/README.md) holds the scripts that replay each chapter and check it against real runs.

The site only reads the numbered chapters, `series.yml`, `glossary.yml` and `images/`.

## Front matter

Each chapter starts with these fields, which the site needs:

- `title`, `chapter` (its number) and `part`, the group of chapters it belongs to
- `description`, one line for the table of contents
- `endsWith`, what the reader has at the end, which the chapter repeats after "You will end with"
- `minutes`, how long the chapter takes a reader
- `rust` and `topcoat`, the versions every output was captured with
- `checked`, the date the replay last ran
- `step`, the chapter's step folder, such as `steps/01-set-up`.

To start a chapter, move its `title`, `part` and `description` out of the `coming` list in `series.yml`. The site's build fails when a written chapter is still listed there.

## How to test a chapter

Follow the chapter in an empty folder outside this repository, exactly as a reader would. At the end, compare your files with the chapter's step folder. To check the step folder itself, run this inside it:

```bash
topcoat dev
```

and open http://127.0.0.1:3000. Once the project has tests, run `cargo test` there too.

To replay every chapter and check it against its text, its step folder and its pictures, run this from the repository's root:

```bash
tutorial/tools/check.sh
```

## Where the code lives

- The reader's project lives in a folder of their own, which chapter 1 makes with `topcoat new playtest`. It is not part of this repository.
- The chapters' code lives in `steps/NN-name/`. The replays write those folders, and nothing else does. Chapter 1's replay starts from an empty folder, and every later replay starts from the previous step folder.
