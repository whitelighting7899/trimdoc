"""Conversion pipeline.

Every job goes through the same three steps:
  1. turn the input into a .docx (our common working format)
  2. resize the pages to the chosen trim size and margins
  3. export the .docx to the format the user asked for
"""

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches

from . import kdp

# Inputs we can open. Anything not handled directly is passed to LibreOffice.
INPUT_FORMATS = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".txt", ".md", ".markdown", ".html", ".htm"}
OUTPUT_FORMATS = {"docx", "pdf", "odt", "txt", "epub"}

# Formats that need LibreOffice installed.
LIBREOFFICE_INPUTS = {".doc", ".odt", ".rtf", ".md", ".markdown", ".html", ".htm"}
LIBREOFFICE_OUTPUTS = {"pdf", "odt", "txt", "epub"}

LO_FILTERS = {
    "docx": "docx:MS Word 2007 XML",
    "pdf": "pdf:writer_pdf_Export",
    "odt": "odt",
    "txt": "txt:Text (encoded):UTF8",
    "epub": "epub",
}


class ConversionError(Exception):
    """A problem we can explain to the user in plain words."""


# ---------------------------------------------------------------- LibreOffice

def find_libreoffice() -> str | None:
    for name in ("soffice", "libreoffice"):
        path = shutil.which(name)
        if path:
            return path
    candidates = {
        "Darwin": ["/Applications/LibreOffice.app/Contents/MacOS/soffice"],
        "Windows": [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        ],
    }.get(platform.system(), [])
    return next((c for c in candidates if os.path.exists(c)), None)


def _libreoffice_convert(src: Path, target: str, outdir: Path) -> Path:
    soffice = find_libreoffice()
    if not soffice:
        raise ConversionError(
            "This conversion needs LibreOffice (free). Install it from "
            "https://www.libreoffice.org and try again."
        )
    # A private profile lets this run even while the user has LibreOffice open.
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            soffice,
            f"-env:UserInstallation={Path(profile).as_uri()}",
            "--headless",
            "--convert-to", LO_FILTERS[target],
            "--outdir", str(outdir),
            str(src),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=300, check=False)
        except subprocess.TimeoutExpired:
            raise ConversionError("LibreOffice took too long to convert this file.")
    out = outdir / f"{src.stem}.{target}"
    if not out.exists():
        raise ConversionError(f"LibreOffice could not convert {src.name} to {target.upper()}.")
    return out


# ------------------------------------------------------------ step 1: to docx

def _pdf_to_docx(src: Path, dest: Path) -> None:
    from pdf2docx import Converter

    cv = Converter(str(src))
    try:
        cv.convert(str(dest))
    except Exception as e:
        raise ConversionError(f"Could not read this PDF ({e}). Is it password protected or scanned?")
    finally:
        cv.close()


def _txt_to_docx(src: Path, dest: Path) -> None:
    text = src.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    # Blank lines separate paragraphs; otherwise treat every line as one.
    if "\n\n" in text:
        paragraphs = [" ".join(p.split("\n")) for p in text.split("\n\n")]
    else:
        paragraphs = text.split("\n")
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p.strip())
    doc.save(dest)


def to_docx(src: Path, workdir: Path) -> Path:
    ext = src.suffix.lower()
    dest = workdir / f"{src.stem}.docx"
    if ext == ".docx":
        if src != dest:
            shutil.copy(src, dest)
    elif ext == ".pdf":
        _pdf_to_docx(src, dest)
    elif ext == ".txt":
        _txt_to_docx(src, dest)
    elif ext in (".md", ".markdown"):
        html = markdown.markdown(src.read_text(encoding="utf-8", errors="replace"), extensions=["extra"])
        html_file = workdir / f"{src.stem}.html"
        html_file.write_text(f"<html><body>{html}</body></html>", encoding="utf-8")
        _libreoffice_convert(html_file, "docx", workdir)
    elif ext in LIBREOFFICE_INPUTS:
        _libreoffice_convert(src, "docx", workdir)
    else:
        raise ConversionError(f"Sorry, {ext or 'this'} files aren't supported yet.")
    return dest


# ------------------------------------------------------ step 2: trim & margins

def _set_mirror_margins(doc: Document, on: bool) -> None:
    settings = doc.settings.element
    existing = settings.find(qn("w:mirrorMargins"))
    if on and existing is None:
        settings.append(OxmlElement("w:mirrorMargins"))
    elif not on and existing is not None:
        settings.remove(existing)


def apply_trim(docx_path: Path, size: tuple[float, float] | None,
               margin: float = 0.75, gutter: float = 0.0) -> None:
    """Resize every page to `size` (inches) and shrink images that no longer fit."""
    if size is None:
        return
    width, height = size
    if margin * 2 + gutter >= width or margin * 2 >= height:
        raise ConversionError("Those margins are too big for this trim size.")

    doc = Document(str(docx_path))
    for section in doc.sections:
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width = Inches(width)
        section.page_height = Inches(height)
        section.left_margin = section.right_margin = Inches(margin)
        section.top_margin = section.bottom_margin = Inches(margin)
        section.gutter = Inches(gutter)
    # Gutter only makes sense on facing pages, so mirror margins when it is set.
    _set_mirror_margins(doc, gutter > 0)

    max_w = Inches(width - margin * 2 - gutter)
    max_h = Inches(height - margin * 2)
    for shape in doc.inline_shapes:
        if not shape.width or not shape.height:
            continue
        scale = min(1.0, max_w / shape.width, max_h / shape.height)
        if scale < 1.0:
            shape.width = int(shape.width * scale)
            shape.height = int(shape.height * scale)
    doc.save(str(docx_path))


# ------------------------------------------------------- KDP print-ready mode

def count_pages(docx_path: Path, workdir: Path) -> int:
    """Lay the document out with LibreOffice and count the pages."""
    import pymupdf

    outdir = workdir / "count"
    outdir.mkdir(exist_ok=True)
    pdf = _libreoffice_convert(docx_path, "pdf", outdir)
    with pymupdf.open(pdf) as doc:
        return doc.page_count


def prepare_for_kdp(docx_path: Path, size: tuple[float, float] | None, margin: float,
                    gutter: float, paper: str, workdir: Path) -> dict:
    """Apply the trim, then widen the gutter until it meets KDP's rule for the page count."""
    if size is None:
        raise ConversionError("Pick a trim size. KDP needs every page to be the same set size.")
    if not find_libreoffice():
        raise ConversionError("The KDP check needs LibreOffice to count your pages.")

    # A wider gutter can add pages, and more pages can need a wider gutter, so repeat until stable.
    g = gutter
    for _ in range(5):
        apply_trim(docx_path, size, margin, g)
        pages = count_pages(docx_path, workdir)
        needed = round(max(gutter, kdp.inside_margin(pages) - margin), 4)
        if needed <= g:
            break
        g = needed

    return {
        "platform": "kdp",
        "pages": pages,
        "inside_margin": round(margin + g, 3),
        "gutter": round(g, 3),
        "problems": kdp.check(size, pages, margin, paper),
        "cover": kdp.cover_size(size, pages, paper),
    }


# ------------------------------------------------------------ step 3: export

def export(docx_path: Path, target: str, workdir: Path) -> Path:
    if target == "docx":
        return docx_path
    outdir = workdir / "out"
    outdir.mkdir(exist_ok=True)
    return _libreoffice_convert(docx_path, target, outdir)


# --------------------------------------------------------------- public API

def convert(src: Path, target: str, size: tuple[float, float] | None,
            margin: float, gutter: float, workdir: Path,
            platform: str | None = None, paper: str = "white") -> tuple[Path, dict]:
    """Convert `src` to `target`, resized to `size`.

    Returns the output file and a report (empty unless a print platform was chosen).
    """
    target = target.lower()
    workdir.mkdir(parents=True, exist_ok=True)
    if target not in OUTPUT_FORMATS:
        raise ConversionError(f"Can't export to {target}.")
    ext = src.suffix.lower()
    if ext not in INPUT_FORMATS:
        raise ConversionError(f"Sorry, {ext or 'this'} files aren't supported yet.")

    # Fast path: a PDF to PDF with no resize is just a copy.
    if ext == f".{target}" and size is None and target != "docx":
        out = workdir / "out" / src.name
        out.parent.mkdir(exist_ok=True)
        shutil.copy(src, out)
        return out, {}

    docx_path = to_docx(src, workdir)
    if platform == "kdp":
        report = prepare_for_kdp(docx_path, size, margin, gutter, paper, workdir)
    elif platform:
        raise ConversionError(f"Unknown print platform: {platform}")
    else:
        apply_trim(docx_path, size, margin, gutter)
        report = {}
    return export(docx_path, target, workdir), report
