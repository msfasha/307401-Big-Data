#!/usr/bin/env python3
"""Build the 20261 Big Data course website: stage sources -> quarto render -> PDFs -> zip bundles.

Run from anywhere:  python3 20261/site/build.py
Output: 20261/_build/site/   (never modifies the teaching sources)

Modules are auto-discovered: every folder named "Module <N> - <Title>" under 20261/ becomes a module.
Nothing here depends on anything outside this repository.
Requires: python3, quarto, and google-chrome/chromium (used to print notebook pages to PDF).
"""
import json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
SRC = HERE.parent                      # 20261/
REPO = SRC.parent                      # repository root
DATASETS = REPO / "datasets"
STAGE = SRC / "_build" / "stage"
OUT = SRC / "_build" / "site"
REPO_URL = "https://github.com/msfasha/307401-Big-Data"
VIDEO_URL = "https://1drv.ms/v/c/29f960dd4fcda274/IQDSZ7-4kQHZSZc3gp9wMcFlAcM9r9hyUoKnvTcNPN9QM0g?e=qLiGJr"
SEMESTER = "First semester 2025/2026 (20261)"
TITLE_FIXES = {}                       # typos in folder names, fixed for display only
IMG = (".png", ".jpg", ".jpeg", ".gif", ".svg")
DATA = (".csv", ".txt", ".xlsx", ".json", ".data", ".parquet", ".tsv")
SKIP_DIR = re.compile(r"^(skip_|\.|_build$|beta$|__pycache__$)", re.I)
DATASET_MAX_MB = 20                    # bigger dataset files stay on GitHub, not in the zips

def safe(name):                        # staged file names: no spaces, so URLs stay simple
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)

def safe_rel(rel):
    return "/".join(safe(x) for x in rel.parts)

def modules():
    found = []
    for p in SRC.iterdir():
        m = re.match(r"Module (\d+(?:\.\d+)?)\s*-\s*(.+)$", p.name)
        if p.is_dir() and m:
            title = m.group(2).strip()
            for a, b in TITLE_FIXES.items():
                title = title.replace(a, b)
            found.append((float(m.group(1)), m.group(1), title, p))
    return sorted(found)

def module_files(folder):
    """All files below a module folder, skipping skip_*, hidden, beta, ... directories."""
    for p in sorted(folder.rglob("*"), key=lambda x: (len(x.relative_to(folder).parts) > 1, str(x).lower())):
        rel = p.relative_to(folder)
        if p.is_file() and not any(SKIP_DIR.match(part) for part in rel.parts[:-1]) \
                and not rel.name.startswith(("skip_", ".")):
            yield p, rel

def md_page(src, dst, title):
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)   # drop source front matter (e.g. marp)
    text = re.sub(r"\A\s*# .*\n", "", text, count=1)
    text = re.sub(r"(?m)^---+\s*$", "***", text)   # '---' rules would be parsed as YAML blocks by quarto
    dst.write_text(f'---\ntitle: "{title}"\ntoc: true\n---\n\n{text}', encoding="utf-8")

def stage_notebook(src, dst):
    """Copy a notebook for rendering; '---' lines in markdown cells would be parsed as YAML by quarto."""
    nb = json.loads(src.read_text(encoding="utf-8"))
    for c in nb.get("cells", []):
        if c.get("cell_type") == "markdown":
            lines = c["source"] if isinstance(c["source"], list) else c["source"].splitlines(True)
            c["source"] = [re.sub(r"^---+\s*$", "***", ln.rstrip("\n")) + ("\n" if ln.endswith("\n") else "") for ln in lines]
    dst.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")

def chrome():
    for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(c):
            return c
    sys.exit("Chrome/Chromium is required to create the PDFs (preinstalled on GitHub runners).")

def print_pdfs(site, pages):
    """Print each rendered HTML page to PDF (same name, .pdf) so PDFs always match the notebooks."""
    exe = chrome()
    prof = SRC / "_build" / "chrome-profile"
    for rel in pages:
        html = site / rel
        pdf = html.with_suffix(".pdf")
        subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={prof}", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf}", html.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        if not pdf.exists() or pdf.stat().st_size < 1000:
            sys.exit(f"PDF not created for {html}")

def main():
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    shutil.copy(HERE / "_quarto.yml", STAGE / "_quarto.yml")
    shutil.copy(HERE / "styles.css", STAGE / "styles.css")
    nb_bundle, cards, pages, pdf_src = [], [], [], []   # pages: html (relative to site) that also get a PDF

    for num, numtxt, title, s in modules():
        slug = f"module-{numtxt.replace('.', '-')}"
        d = STAGE / slug
        d.mkdir()
        items = []   # (name, [(label, href), ...], optional)
        files = list(module_files(s))
        hand_pdf = {rel.with_suffix(""): rel for p, rel in files if p.suffix.lower() == ".pdf"}
        used_pdf = set()

        for p, rel in files:
            ext = p.suffix.lower()
            top = rel.parts[0] if len(rel.parts) > 1 else ""
            optional = top == "optional"
            name = str(rel.with_suffix("")) if not optional else str(Path(*rel.parts[1:]).with_suffix(""))
            srel = Path(safe_rel(rel))
            (d / srel).parent.mkdir(parents=True, exist_ok=True)
            archive = f"{slug}/{rel}"
            if ext == ".pdf":
                shutil.copy(p, d / srel)
                pdf_src.append((p, archive))
                if rel.with_suffix("") not in used_pdf:        # not already shown on an md/ipynb line
                    pass
            elif ext in (".ipynb", ".md"):
                links = [("HTML", str(srel.with_suffix(".html")))]
                if ext == ".ipynb":
                    stage_notebook(p, d / srel)
                    # GitHub renders notebooks; browsers show raw JSON
                    links.append(("ipynb", f"{REPO_URL}/blob/main/{p.relative_to(REPO).as_posix()}"))
                    nb_bundle.append((p, archive))
                else:
                    md_page(p, d / srel.with_suffix(".qmd"), p.stem)
                hp = hand_pdf.get(rel.with_suffix(""))
                if hp:                                          # a hand-made PDF of the same name wins
                    links.append(("PDF", safe_rel(hp)))
                    used_pdf.add(hp.with_suffix(""))
                else:
                    links.append(("PDF", str(srel.with_suffix(".pdf"))))
                    pages.append(f"{slug}/{srel.with_suffix('.html')}")
                items.append((name, links, optional, rel))
            elif ext == ".py":
                dl = STAGE / "_dl" / slug / srel
                dl.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(p, dl)
                items.append((name + ".py", [("py", f"../_dl/{slug}/{srel}")], optional, rel))
                nb_bundle.append((p, archive))
            elif ext == ".zip":
                dl = STAGE / "_dl" / slug / srel
                dl.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(p, dl)
                items.append((name + ".zip", [("zip", f"../_dl/{slug}/{srel}")], optional, rel))
                nb_bundle.append((p, archive))
            elif ext in IMG:
                shutil.copy(p, d / srel)
                nb_bundle.append((p, archive))
            elif ext in DATA:
                nb_bundle.append((p, archive))
        # PDF-only lines (those not merged into an md/ipynb line)
        for p, rel in files:
            if p.suffix.lower() == ".pdf" and rel.with_suffix("") not in used_pdf:
                top = rel.parts[0] if len(rel.parts) > 1 else ""
                optional = top == "optional"
                name = str(rel.with_suffix("")) if not optional else str(Path(*rel.parts[1:]).with_suffix(""))
                items.append((name, [("PDF", safe_rel(rel))], optional, rel))
        # order: module-root files first, then sub-folders, each alphabetical
        items.sort(key=lambda i: (len(i[3].parts) > 1, str(i[3]).lower(), i[1][0][0]))
        cards.append((slug, numtxt, title, items))

    for slug, numtxt, title, items in cards:
        def row(name, links, optional, _rel):
            ls = " ".join(f"[({l})]({quote(h, safe=":/")})" for l, h in links)
            return f"{name} - {ls}" + (" - (optional)" if optional else "")
        rows = "\n\n".join(row(*i) for i in items)
        if slug == "module-0":
            rows += f"\n\nInstallation video - [(Watch)]({VIDEO_URL})"   # plain paragraphs: one line per material, no bullets
        (STAGE / slug / "index.qmd").write_text(f'---\ntitle: "Module {numtxt} - {title}"\n---\n\n{rows}\n',
                                                encoding="utf-8")
    body = ["---", 'title: "307401 Big Data"', f'subtitle: "{SEMESTER}"', "toc: false", "---", "",
            "## Start here", "", "- [Set up VS Code, Python, Jupyter and Copilot](module-0/index.qmd) - [Watch the installation video](https://1drv.ms/v/c/29f960dd4fcda274/IQDSZ7-4kQHZSZc3gp9wMcFlAcM9r9hyUoKnvTcNPN9QM0g?e=qLiGJr)", "", "## Modules", ""]
    body += [f"- [Module {n} - **{t}**]({slug}/index.qmd)" for slug, n, t, _ in cards]
    body += ["", "## Downloads", "",
             "- [Download all labs, code and small datasets (.zip)](downloads/bigdata-labs-notebooks.zip)",
             "- [Download all PDFs: slides, notebooks, readings (.zip)](downloads/bigdata-course-pdfs.zip)",
             f"- [Source and full datasets on GitHub]({REPO_URL})", ""]
    (STAGE / "index.qmd").write_text("\n".join(body), encoding="utf-8")

    subprocess.run(["quarto", "render"], cwd=STAGE, check=True)
    site = STAGE / "_site"
    print_pdfs(site, pages)

    # downloads are zipped after rendering, so they include the generated PDFs
    dl = site / "downloads"
    dl.mkdir(exist_ok=True)
    pdf_bundle = pdf_src + [((site / pg).with_suffix(".pdf"), str(Path(pg).with_suffix(".pdf"))) for pg in pages]
    datasets = []
    if DATASETS.is_dir():
        for p in sorted(DATASETS.rglob("*")):
            if p.is_file() and p.suffix.lower() not in (".docx", ".pptx") and p.stat().st_size <= DATASET_MAX_MB * 2**20:
                datasets.append((p, f"datasets/{p.relative_to(DATASETS)}"))
    readme = (f"One folder per module; code and small datasets in datasets/ (files over {DATASET_MAX_MB} MB are on GitHub:\n"
              f"{REPO_URL}/tree/main/datasets).\n")
    for name, files in (("bigdata-labs-notebooks.zip", nb_bundle + datasets), ("bigdata-course-pdfs.zip", pdf_bundle)):
        with zipfile.ZipFile(dl / name, "w", zipfile.ZIP_DEFLATED) as z:
            for p, arc in files:
                z.write(p, arc)
            if "notebooks" in name:
                z.writestr("README.txt", readme)

    shutil.rmtree(OUT, ignore_errors=True)
    shutil.move(str(site), OUT)
    print("Built ->", OUT)

if __name__ == "__main__":
    sys.exit(main())
