# A playtest site in Topcoat

A tutorial series in Pip's voice that builds a playtest site for the puzzle game Plus Out with Topcoat, a web framework for Rust. The site johannescleve.com reads the chapters from `tutorial/`.

## How the series grows

- One chapter per go-ahead. The owner reads and tests each chapter before the next one is written, and a go-ahead names one chapter.
- The chapters still to come, with their parts and descriptions, are the `coming` list in [tutorial/series.yml](tutorial/series.yml). That list is the plan.
- The reader's own project is not in this repository. The code of each chapter is in `tutorial/steps/`, and only the replays write it.

## Rules

- Never write Topcoat, Rust or Cargo code from memory. Topcoat is early-stage and its API changes between releases. Check every name against the version the chapter's front matter names, in the crate sources under `~/.cargo/registry/src/*/topcoat-<version>/`, `topcoat-*-<version>/` and `topcoat-cli-<version>/`.
- Ask before downloading anything, new crates included. The replays run Cargo offline.
- Commit locally when a chapter is done. Creating the GitHub repo and every push need the owner's yes, and so does a redeploy of the site.
- Commits use Conventional Commits, such as `docs(tutorial): add chapter 2, pages and layouts`, with a body that says why. The author is the GitHub noreply address the existing commits use, never a work address.
- Keep personal details out of every file: no email addresses and no home folder paths. Outputs in chapters show the work folder as `/path/to/playtest`.

## Before you write a chapter

- [tutorial/STYLE.md](tutorial/STYLE.md) covers Pip's voice, the shape of a chapter, terms, code, pictures and the steps to write one.
- [tutorial/tools/README.md](tutorial/tools/README.md) covers the replays and checks. `tutorial/tools/check.sh` must pass before a chapter is done.
- [tutorial/README.md](tutorial/README.md) covers the files, the front matter and where the code lives.

Then read the newest chapter in full. Its voice is the one to match.
