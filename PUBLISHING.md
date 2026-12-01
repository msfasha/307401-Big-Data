# Publishing the course website (20261)

Students use <https://msfasha.github.io/307401-Big-Data/>.
Only the current semester folder (`20261/`) is published. Older semesters are not.

This repository is fully self-contained: everything needed to rebuild and publish the site is in it
(`20261/site/`, `.github/workflows/publish-course.yml`, `datasets/`). No other folder or repo is needed.

## Routine: how to publish a change

1. Edit teaching files under `20261/Module N - .../` (and `datasets/` if needed).
2. (Optional) preview: `python3 20261/site/build.py`, then open `20261/_build/site/index.html`.
   Needs Python 3, [Quarto](https://quarto.org) (the workflow pins 1.11.9) and `google-chrome`/`chromium` (for PDFs).
3. `git add`, `git commit`, `git push` to `main`. GitHub Actions builds and deploys automatically
   (watch the Actions tab; it can also be started manually via Run workflow).

## How it works

- `20261/site/build.py` stages the teaching files, runs `quarto render`, prints PDFs, and zips the downloads.
  It never edits the teaching sources. Output goes to `20261/_build/site/` (gitignored).
- `.github/workflows/publish-course.yml` runs the build and deploys to GitHub Pages on every push to `main`
  that touches `20261/**` or `datasets/**`.
- Quarto is only a notebook/Markdown-to-HTML converter here. No code is executed (`execute: enabled: false`),
  so labs show the outputs saved in the notebook. Run notebooks and save them before committing.

## Student downloads (GitHub Release, for networks that block GitHub Pages)

Some university networks block `msfasha.github.io` but not github.com. The repository `README.md`
is the student front door: a "For students" table (generated between the `STUDENT-LINKS` markers)
links to every PDF and ZIP, plus the committed notebooks, which GitHub renders in the browser.
The downloadable files are attached to one rolling release, tag `materials`, and the links use
`releases/latest/download/<file>`. There is no second repository and no generated file in git.

`20261/site/publish_release.py` copies the PDFs that `build.py` produced and the ZIPs into one flat folder
(`20261/_build/release`, names like `module-2-1-simple_linear_regression.pdf`), checks that the README table
matches, and uploads with `gh release`. The GitHub Actions workflow runs it after the build with the built-in
token; locally it needs `gh auth login`.

- After adding, renaming or removing a notebook, PDF or module, run `python3 20261/site/publish_release.py --write-readme`
  (after `build.py`) and commit the README. The workflow fails on a stale table, so students never see broken links.
- `--no-push` stages and checks without uploading.
- Keep "latest" on this release: it is the only release, and the script passes `--latest`.

## One-time setup for a new repository (do this once)

- Repo Settings > Pages > Source = **GitHub Actions**.
- Set the repo "Website" field (gear next to About) to the site URL.
- Keep this link under the title of `README.md`:

```md
[Open the student course website](https://msfasha.github.io/307401-Big-Data/) (current semester, 20261).
```

## What each module folder must contain

Modules are **auto-discovered**: any folder `20261/Module <N> - <Title>/` becomes a module page, ordered by N
(a decimal such as `2.1` works). Nothing to register. Each material is **one line**: `name - (HTML) (ipynb) (PDF)`.
Sub-folders are scanned too (e.g. `support_material/`, code folders); the line shows the path inside the module.

| File | Becomes |
|---|---|
| `*.ipynb` | one line: (HTML) lab page, (ipynb) download, (PDF) **generated automatically** |
| `*.md` | one line: (HTML) page and (PDF) generated (source front matter and `---` rules are handled) |
| `*.pdf` | one line: name - (PDF) (hand-made, e.g. slides exported from PPTX) |
| `*.py` | one line: name.py - (py) download |
| `*.zip` | one line: name.zip - (zip) download (use to bundle support material or code + data into one file) |
| `optional/` sub-folder | same rules, lines marked "(optional)" |
| `*.csv/.txt/.data/.json/.xlsx/.parquet`, images | not listed; included in the labs zip (images are also used by notebooks) |
| `datasets/*` (repo root) | in the labs zip if the file is under 20 MB (`DATASET_MAX_MB`); bigger ones stay on GitHub |

If a `.md` or `.ipynb` has a hand-made PDF with the same name next to it, one line shows (HTML) (PDF) and the
hand-made PDF is used instead of generating one.

**Generated PDFs are never committed.** The build prints every rendered notebook/markdown page to PDF with headless
Chrome (preinstalled on GitHub's `ubuntu-24.04` runners), so the PDF always matches the notebook.
Slides stay hand-made: export PPTX to PDF and commit the PDF (PPTX/DOCX are gitignored, so they never reach the site).

Not published: `*.pptx`/`*.docx`, `beta/` folders, folders and files starting with `skip_`, hidden folders
(e.g. `.claude`), and other semester folders. File names with spaces are staged with underscores (zips keep
the original names). Typos in folder names can be corrected for display only in `TITLE_FIXES` in `build.py`.

Notebook downloads are staged under `_dl/` on purpose: Quarto rewrites any link to a rendered `.ipynb` into its
`.html`, so the raw copies live in a folder it does not render. Markdown/notebook cells containing a bare `---`
line are rewritten to `***` in the staged copy only (Quarto would parse them as YAML).

## Theme (keep this)

Petra burgundy `#7a1f3d` on Quarto's `cosmo` theme: headings and links burgundy, navbar burgundy with
**white** links, search icon included. All of it is in `20261/site/styles.css`; it also hides the navbar/sidebar in
the printed PDFs. Homepage lists the modules, then Downloads (labs zip, PDFs zip, GitHub link); each module has its
own page of plain, spaced lines (no bullets). Optional material goes last in each module.
Navbar title and homepage text are in `20261/site/_quarto.yml` and `build.py`.

## Starting a new semester (e.g. 20262)

1. Create the new `2026X/` folder with `Module N - Title` subfolders.
2. Copy `20261/site/` into it and update `SEMESTER` in `build.py` (`SRC` is relative to the script).
3. In `.github/workflows/publish-course.yml` replace every `20261` with the new folder name.
4. Update the README link text and the `_build/` comment in `.gitignore` if wanted.

## Before you publish

Notebooks and notes become public. Check for API keys and personal data first (placeholders are fine).
